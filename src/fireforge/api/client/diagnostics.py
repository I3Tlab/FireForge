from fireforge.api import transport
from fireforge.api.client import file


def read_log(kind, *, request=None):
    paths = {"validation": "validation.log", "compilation": "compilation.log", "subgraph-compilation": "subgraph_compilation.log",
             "server": "server.log", "client": "client.log"}
    try:
        return file.read_text("logs", paths[kind], request=request)
    except (FileNotFoundError, RuntimeError) as error:
        if isinstance(error, FileNotFoundError) or str(error).startswith("FileNotFoundError:"):
            return "File not found."
        raise

def list_captures(*, request=None): return [{"name": entry["name"], "path": entry["path"]} for entry in file.list_files("captures", request=request) if entry["is_dir"]]

def list_capture_files(name, *, request=None):
    file.stat_file("captures", name, request=request)
    return [entry["path"] for entry in file.list_files("captures", name, recursive=True, request=request)
            if not entry["is_dir"] and entry["name"].endswith(".npy")]

def read_capture(name, filename, *, request=None):
    if filename.startswith(("/", "\\")) or ".." in filename.replace("\\", "/").split("/"):
        raise ValueError("Capture filename escapes its folder.")
    return file.read_file("captures", name + "/" + filename, request=request)

def inspect_capture(name, *, request=None):
    return transport.request('capture.inspect', {'name': name}, send=request)

def save_capture(infile, capture, variable, *, request=None):
    return transport.request('capture.save', {'infile': infile, 'capture': capture, 'variable': variable}, send=request)

def delete_capture(name, *, request=None):
    return file.delete_file("captures", name, recursive=True, request=request)
