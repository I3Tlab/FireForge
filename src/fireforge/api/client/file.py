from base64 import b64decode
import json

from fireforge.api import transport


def list_files(root, path="", recursive=False, *, request=None):
    return transport.request("file.list", {"root": root, "path": path, "recursive": recursive}, send=request)


def stat_file(root, path, *, request=None):
    return transport.request("file.stat", {"root": root, "path": path}, send=request)


def read_file(root, path, *, request=None):
    return transport.request("file.read", {"root": root, "path": path}, send=request)


def copy_file(root, path, destination_root, destination, *, request=None):
    return transport.request("file.copy", {"root": root, "path": path,
                             "destination_root": destination_root, "destination": destination}, send=request)


def rename_file(root, path, new_path, *, request=None):
    return transport.request("file.rename", {"root": root, "path": path, "new_path": new_path}, send=request)


def delete_file(root, path, recursive=False, *, request=None):
    return transport.request("file.delete", {"root": root, "path": path, "recursive": recursive}, send=request)


def read_bytes(root, path, *, request=None):
    return b64decode(read_file(root, path, request=request))


def read_text(root, path, *, request=None):
    return read_bytes(root, path, request=request).decode("utf-8")


def read_json(root, path, *, request=None):
    return json.loads(read_text(root, path, request=request))
