import json
import keyword
import os
import uuid
from copy import deepcopy
from pathlib import Path

from fireforge import constants


__all__ = [
    "add_manifest_engine_record",
    "add_manifest_node_record",
    "add_manifest_pallete_record",
    "empty_manifest",
    "get_manifest",
    "init_manifest",
    "import_manifest",
    "manifest_path",
    "node_name",
    "read_manifest",
    "rmv_manifest_engine_record",
    "rmv_manifest_node_record",
    "rmv_manifest_pallete_record",
    "write_manifest",
]

def manifest_path(mname=constants.DEF_MNAME):
    if mname != constants.DEF_MNAME:
        raise ValueError(f"The only managed manifest is {constants.DEF_MNAME!r}.")
    if not isinstance(mname, str) or not mname.strip():
        raise ValueError("A manifest name is required.")

    manifest_root = os.path.realpath(constants.MANIFEST_DIR)
    path = os.path.realpath(os.path.join(manifest_root, mname))

    try:
        is_contained = os.path.commonpath((manifest_root, path)) == manifest_root
    except ValueError:
        is_contained = False

    if not is_contained:
        raise ValueError(f"Manifest path escapes the manifest directory: {mname!r}")

    return path


def empty_manifest(mname):
    return {
        "name": mname,
        "registered_nodes": {},
        "registered_engines": {},
        "pallete_positions": {},
    }


def read_manifest(mname, *, create=True):
    path = manifest_path(mname)
    if not os.path.exists(path):
        if not create:
            return empty_manifest(mname)
        init_manifest(mname)

    with open(path, "r", encoding="utf-8") as manifest_file:
        manifest = json.load(manifest_file)

    if not isinstance(manifest, dict):
        raise ValueError(f"Manifest {mname!r} must contain a JSON object.")

    manifest.setdefault("name", mname)
    manifest.setdefault("registered_nodes", {})
    manifest.setdefault("registered_engines", {})
    manifest.setdefault("pallete_positions", {})

    return manifest


def write_manifest(mname, manifest):
    path = manifest_path(mname)
    manifest_dir = os.path.dirname(path)
    os.makedirs(manifest_dir, exist_ok=True)

    temporary_path = None
    try:
        temporary_path = os.path.join(
            manifest_dir,
            f".{os.path.basename(path)}.{uuid.uuid4().hex}.tmp",
        )
        with open(temporary_path, "w", encoding="utf-8") as manifest_file:
            json.dump(manifest, manifest_file, indent=4)
            manifest_file.write("\n")

        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and os.path.exists(temporary_path):
            os.remove(temporary_path)


def import_manifest(path):
    """Replace the canonical manifest on disk without loading its modules."""
    with open(path, "r", encoding="utf-8") as source:
        manifest = json.load(source)
    if not isinstance(manifest, dict):
        raise ValueError("A manifest must contain a JSON object.")
    manifest["name"] = constants.DEF_MNAME
    write_manifest(constants.DEF_MNAME, manifest)
    return manifest_path()


def node_name(node):
    return getattr(node, "NAME", node)


def init_manifest(mname=constants.DEF_MNAME):
    path = manifest_path(mname)
    if os.path.exists(path):
        return

    write_manifest(mname, empty_manifest(mname))


def get_manifest(mname=constants.DEF_MNAME):
    return deepcopy(read_manifest(mname))


def add_manifest_node_record(mname, path, section=None):
    # Import locally so simple manifest edits do not eagerly import the GUI and
    # the complete built-in node registry.
    from fireforge.manifest.load import discover_nodes

    node_path = os.path.realpath(os.fspath(path))
    nodes = discover_nodes(node_path)
    if not nodes:
        raise ValueError(f"No FireForge node classes were found in {node_path!r}.")
    if section is not None and (not isinstance(section, str) or not section.strip()):
        raise ValueError("A palette section name is required.")

    manifest = read_manifest(mname)
    for node_name in nodes:
        manifest["registered_nodes"][node_name] = node_path
        if section is not None:
            section_nodes = manifest["pallete_positions"].setdefault(section, [])
            if node_name not in section_nodes:
                section_nodes.append(node_name)
    write_manifest(mname, manifest)
    return tuple(nodes)


def add_manifest_pallete_record(mname, section, node):
    if not isinstance(section, str) or not section.strip():
        raise ValueError("A palette section name is required.")

    name = node_name(node)
    manifest = read_manifest(mname)
    section_nodes = manifest["pallete_positions"].setdefault(section, [])

    if name not in section_nodes:
        section_nodes.append(name)

    write_manifest(mname, manifest)
    return name


def rmv_manifest_node_record(mname, node, *, remove_palette=False, section=None):
    name = node_name(node)
    manifest = read_manifest(mname)
    removed = manifest["registered_nodes"].pop(name, None) is not None
    if remove_palette:
        for section_name, entries in manifest["pallete_positions"].items():
            if (section is None or section == section_name) and name in entries:
                manifest["pallete_positions"][section_name] = [entry for entry in entries if entry != name]
                removed = True
    write_manifest(mname, manifest)
    return removed


def rmv_manifest_pallete_record(mname, section, node):
    name = node_name(node)
    manifest = read_manifest(mname)
    section_nodes = manifest["pallete_positions"].get(section)

    if section_nodes is None:
        return False
    remaining_nodes = [
        recorded_node for recorded_node in section_nodes if recorded_node != name
    ]
    removed = len(remaining_nodes) != len(section_nodes)
    manifest["pallete_positions"][section] = remaining_nodes
    write_manifest(mname, manifest)
    return removed


def validate_engine_name(name):
    if (
        not isinstance(name, str)
        or not name.isidentifier()
        or keyword.iskeyword(name)
        or name.startswith("_")
    ):
        raise ValueError(
            "Engine name must be a Python identifier, excluding keywords "
            "and names beginning with '_'."
        )


def engine_source_path(path):
    source = Path(path).resolve()
    if source.name == "__init__.py" and source.is_file():
        source = source.parent
    if source.is_dir() or (source.is_file() and source.suffix == ".py"):
        return str(source)
    if not source.exists():
        raise FileNotFoundError(f"Engine source not found: {source}")
    raise ValueError(f"Engine source must be a .py file or directory: {source}")


def add_manifest_engine_record(mname, path, name):
    validate_engine_name(name)
    source = engine_source_path(path)
    manifest = read_manifest(mname, create=False)
    engines = manifest["registered_engines"]
    if name in engines:
        previous = engines[name]
        if os.path.normcase(os.path.realpath(previous)) != os.path.normcase(source):
            raise ValueError(
                f"Engine {name!r} is already registered at {previous!r}; "
                "unload it before registering a different source."
            )
    else:
        engines[name] = source
        write_manifest(mname, manifest)
    return name


def rmv_manifest_engine_record(mname, name):
    validate_engine_name(name)
    manifest = read_manifest(mname, create=False)
    engines = manifest["registered_engines"]
    removed = name in engines
    if removed:
        del engines[name]
        write_manifest(mname, manifest)
    return removed
