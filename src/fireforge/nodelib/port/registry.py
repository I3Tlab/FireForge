from fireforge.nodelib.port.port import PortType


class Any(PortType):
    def __init__(self):
        super().__init__(name='any', dtype='any', shape=None)


class KSpace(PortType):
    def __init__(self):
        super().__init__(name='kspace', dtype='complex', shape=(None, None, None, None))


class CoilSensitivityMap(PortType):
    def __init__(self):
        super().__init__(name='csm', dtype='complex', shape=(None, None, None, None))


class SamplingMask(PortType):
    def __init__(self):
        super().__init__(name='sampling_mask', dtype='bool', shape=(None, None, None))


class CoilImage(PortType):
    def __init__(self):
        super().__init__(name='coil_img', dtype='complex', shape=(None, None, None, None))


class Image(PortType):
    def __init__(self):
        super().__init__(name='img', dtype='numeric', shape=(None, None, None))


class Noise(PortType):
    def __init__(self):
        super().__init__(name='noise', dtype='complex', shape=(None, None))


class AuxiliaryData(PortType):
    def __init__(self):
        super().__init__(name='auxiliary_data', dtype='dict', shape=())


class AcquisitionHeaders(PortType):
    def __init__(self):
        super().__init__(name='acquisition_headers', dtype='object', shape=(None,))


class MRDHeader(PortType):
    def __init__(self):
        super().__init__(name='mrd_header', dtype='object', shape=())


class CoilTransform(PortType):
    def __init__(self):
        super().__init__(name='coil_transform', dtype='complex', shape=(None, None))


class NoiseCovariance(PortType):
    def __init__(self):
        super().__init__(name='noise_covariance', dtype='complex', shape=(None, None))


class ReconResidual(PortType):
    def __init__(self):
        super().__init__(name='recon_residual', dtype='float', shape=(None,))


class EigenvalueMaps(PortType):
    def __init__(self):
        super().__init__(name='eigenvalue_maps', dtype='complex', shape=(None, None, None))


class String(PortType):
    def __init__(self):
        super().__init__(name='str', dtype='str', shape=())


class Misc(PortType):
    def __init__(self, name: str = "misc"):
        super().__init__(name=name, dtype="object", shape=None)


ANY = Any()
KSPACE = KSpace()
CSM = CoilSensitivityMap()
SAMPLE_MASK = SamplingMask()
COIL_IMAGE = CoilImage()
IMAGE = Image()
NOISE = Noise()
AUXILIARY_DATA = AuxiliaryData()
ACQUISITION_HEADERS = AcquisitionHeaders()
MRD_HEADER = MRDHeader()
COIL_TRANSFORM = CoilTransform()
NOISE_COVARIANCE = NoiseCovariance()
RECON_RESIDUAL = ReconResidual()
EIGENVALUE_MAPS = EigenvalueMaps()
STRING = String()
MISC = Misc()
