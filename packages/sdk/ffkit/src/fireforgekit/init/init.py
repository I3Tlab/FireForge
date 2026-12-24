from importlib.metadata import PackageNotFoundError, version

from fireforge import constants as fireforge_constants
from fireforge.init.diagnostics import report_manifest
from fireforge.manifest.api import read_manifest

class InitException(Exception):
    pass


def init():
    from fireforgekit.init.log import initlogger

    try:
        kit_version = version("fireforgekit")
    except PackageNotFoundError:
        kit_version = "development"

    manifest = None
    try:
        with initlogger.handler("Inspect external registrations", wrap_errors=False):
            manifest = read_manifest(fireforge_constants.DEF_MNAME, create=False)
            report_manifest(initlogger, manifest, fireforge_constants.DEF_MNAME)
    except (OSError, ValueError):
        manifest = None

    summary = (
        f"{len(manifest['registered_nodes'])} registered nodes | "
        f"{len(manifest['registered_engines'])} registered engines"
        if manifest is not None else "manifest needs attention"
    )
    initlogger(f"FireForge Kit {kit_version} ready | {summary}", "READY")
    
