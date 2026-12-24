from pathlib import Path

from fireforge import constants
from fireforge.api.client import file, project


def validate(verbose=False, *, request=None):
    return project.validate(verbose, request=request)


def list_templates(*, request=None):
    return [Path(entry["name"]).name for entry in file.list_files("templates", "templates", recursive=True, request=request)
            if not entry["is_dir"] and entry["name"].endswith(".py")]


def compile_graph(output=None, template=constants.DEFAULT_TEMPLATE, debug=False, verbose=False, *, request=None):
    return project.compile_project(output, template=template, debug=debug, verbose=verbose, request=request)


def compile_subgraph(class_name, output=None, color=None, verbose=False, *, request=None):
    return project.compile_project(output, class_name=class_name, color=color, verbose=verbose, request=request)


def list_modules(is_subgraph=False, *, request=None):
    return [entry["path"] for entry in list_library("subgraph_modules" if is_subgraph else "modules", request=request)]


def read_module(name, is_subgraph=False, *, request=None):
    return file.read_text("subgraph_modules" if is_subgraph else "modules", name.removesuffix(".py") + ".py", request=request)


def rename_module(name, new_name, is_subgraph=False, *, request=None):
    return file.rename_file("subgraph_modules" if is_subgraph else "modules", name.removesuffix(".py") + ".py",
                            new_name.removesuffix(".py") + ".py", request=request)


def delete_module(name, is_subgraph=False, *, request=None):
    return file.delete_file("subgraph_modules" if is_subgraph else "modules", name.removesuffix(".py") + ".py", request=request)


def list_library(kind, *, request=None):
    suffixes = {"graphs": ".ffg", "subgraphs": ".ffsg", "modules": ".py", "subgraph_modules": ".py", "templates": ".py"}
    if kind not in suffixes:
        raise ValueError(f"Unknown file root: {kind}")
    entries = file.list_files(kind, recursive=True, request=request)
    result = []
    for entry in entries:
        if entry["is_dir"] or not entry["name"].endswith(suffixes[kind]):
            continue
        metadata = entry["metadata"]
        if kind == "modules" and not metadata.get("fireforge"):
            continue
        if kind == "subgraph_modules" and "internal_name" not in metadata:
            continue
        result.append(dict(entry, **metadata))
    return result
