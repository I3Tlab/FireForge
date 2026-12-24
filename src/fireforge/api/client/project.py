from pathlib import Path

from fireforge import constants
from fireforge.api import transport
from fireforge.api.client import file, graph


def new(name=None, is_subgraph=False, *, request=None):
    return transport.request("project.new", {"name": name, "is_subgraph": is_subgraph}, send=request)


def open(name=None, is_subgraph=False, path=None, *, request=None):
    if path is not None:
        if name is not None:
            raise ValueError("Supply a project name or a relative path, not both.")
        if Path(path).is_absolute():
            raise ValueError('Expected a relative project path.')
        root = "subgraphs" if is_subgraph else "graphs"
    else:
        root, path = ("subgraphs" if is_subgraph else "graphs"), filename(name, is_subgraph)
    return transport.request("project.open", {"root": root, "path": str(path)}, send=request)


def save(name=None, *, request=None):
    return transport.request("project.save", {"name": name}, send=request)


def configure(is_subgraph=None, name=None, *, request=None):
    return transport.request("project.configure", {"is_subgraph": is_subgraph, "name": name}, send=request)


def validate(verbose=False, *, request=None):
    return transport.request("project.validate", {"verbose": verbose}, send=request)


def compile_project(output=None, template=constants.DEFAULT_TEMPLATE, class_name=None, debug=False, color=None, verbose=False, *, request=None):
    return transport.request("project.compile", {"output": output, "template": template, "class_name": class_name,
                             "debug": debug, "color": color, "verbose": verbose}, send=request)


def filename(name, is_subgraph=False):
    suffix = ".ffsg" if is_subgraph else ".ffg"
    if not isinstance(name, str) or not name.strip() or any(c in name for c in "/\\:") or name in (".", ".."):
        raise ValueError("Expected a project name, not a path.")
    return name.removesuffix(suffix) + suffix


def read(name, is_subgraph=False, *, request=None):
    return file.read_json("subgraphs" if is_subgraph else "graphs", filename(name, is_subgraph), request=request)


def list_projects(is_subgraph=False, *, request=None):
    suffix = ".ffsg" if is_subgraph else ".ffg"
    return [{"name": Path(entry["name"]).stem, "path": entry["path"]}
            for entry in file.list_files("subgraphs" if is_subgraph else "graphs", recursive=True, request=request)
            if not entry["is_dir"] and entry["name"].endswith(suffix)]


def rename(name, new_name, is_subgraph=False, *, request=None):
    result = file.rename_file("subgraphs" if is_subgraph else "graphs", filename(name, is_subgraph),
                              filename(new_name, is_subgraph), request=request)
    return {"name": Path(result["name"]).stem, "path": result["path"]}


def delete(name, is_subgraph=False, *, request=None):
    return file.delete_file("subgraphs" if is_subgraph else "graphs", filename(name, is_subgraph), request=request)


def info(name=None, is_subgraph=False, *, request=None):
    if name is not None:
        return file.stat_file("subgraphs" if is_subgraph else "graphs", filename(name, is_subgraph), request=request)
    return {key: value for key, value in graph.read(request=request).items() if key in ("name", "is_subgraph", "path", "saved")}
