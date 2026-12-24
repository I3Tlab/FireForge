import importlib
import importlib.abc
import importlib.machinery
import importlib.util
from pathlib import Path
import sys

from fireforge import constants
from fireforge.manifest.api import (
    add_manifest_engine_record,
    engine_source_path,
    read_manifest,
    rmv_manifest_engine_record,
    validate_engine_name,
)
from fireforgekit.init.log import initlogger
from fireforge.manifest.load import clear_engine_imports


NAMESPACE = "fireforgekit.engines"


def engine_manifest():
    return read_manifest(constants.DEF_MNAME, create=False)


def load_engine_module(path, name):
    add_manifest_engine_record(constants.DEF_MNAME, path, name)
    importlib.invalidate_caches()
    return f"{NAMESPACE}.{name}"


def unload_engine_module(name):
    removed = rmv_manifest_engine_record(constants.DEF_MNAME, name)
    clear_engine_imports(name)
    return removed


def list_engines():
    return dict(engine_manifest()["registered_engines"])


class EngineLoader(importlib.machinery.SourceFileLoader):
    def exec_module(self, module):
        with initlogger.handler(f"Load engine {module.__name__!r} from {self.path}", wrap_errors=False):
            super().exec_module(module)


class EngineFinder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        prefix = NAMESPACE + "."
        if not fullname.startswith(prefix):
            return None
        name = fullname[len(prefix):]
        if "." in name:
            # Package search paths handle children and relative imports normally.
            return None

        engines = engine_manifest()["registered_engines"]
        if name not in engines:
            raise ModuleNotFoundError(
                f"Engine {name!r} is not registered. Use "
                f"load_engine_module(path, {name!r}) or 'load engine <path> {name}'.",
                name=fullname,
            )
        source = Path(engines[name])
        if not source.exists():
            raise ModuleNotFoundError(
                f"Registered source for engine {name!r} was not found: {source}",
                name=fullname,
            )

        if source.is_dir():
            initializer = source / "__init__.py"
            if initializer.is_file():
                return importlib.util.spec_from_file_location(
                    fullname, initializer, loader=EngineLoader(fullname, str(initializer)),
                    submodule_search_locations=[str(source)]
                )
            spec = importlib.machinery.ModuleSpec(fullname, loader=None, is_package=True)
            spec.submodule_search_locations = [str(source)]
            initlogger(f"Resolved namespace engine {fullname!r} at {source}", "INFO")
            return spec
        if source.is_file() and source.suffix == ".py":
            return importlib.util.spec_from_file_location(
                fullname, source, loader=EngineLoader(fullname, str(source))
            )
        raise ImportError(
            f"Registered source for engine {name!r} must be a .py file "
            f"or directory: {source}", name=fullname,
        )


def install_engine_finder():
    if not any(isinstance(finder, EngineFinder) for finder in sys.meta_path):
        sys.meta_path.insert(0, EngineFinder())


load_engine = load_engine_module
unload_engine = unload_engine_module
