from fireforge import constants
from fireforge.api.client import file


def read_manifest(*, request=None):
    return file.read_json("manifests", constants.DEF_MNAME, request=request)
