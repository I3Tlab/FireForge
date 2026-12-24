from pathlib import Path

from fireforge import constants
from fireforge.api.client import file


def read_manifest(*, request=None):
    return file.read_json("manifests", constants.DEF_MNAME, request=request)


def export_manifest(directory, name=constants.DEF_MNAME, *, request=None):
    name = name.strip()
    if not name or name in (".", "..") or any(c in name for c in "/\\:"):
        raise ValueError("Enter a manifest filename, not a path.")
    if not name.lower().endswith(".ffm"):
        name += ".ffm"
    destination = str((Path(directory) / name).resolve())
    contents = file.read_bytes("manifests", constants.DEF_MNAME, request=request)
    Path(destination).write_bytes(contents)
    return {"path": destination}
