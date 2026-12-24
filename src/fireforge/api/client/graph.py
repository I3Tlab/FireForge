from fireforge.api import transport
from fireforge.api.client import registry


def list_nodes(details=False, *, request=None):
    nodes = registry.read(request=request)
    return nodes if details else list(nodes)


def inspect_type(node_type, *, request=None):
    return registry.read(request=request)[node_type]


def refresh_registry(*, request=None):
    return registry.refresh(request=request)


def read(*, request=None):
    return transport.request('graph.read', {}, send=request)

def replace(nodes, connections=None, positions=None, *, request=None):
    return transport.request('graph.replace', {'nodes': nodes, 'connections': connections,
                             'positions': positions}, send=request)


def insert(nodes, connections=None, positions=None, offset=None, *, request=None):
    return transport.request('graph.insert', {'nodes': nodes, 'connections': connections,
                             'positions': positions, 'offset': offset}, send=request)


def clear(*, request=None):
    return replace({}, request=request)

def inspect_node(node_id, *, request=None):
    nodes = read(request=request)["nodes"]
    if node_id not in nodes:
        return inspect_type(node_id, request=request)
    node = nodes[node_id]
    return dict(inspect_type(node["type"], request=request), values=node["parameters"])

def add_node(node_id, node_type, params=None, *, request=None):
    return transport.request('graph.node.add', {'node_id': node_id, 'node_type': node_type,
                             'params': params}, send=request)


def remove_node(node_id, *, request=None):
    return transport.request('graph.node.remove', {'node_id': node_id}, send=request)


def remove_nodes(node_ids, *, request=None):
    return transport.request('graph.node.remove', {'node_ids': list(node_ids)}, send=request)


def set_parameters(node_id, params, *, request=None):
    return transport.request('graph.node.set_parameters', {'node_id': node_id, 'params': params}, send=request)


def set_position(node_id, x, y, *, request=None):
    return transport.request('graph.node.set_position', {'node_id': node_id, 'x': x, 'y': y}, send=request)


def set_parameters_batch(parameters, *, request=None):
    return transport.request('graph.nodes.set_parameters', {'parameters': parameters}, send=request)


def set_positions(positions, *, request=None):
    return transport.request('graph.nodes.set_positions', {'positions': positions}, send=request)


def connect(source, output, target, input, *, request=None):
    return transport.request('graph.connection.add', {'source': source, 'output': output,
                             'target': target, 'input': input}, send=request)


def disconnect(source=None, output=None, target=None, input=None, index=None, *, request=None):
    if index is not None:
        if not isinstance(index, int) or index < 0:
            raise ValueError("Connection index must be a nonnegative integer.")
        source, output, target, input = list_connections(request=request)[index]
    return transport.request('graph.connection.remove', {'source': source, 'output': output,
                             'target': target, 'input': input}, send=request)


def disconnect_batch(connections, *, request=None):
    return transport.request('graph.connection.remove', {'connections': connections}, send=request)


def current_nodes(*, request=None):
    return read(request=request)["nodes"]

def list_connections(*, request=None):
    return read(request=request)["connections"]

def list_positions(*, request=None):
    return read(request=request)["positions"]
