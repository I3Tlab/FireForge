import logging

import numpy as np

from fireforge.runtime.volume.classification import spatial_index


def matrix_shape(acquisitions, mrd_header):
    encoding = mrd_header.encoding[0]
    ncoil = max(int(acquisition.data.shape[0]) for acquisition in acquisitions)
    samples = max(int(acquisition.data.shape[1]) for acquisition in acquisitions)
    # Partial (asymmetric) echoes send fewer samples than the encoded readout.
    nx = max(int(encoding.encodedSpace.matrixSize.x), samples)
    ny = int(encoding.encodedSpace.matrixSize.y)
    nz = max(1, int(encoding.encodedSpace.matrixSize.z))

    for acquisition in acquisitions:
        z, y = spatial_index(acquisition)
        nz = max(nz, z + 1)
        ny = max(ny, y + 1)

    return ncoil, nz, ny, nx


def assemble_cartesian(acquisitions, shape, dtype):
    groups = {
        (int(acquisition.encoding_space_ref),
         *(int(getattr(acquisition.idx, name)) for name in
           ('average', 'contrast', 'phase', 'repetition', 'set')),
         tuple(acquisition.idx.user))
        for acquisition in acquisitions
    }
    if len(groups) > 1:
        raise ValueError("Cartesian assembly supports one measurement group; "
                         "mixed encodings, averages, contrasts, phases, repetitions, "
                         "sets or user indices must be reconstructed separately")

    result = np.zeros(shape, dtype=dtype)
    mask = np.zeros(shape[1:], dtype=bool)
    skipped = 0

    for acquisition in acquisitions:
        z, y = spatial_index(acquisition)
        ncoil, nx = acquisition.data.shape
        if z >= shape[1] or y >= shape[2]:
            logging.warning("Skipping out-of-range acquisition at z=%d, ky=%d", z, y)
            continue
        # Zero-filled placeholder lines carry no measurement; treat them as
        # unsampled so the sampling mask reflects what was actually acquired.
        if not np.any(acquisition.data):
            skipped += 1
            continue

        centre = int(acquisition.center_sample)
        # Put the echo centre at the k-space centre; unknown (0) means a symmetric echo.
        x0 = shape[3] // 2 - centre if centre > 0 else max(0, (shape[3] - nx) // 2)
        if x0 < 0 or x0 + nx > shape[3]:
            raise ValueError(f"Readout of {nx} samples with centre {centre} does not fit "
                             f"k-space width {shape[3]}")
        x1 = min(shape[3], x0 + nx)
        if np.any(mask[z, y, x0:x1]):
            raise ValueError(f"Overlapping acquisitions at z={z}, ky={y}; "
                             "refusing to overwrite acquired samples")
        result[:ncoil, z, y, x0:x1] = acquisition.data[:, : x1 - x0]
        # Mark the whole line: line-based methods (GRAPPA, calibration) need whole lines,
        # and the unacquired part of a partial echo is treated as measured zeros.
        mask[z, y, :] = True

    if skipped:
        logging.warning("Treated %d all-zero acquisitions as unsampled", skipped)
    return result, mask


def centre_lines(array, mrd_header):
    limit = mrd_header.encoding[0].encodingLimits.kspace_encoding_step_1
    if limit is None or not limit.center:
        return array
    shift = array.shape[-2] // 2 - int(limit.center)
    return np.roll(array, shift, axis=-2) if shift else array


def assemble_noise(acquisitions, ncoil, dtype):
    if not acquisitions:
        return None

    blocks = []
    for acquisition in acquisitions:
        block = np.zeros((ncoil, acquisition.data.shape[1]), dtype=dtype)
        block[: acquisition.data.shape[0], :] = acquisition.data
        blocks.append(block)
    return np.concatenate(blocks, axis=1)


def auxiliary_data(acquisitions):
    if not acquisitions:
        return None
    return {
        "samples": [acquisition.data.copy() for acquisition in acquisitions],
        "headers": [acquisition.getHead() for acquisition in acquisitions],
    }


def embedded_calibration_lines(imaging, reference, mrd_header):
    """Return calibration-only lines of an embedded (integrated) reference.

    Integrated reference lines are measurements of the same scan at k-space
    lines the imaging stream skips, so they also belong in the k-space data.
    Lines already present in the imaging stream are not duplicated.
    """
    parallel = mrd_header.encoding[0].parallelImaging
    mode = getattr(getattr(parallel, "calibrationMode", None), "value", None)
    if not reference or mode != "embedded":
        return []
    acquired = {spatial_index(acquisition) for acquisition in imaging}
    return [acquisition for acquisition in reference if spatial_index(acquisition) not in acquired]


def assemble_pipeline_inputs(streams, mrd_header):
    imaging = streams["imaging"]
    reference = streams["reference"]
    merged = embedded_calibration_lines(imaging, reference, mrd_header)
    if merged:
        logging.info("Merged %d embedded calibration lines into k-space", len(merged))
        imaging = imaging + merged
    shape = matrix_shape(imaging + reference, mrd_header)
    dtype = np.result_type(
        *[acquisition.data.dtype for acquisition in imaging + reference]
    )

    def assemble(acquisitions):
        return [centre_lines(array, mrd_header) for array in assemble_cartesian(acquisitions, shape, dtype)]

    imaging_data, sampling_mask = assemble(imaging)
    if reference:
        reference_data, reference_mask = assemble(reference)
    else:
        reference_data = None
        reference_mask = None

    return {
        "kspace": imaging_data,
        "reference_kspace": reference_data,
        "noise": assemble_noise(streams["noise"], shape[0], dtype),
        "phasecorr": auxiliary_data(streams["phasecorr"]),
        "navigator": auxiliary_data(streams["navigator"]),
        "sampling_mask": sampling_mask,
        "reference_mask": reference_mask,
        "acquisition_headers": [acquisition.getHead() for acquisition in imaging],
        "reference_headers": [
            acquisition.getHead() for acquisition in reference
        ],
        "mrd_header": mrd_header,
    }
