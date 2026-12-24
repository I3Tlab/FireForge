from fireforge import constants
from fireforge.logger.stdout.init import initlogger
from fireforge.init.diagnostics import report_manifest
from fireforge.manifest.api import get_manifest
from fireforge.manifest.api import init_manifest as ensure_manifest
from fireforge.manifest.load import load_manifest


def init_manifest(
    mname=constants.DEF_MNAME,
    *,
    registry=None,
    pallete=None,
):
    with initlogger.handler(f"Loading node manifest {mname!r}"):
        ensure_manifest(mname)
        report_manifest(initlogger, get_manifest(mname), mname)
        return load_manifest(mname, registry=registry, pallete=pallete)
