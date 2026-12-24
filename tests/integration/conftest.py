import pytest


@pytest.fixture
def acquisition():
    ismrmrd = pytest.importorskip("ismrmrd")

    def make(y=0, z=0, coils=2, samples=8, value=1 + 0j, flags=(), center=None, **indices):
        item = ismrmrd.Acquisition()
        item.resize(number_of_samples=samples, active_channels=coils)
        item.data[:] = value
        item.idx.kspace_encode_step_1 = y
        item.idx.slice = z
        item.center_sample = samples // 2 if center is None else center
        item.read_dir = (1, 0, 0)
        item.phase_dir = (0, 1, 0)
        item.slice_dir = (0, 0, 1)
        item.position = (0, 0, float(z))
        for name, index in indices.items():
            setattr(item.idx, name, index)
        for flag in flags:
            item.set_flag(flag)
        return item

    return make


@pytest.fixture
def mrd_header():
    xsd = pytest.importorskip("ismrmrd.xsd")

    def make(nx=8, ny=6, nz=2, recon_x=None, recon_y=None, calibration=None, bits=None):
        def space(x, y):
            return xsd.encodingSpaceType(
                matrixSize=xsd.matrixSizeType(x=x, y=y, z=nz),
                fieldOfView_mm=xsd.fieldOfViewMm(x=220, y=200, z=5),
            )

        parallel = None
        if calibration is not None:
            parallel = xsd.parallelImagingType(
                accelerationFactor=xsd.accelerationFactorType(kspace_encoding_step_1=2, kspace_encoding_step_2=1),
                calibrationMode=xsd.calibrationModeType(calibration),
            )
        parameters = None
        if bits is not None:
            parameters = xsd.userParametersType(userParameterLong=[xsd.userParameterLongType(name="BitsStored", value=bits)])
        return xsd.ismrmrdHeader(
            experimentalConditions=xsd.experimentalConditionsType(H1resonanceFrequency_Hz=123000000),
            encoding=[xsd.encodingType(
                encodedSpace=space(nx, ny), reconSpace=space(nx if recon_x is None else recon_x,
                                                            ny if recon_y is None else recon_y),
                encodingLimits=xsd.encodingLimitsType(), trajectory=xsd.trajectoryType.CARTESIAN,
                parallelImaging=parallel,
            )],
            userParameters=parameters,
        )

    return make


@pytest.fixture
def connection():
    class Connection(list):
        def __init__(self, items):
            super().__init__(items)
            self.images = []

        def send_image(self, image):
            self.images.append(image)

    return Connection


@pytest.fixture
def cartesian_measurement(complex_array, acquisition):
    data = complex_array((2, 2, 6, 8))
    acquisitions = []
    for z in range(data.shape[1]):
        for y in range(data.shape[2]):
            item = acquisition(y=y, z=z)
            item.data[:] = data[:, z, y]
            acquisitions.append(item)
    return data, acquisitions
