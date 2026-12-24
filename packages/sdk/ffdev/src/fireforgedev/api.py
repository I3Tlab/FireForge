from functools import wraps

from fireforge import constants
from fireforge.api import client as api
from fireforgedev.session import get_session


def request(operation, arguments=None): return get_session().client.request(operation, arguments)

def handler(operation):
    def decorate(function):
        @wraps(function)
        def send(*args, **kwargs): return request(operation, function(*args, **kwargs))
        return send
    return decorate

def new_project(name, *, is_subgraph=False): return api.project.new(name, is_subgraph, request=request)
def open_project(name, *, is_subgraph=False): return api.project.open(name, is_subgraph, request=request)
def save_graph(name=None): return api.project.save(name, request=request)
def list_graphs(*, is_subgraph=False): return api.project.list_projects(is_subgraph, request=request)
def rename_graph(old, new, *, is_subgraph=False): return api.project.rename(old, new, is_subgraph, request=request)
def delete_graph(name, *, is_subgraph=False): return api.project.delete(name, is_subgraph, request=request)
def nodes(): return api.graph.current_nodes(request=request)
def registry(): return list(api.registry.read(request=request))
def inspect_node(name): return api.graph.inspect_node(name, request=request)
def add_node(nid, node_type, **params): return api.graph.add_node(nid, node_type, params, request=request)
def set_params(nid, **params): return api.graph.set_parameters(nid, params, request=request)
def set_position(nid, x, y): return api.graph.set_position(nid, x, y, request=request)
def positions(): return api.graph.list_positions(request=request)
def remove_node(nid): return api.graph.remove_node(nid, request=request)
def connections(): return api.graph.list_connections(request=request)
def connect(source, output, target, input): return api.graph.connect(source, output, target, input, request=request)
def validate(*, verbose=False): return api.project.validate(verbose, request=request)
def compile_graph(output=None, *, template=constants.DEFAULT_TEMPLATE, class_name=None, debug=None, verbose=False, color=None): return api.project.compile_project(output, template, class_name, debug or False, color, verbose, request=request)
def list_modules(*, is_subgraph=False): return api.compilation.list_modules(is_subgraph, request=request)
def reconstruct(module, infile, outfile="output.h5", *, port=0, in_group=None, out_group=None): return api.execution.reconstruct(module, infile, outfile, port, in_group, out_group, request=request)
def list_data(kind="input"): return api.data.list_data(kind, request=request)
def run_metric(reference, target): return api.data.metrics(reference, target, request=request)
def save_capture(infile, capture, variable): return api.diagnostics.save_capture(infile, capture, variable, request=request)
def list_captures(): return api.diagnostics.list_captures(request=request)
def debug(capture): return api.diagnostics.inspect_capture(capture, request=request)
def viewlog(kind): return api.diagnostics.read_log("validation" if kind == "validate" else kind, request=request)
def generate_phantom(name="phantom.h5", **options): return api.data.generate_phantom(name, request=request, **options)


def disconnect(*connection):
    if len(connection) == 1: return api.graph.disconnect(index=connection[0], request=request)
    source, output, target, input = connection
    return api.graph.disconnect(source, output, target, input, request=request)
