import hashlib
import importlib
import importlib.machinery
import importlib.util
import os
import sys

from fireforge import constants
from fireforge.logger.stdout.init import initlogger
from fireforge.manifest.api import manifest_path, read_manifest


def module_name(path):
    path_hash = hashlib.sha256(os.fsencode(path)).hexdigest()[:16]
    return f"_fireforge_manifest_node_{path_hash}"


def load_module(path):
    node_path = os.path.realpath(os.fspath(path))
    if not os.path.isfile(node_path):
        raise FileNotFoundError(f"Manifest node module not found: {node_path}")

    spec = importlib.util.spec_from_file_location(module_name(node_path), node_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to create an import spec for {node_path!r}.")

    module = importlib.util.module_from_spec(spec)
    previous_module = sys.modules.get(spec.name)
    sys.modules[spec.name] = module

    try:
        if isinstance(spec.loader, importlib.machinery.SourceFileLoader):
            source = spec.loader.get_source(spec.name)
            exec(compile(source, node_path, "exec"), module.__dict__)
        else:
            spec.loader.exec_module(module)
    except Exception:
        if previous_module is None:
            sys.modules.pop(spec.name, None)
        else:
            sys.modules[spec.name] = previous_module
        raise

    return module


def clear_engine_imports(name):
    prefix = f"fireforgekit.engines.{name}"
    cached = [key for key in sys.modules if key == prefix or key.startswith(prefix + ".")]
    for key in sorted(cached, key=lambda key: key.count("."), reverse=True):
        module = sys.modules.pop(key)
        parent_name, _, attribute = key.rpartition(".")
        parent = sys.modules.get(parent_name)
        if parent is not None and vars(parent).get(attribute) is module:
            vars(parent).pop(attribute, None)
    importlib.invalidate_caches()


def discover_nodes(path):
    module = load_module(path)
    nodes = {}

    for value in vars(module).values():
        if not isinstance(value, type) or value.__module__ != module.__name__:
            continue

        node_name = getattr(value, "NAME", None)
        if not isinstance(node_name, str) or not node_name or node_name == "base":
            continue
        if node_name in nodes:
            raise ValueError(
                f"Node name {node_name!r} is defined more than once in {os.fspath(path)!r}."
            )

        nodes[node_name] = value

    return nodes


def load_nodes(registered_nodes, base_dir=None):
    loaded_nodes = {}
    modules = {}

    for recorded_name, recorded_path in registered_nodes.items():
        if not isinstance(recorded_name, str) or not recorded_name:
            raise ValueError("Manifest node names must be non-empty strings.")
        if not isinstance(recorded_path, str) or not recorded_path:
            raise ValueError(f"Manifest path for node {recorded_name!r} is invalid.")

        node_path = recorded_path
        if not os.path.isabs(node_path) and base_dir is not None:
            node_path = os.path.join(base_dir, node_path)
        node_path = os.path.realpath(node_path)
        with initlogger.handler(f"Load manifest node {recorded_name!r} from {node_path}", wrap_errors=False):
            if node_path not in modules:
                modules[node_path] = discover_nodes(node_path)

            try:
                loaded_nodes[recorded_name] = modules[node_path][recorded_name]
            except KeyError as error:
                available = ", ".join(sorted(modules[node_path])) or "none"
                raise ValueError(
                    f"Node {recorded_name!r} was not found in {node_path!r}; "
                    f"available node names: {available}."
                ) from error

    return loaded_nodes


def add_to_registry(nodes, registry=None):
    if registry is None:
        from fireforge.nodelib.registry import REGISTRY

        registry = REGISTRY

    registry.update(nodes)
    return registry


def add_to_pallete(pallete_positions, registry=None, pallete=None):
    """Compatibility wrapper for the palette API."""
    from fireforge.nodelib.palette import add_to_pallete as add

    return add(pallete_positions, registry=registry, pallete=pallete)


def load_manifest(mname=constants.DEF_MNAME, registry=None, pallete=None):
    manifest = read_manifest(mname)
    manifest_dir = os.path.dirname(manifest_path(mname))
    nodes = load_nodes(manifest["registered_nodes"], base_dir=manifest_dir)

    if registry is None:
        from fireforge.nodelib.registry import REGISTRY

        registry = REGISTRY
    if pallete is None:
        from fireforge.nodelib.palette import PALLETE

        pallete = PALLETE

    # Validate palette references against the future registry before changing
    # either shared runtime structure.
    prospective_registry = dict(registry)
    prospective_registry.update(nodes)
    add_to_pallete(
        manifest["pallete_positions"],
        registry=prospective_registry,
        pallete={},
    )

    add_to_registry(nodes, registry=registry)
    initlogger(f"Registered {len(nodes)} manifest nodes; registry contains {len(registry)} nodes")
    add_to_pallete(
        manifest["pallete_positions"],
        registry=registry,
        pallete=pallete,
    )
    initlogger(f"Updated {len(manifest['pallete_positions'])} manifest palette sections")
    return nodes
