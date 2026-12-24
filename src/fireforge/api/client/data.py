from fireforge.api import transport
from fireforge.api.client import file


def list_data(kind='input', *, request=None):
    if kind is None:
        return list_data("input", request=request) + list_data("output", request=request)
    return [{"name": entry["name"], "path": entry["path"]}
            for entry in file.list_files(kind, recursive=True, request=request) if not entry["is_dir"]]

def info(name, kind='input', *, request=None):
    return file.stat_file(kind, name, request=request)

def read_data(name, kind='input', *, request=None):
    return file.read_file(kind, name, request=request)

def rename(name, new_name, kind='input', *, request=None):
    return file.rename_file(kind, name, new_name, request=request)

def delete(name, kind='input', *, request=None):
    return file.delete_file(kind, name, request=request)

def metrics(reference, target, *, request=None):
    return transport.request('data.metrics', {'reference': reference, 'target': target}, send=request)

def generate_phantom(name='phantom.h5', *, request=None, **options):
    return transport.request('data.phantom.generate', {'name': name, **options}, send=request)
