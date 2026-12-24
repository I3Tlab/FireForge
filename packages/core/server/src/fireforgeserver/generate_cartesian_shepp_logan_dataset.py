import os
import ismrmrd
import ismrmrd.xsd
from ismrmrdtools import simulation, transform
import numpy as np

def create(
    filename='testdata.h5',
    matrix_size=256,
    coils=8,
    oversampling=2,
    repetitions=1,
    acceleration=1,
    noise_level=0.05,
    acs_lines=24,
    noise_scans=32,
    phasecorr_readouts=3,
    navigator_readouts=1,
):

    if matrix_size <= 0 or coils <= 0 or oversampling <= 0:
        raise ValueError('matrix_size, coils, and oversampling must be positive')
    if repetitions <= 0 or acceleration <= 0:
        raise ValueError('repetitions and acceleration must be positive')
    if not 0 <= acs_lines <= matrix_size:
        raise ValueError('acs_lines must be between 0 and matrix_size')
    if noise_scans < 0 or phasecorr_readouts < 0 or navigator_readouts < 0:
        raise ValueError('special acquisition counts cannot be negative')

    # Generate the phantom and coil sensitivity maps
    phan = simulation.phantom(matrix_size)
    csm = simulation.generate_birdcage_sensitivities(matrix_size, coils)
    coil_images = np.tile(phan,(coils, 1, 1)) * csm

    # Oversample if needed
    if oversampling>1:
        padding = round((oversampling*phan.shape[1] - phan.shape[1])/2)
        phan = np.pad(phan,((0,0),(padding,padding)),mode='constant')
        csm = np.pad(csm,((0,0),(0,0),(padding,padding)),mode='constant')
        coil_images = np.pad(coil_images,((0,0),(0,0),(padding,padding)),mode='constant')

    # The number of points in x,y,kx,ky
    nx = matrix_size
    ny = matrix_size
    nkx = oversampling*nx
    nky = ny

    # Open the dataset
    dset = ismrmrd.Dataset(filename, "dataset", create_if_needed=True)

    # Experimental Conditions (required at construction)
    exp = ismrmrd.xsd.experimentalConditionsType(H1resonanceFrequency_Hz=128000000)

    # Acquisition System Information
    sys = ismrmrd.xsd.acquisitionSystemInformationType(receiverChannels=coils)

    # Encoded and recon spaces — build inner objects first
    ematrix = ismrmrd.xsd.matrixSizeType(x=nkx, y=nky, z=1)
    rmatrix = ismrmrd.xsd.matrixSizeType(x=nx,  y=ny,  z=1)
    efov = ismrmrd.xsd.fieldOfViewMm(x=float(oversampling * 256), y=256.0, z=5.0)
    rfov = ismrmrd.xsd.fieldOfViewMm(x=256.0, y=256.0, z=5.0)
    espace = ismrmrd.xsd.encodingSpaceType(matrixSize=ematrix, fieldOfView_mm=efov)
    rspace = ismrmrd.xsd.encodingSpaceType(matrixSize=rmatrix, fieldOfView_mm=rfov)

    # Encoding limits
    limits1 = ismrmrd.xsd.limitType(minimum=0, center=round(ny / 2), maximum=ny - 1)
    limits_rep = ismrmrd.xsd.limitType(minimum=0, center=round(repetitions / 2), maximum=repetitions - 1)
    limits_rest = ismrmrd.xsd.limitType(minimum=0, center=0, maximum=0)
    limits = ismrmrd.xsd.encodingLimitsType(
        kspace_encoding_step_0=limits_rest,
        kspace_encoding_step_1=limits1,
        kspace_encoding_step_2=limits_rest,
        average=limits_rest,
        slice=limits_rest,
        contrast=limits_rest,
        phase=limits_rest,
        repetition=limits_rep,
        set=limits_rest,
        segment=limits_rest,
    )

    # Encoding — all required args at construction
    encoding = ismrmrd.xsd.encodingType(
        encodedSpace=espace,
        reconSpace=rspace,
        encodingLimits=limits,
        trajectory=ismrmrd.xsd.trajectoryType('cartesian'),
        parallelImaging=ismrmrd.xsd.parallelImagingType(
            accelerationFactor=ismrmrd.xsd.accelerationFactorType(
                kspace_encoding_step_1=acceleration,
                kspace_encoding_step_2=1,
            ),
            calibrationMode=ismrmrd.xsd.calibrationModeType.EMBEDDED,
        ),
    )

    # User Parameters — values must be correct Python types
    userParameterLong   = ismrmrd.xsd.userParameterLongType(name='TestLong',   value=42)
    userParameterDouble = ismrmrd.xsd.userParameterDoubleType(name='TestDouble', value=3.14159)
    userParameterString = ismrmrd.xsd.userParameterStringType(name='TestString', value='This is a test')
    userParameterBase64 = ismrmrd.xsd.userParameterBase64Type(name='TestBase64', value=b'QWxsIHlvdXIgYmFzZSBhcmUgYmVsb25nIHRvIHVz')
    user = ismrmrd.xsd.userParametersType(
        userParameterLong=[userParameterLong],
        userParameterDouble=[userParameterDouble],
        userParameterString=[userParameterString],
        userParameterBase64=[userParameterBase64],
    )

    # Create the XML header and write it to the file
    header = ismrmrd.xsd.ismrmrdHeader(
        experimentalConditions=exp,
        acquisitionSystemInformation=sys,
        encoding=[encoding],
        userParameters=user,
    )

    dset.write_xml_header(header.toXML('utf-8'))

    # Synthesize the k-space data
    Ktrue = transform.transform_image_to_kspace(coil_images,(1,2))

    # Create an acquistion and reuse it
    acq = ismrmrd.Acquisition()
    acq.resize(nkx, coils)
    acq.version = 1
    acq.available_channels = coils
    acq.center_sample = round(nkx/2)
    acq.read_dir[0] = 1.0
    acq.phase_dir[1] = 1.0
    acq.slice_dir[2] = 1.0

    # Initialize an acquisition counter
    counter = 0
    
    # Noise-only receiver measurements used to estimate coil covariance.
    for n in range(noise_scans):
        noise = noise_level * (np.random.randn(coils, nkx) + 1j * np.random.randn(coils, nkx))
        # here's where we would make the noise correlated
        acq.scan_counter = counter
        acq.clearAllFlags()
        acq.setFlag(ismrmrd.ACQ_IS_NOISE_MEASUREMENT)
        acq.data[:] = noise
        dset.append_acquisition(acq)
        counter += 1 # increment the scan counter

    # Sequence-reference readouts. These are deliberately simple synthetic
    # examples whose purpose is to exercise the phase-correction input path.
    center_line = nky // 2
    readout_phase = np.linspace(-np.pi, np.pi, nkx, endpoint=False)
    for phasecorr_index in range(phasecorr_readouts):
        acq.scan_counter = counter
        acq.idx.kspace_encode_step_1 = center_line
        acq.clearAllFlags()
        acq.setFlag(ismrmrd.ACQ_IS_PHASECORR_DATA)
        phase = np.exp(1j * ((phasecorr_index % 2) * 0.05) * readout_phase)
        acq.data[:] = Ktrue[:, center_line, :] * phase
        dset.append_acquisition(acq)
        counter += 1

    # Navigator readouts use the k-space center and retain their headers so
    # navigator-aware nodes can decide how to interpret them.
    for navigator_index in range(navigator_readouts):
        acq.scan_counter = counter
        acq.idx.kspace_encode_step_1 = center_line
        acq.clearAllFlags()
        acq.setFlag(ismrmrd.ACQ_IS_NAVIGATION_DATA)
        navigator_phase = np.exp(1j * navigator_index * 0.02)
        acq.data[:] = Ktrue[:, center_line, :] * navigator_phase
        dset.append_acquisition(acq)
        counter += 1
    
    # Loop over the repetitions, add noise and write to disk
    # simulating a T-SENSE type scan
    for rep in range(repetitions):
        noise = noise_level * (np.random.randn(coils, nky, nkx) + 1j * np.random.randn(coils, nky, nkx))
        # here's where we would make the noise correlated
        K = Ktrue + noise
        acq.idx.repetition = rep
        acs_start = (nky - acs_lines) // 2
        acs_stop = acs_start + acs_lines
        accelerated_lines = set(range(0, nky, acceleration))
        calibration_lines = set(range(acs_start, acs_stop))
        acquired_lines = sorted(accelerated_lines | calibration_lines)

        for line_index, line in enumerate(acquired_lines):
            acq.scan_counter = counter
            acq.idx.kspace_encode_step_1 = line
            acq.clearAllFlags()

            if line_index == 0:
                acq.setFlag(ismrmrd.ACQ_FIRST_IN_ENCODE_STEP1)
                acq.setFlag(ismrmrd.ACQ_FIRST_IN_SLICE)
                acq.setFlag(ismrmrd.ACQ_FIRST_IN_REPETITION)
            if line_index == len(acquired_lines) - 1:
                acq.setFlag(ismrmrd.ACQ_LAST_IN_ENCODE_STEP1)
                acq.setFlag(ismrmrd.ACQ_LAST_IN_SLICE)
                acq.setFlag(ismrmrd.ACQ_LAST_IN_REPETITION)

            # Embedded ACS belongs to both the imaging and reference streams.
            if line in calibration_lines:
                acq.setFlag(ismrmrd.ACQ_IS_PARALLEL_CALIBRATION_AND_IMAGING)

            acq.data[:] = K[:, line, :]
            dset.append_acquisition(acq)
            counter += 1

    # Clean up
    dset.close()

# def main():
#     parser = argparse.ArgumentParser(formatter_class=argparse.ArgumentDefaultsHelpFormatter)
#     parser.add_argument('-o', '--output', help='output filename')
#     parser.add_argument('-m', '--matrix-size', type=int, dest='matrix_size', help='k-space matrix size')
#     parser.add_argument('-c', '--coils', type=int, help='number of coils')
#     parser.add_argument('-s', '--oversampling', type=int, help='oversampling')
#     parser.add_argument('-r', '--repetitions', type=int, help='number of repetitions')
#     parser.add_argument('-a', '--acceleration', type=int, help='acceleration')
#     parser.add_argument('-n', '--noise-level', type=float, dest='noise_level', help='noise level')

#     parser.set_defaults(output='testdata.h5', matrix_size=256, coils=8,
#             oversampling=2, repetitions=1, acceleration=1, noise_level=0.05)

#     args = parser.parse_args()

#     create(args.output, args.matrix_size, args.coils, args.oversampling,
#             args.repetitions, args.acceleration, args.noise_level)

# if __name__ == "__main__":
#     main()
