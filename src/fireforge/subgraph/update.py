import os
import importlib.util
from pathlib import Path

import fireforge.constants as constants
from fireforge.logger.stdout.init import initlogger

from fireforge.nodelib.registry import REGISTRY
from fireforge.nodelib.palette import (
    SG_PALLETE,
    add_to_pallete,
    clear_pallete_section,
)


def clear_registry():
    to_remove = [name for name in REGISTRY if hasattr(REGISTRY[name], "SUBGRAPH")]
    for name in to_remove:
        del REGISTRY[name]
    clear_pallete_section("SubGraphs", pallete=SG_PALLETE)
    return len(to_remove)


def discover_modules():
    module_files = []
    for directory, _, filenames in os.walk(constants.SUBGRAPH_OUTPUT_DIR):
        for filename in filenames:
            if filename.endswith(".py") and filename != "compiled_subgraph_tmp.py":
                module_files.append(Path(directory) / filename)
    return sorted(module_files)


def load_module(path):
    path = Path(path)
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    for obj in vars(module).values():
        if not isinstance(obj, type):
            continue
        if getattr(obj, "NAME", None) == "base" or not hasattr(obj, "SUBGRAPH"):
            continue
        REGISTRY[obj.NAME] = obj
        add_to_pallete({"SubGraphs": [obj.NAME]}, pallete=SG_PALLETE)


def update_registry():
    clear_registry()
    for path in discover_modules():
        load_module(path)


def init_clear_registry():
    with initlogger.handler("Clear previous subgraph registrations and palette", wrap_errors=False):
        return clear_registry()


def init_discover_modules():
    with initlogger.handler(f"Discover subgraph modules in {constants.SUBGRAPH_OUTPUT_DIR}", wrap_errors=False):
        modules = discover_modules()
        initlogger(f"Discovered {len(modules)} subgraph modules", "INFO")
        return modules


def init_load_module(path):
    with initlogger.handler(f"Load subgraph module: {path}", wrap_errors=False):
        load_module(path)


def init_update_registry():
    with initlogger.handler(f"Update subgraph registry from {constants.SUBGRAPH_OUTPUT_DIR}", wrap_errors=False):
        init_clear_registry()
        for path in init_discover_modules():
            init_load_module(path)
