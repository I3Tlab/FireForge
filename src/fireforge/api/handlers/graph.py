from copy import deepcopy
from pathlib import Path

from fireforge.graph.graph import Graph
from fireforge.nodelib.registry import REGISTRY
from fireforge.nodelib.port.port import port_type_name
from fireforge.state import state, state_manager
from fireforge.api.registry import syscall


def serialize_ports(ports):
    return {name: {"type": port_type_name(port.ptype),
                   "dtype": getattr(port.ptype, "dtype", None),
                   "shape": getattr(port.ptype, "shape", None)}
            for name, port in ports.items()}


def describe_node(node):
    return {"type": node.NAME, "class_name": node.__name__ if isinstance(node, type) else type(node).__name__,
            "inputs": serialize_ports(node.INPUTS),
            "outputs": serialize_ports(node.OUTPUTS),
            "parameters": deepcopy({name: dict(field) for name, field in node.PARAMS.items()}),
            "values": deepcopy({name: field.default for name, field in node.PARAMS.items()}
                               if isinstance(node, type) else node.get_params()),
            "is_subgraph": bool(getattr(node, "SUBGRAPH", False)),
            "color": getattr(node, "COLOR", None)}


@syscall("graph.read")
@state_manager
def read():
    path = state.project_path
    return {"name": state.project_name, "is_subgraph": state.graph.is_subgraph,
            "path": path, "saved": bool(path and Path(path).is_file()),
            "nodes": {nid: {"type": node.NAME, "parameters": deepcopy(node.get_params())}
                      for nid, node in state.graph.nodes.items()},
            "connections": [list(connection) for connection in state.graph.connections],
            "positions": deepcopy(state.node_pos)}


@syscall("graph.replace")
@state_manager
def replace(nodes, connections=None, positions=None):
    graph = Graph(is_subgraph=state.graph.is_subgraph)
    for nid, node in nodes.items():
        graph.add(nid, node["type"], **node.get("parameters", {}))
    for connection in connections or []:
        graph.connect(*connection)
    node_pos = {nid: [float(x), float(y)] for nid, (x, y) in (positions or {}).items() if nid in nodes}
    state.graph = graph
    state.node_pos = node_pos
    return read()


@syscall("graph.insert")
@state_manager
def insert(nodes, connections=None, positions=None, offset=None):
    graph = Graph(is_subgraph=state.graph.is_subgraph)
    aliases = {}
    new_nid = state.graph.next_node_id()
    for nid, node in nodes.items():
        graph.add(new_nid, node["type"], **node.get("parameters", {}))
        aliases[nid] = new_nid
        new_nid = graph.next_node_id()
    for source, output, target, input in connections or []:
        graph.connect(aliases[source], output, aliases[target], input)
    dx, dy = [float(value) for value in (offset if offset is not None else (0, 0))]
    node_pos = {aliases[nid]: [float(x) + dx, float(y) + dy]
                for nid, (x, y) in (positions or {}).items()}

    for nid, node in graph.nodes.items():
        state.graph.add_instance(nid, node)
    for connection in graph.connections:
        state.graph.connect(*connection)
    state.node_pos.update(node_pos)
    return {"node_ids": aliases}


@syscall("graph.node.add")
@state_manager
def add_node(node_id, node_type, params=None):
    if node_id is None:
        node_id = state.graph.next_node_id()
    if not isinstance(node_id, str) or not node_id:
        raise ValueError("Expected a nonempty node ID.")
    state.graph.add(node_id, node_type, **(params or {}))
    return {"node_id": node_id}


@syscall("graph.node.remove")
@state_manager
def remove_node(node_id=None, node_ids=None):
    if node_ids is not None and node_id is not None:
        raise ValueError("Supply node_id or node_ids, not both.")
    selected = list(node_ids) if node_ids is not None else [node_id]
    for nid in selected:
        if nid not in state.graph.nodes:
            raise ValueError(f"Node '{nid}' does not exist.")
    for nid in selected:
        state.graph.rmv(nid)
        state.node_pos.pop(nid, None)


@syscall("graph.node.set_parameters")
@state_manager
def set_parameters(node_id, params):
    node = state.graph.nodes[node_id]
    node.set_params(**params)
    return deepcopy(node.get_params())


@syscall("graph.node.set_position")
@state_manager
def set_position(node_id, x, y):
    state.graph.nodes[node_id]
    state.node_pos[node_id] = [float(x), float(y)]
    return list(state.node_pos[node_id])


@syscall("graph.nodes.set_parameters")
@state_manager
def set_parameters_batch(parameters):
    return {nid: set_parameters(nid, params) for nid, params in parameters.items()}


@syscall("graph.nodes.set_positions")
@state_manager
def set_positions(positions):
    return {nid: set_position(nid, *position) for nid, position in positions.items()}


@syscall("graph.connection.add")
@state_manager
def connect(source, output, target, input):
    state.graph.connect(source, output, target, input)
    return [source, output, target, input]


@syscall("graph.connection.remove")
@state_manager
def disconnect(source=None, output=None, target=None, input=None, connections=None):
    if connections is not None and any(value is not None for value in (source, output, target, input)):
        raise ValueError("Supply a connection or connections, not both.")
    selected = [tuple(connection) for connection in connections] if connections is not None else [(source, output, target, input)]
    for connection in selected:
        if len(connection) != 4:
            raise ValueError("Expected four values per connection.")
    for connection in selected:
        state.graph.rmv_connection(connection)
