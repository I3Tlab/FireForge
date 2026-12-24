import os
import json

from fireforge import constants
from fireforge.state import state, state_manager
from fireforge.graph.graph import Graph
from fireforge.nodelib.registry import REGISTRY


def get_graph_content(graph_name, directory=None):
    if directory is None:
        directory = constants.SAVE_PATH
    with open(os.path.join(directory, graph_name), "r", encoding="utf-8") as f:
        return json.load(f)


def load_nodes(node_payload):
    nodes = {}
    for nid in node_payload:
        node_type = node_payload[nid]["type"]
        node = REGISTRY[node_type]()
        params = node_payload[nid].get("params", {})

        if params == {"params": {}} and "params" not in node.PARAMS:
            params = {}

        for name, value in params.items():
            node.set_param(name, value)

        nodes[nid] = node

    return nodes


def graph_from_payload(payload):
    project_type = payload["metadata"]["projtype"]
    graph = Graph(is_subgraph=project_type == 'fireforge.subgraph')
    for nid, node in load_nodes(payload["nodes"]).items():
        graph.add_instance(nid, node)
    for connection in payload["connections"]:
        graph.connect(*connection)
    return graph


def load_graph(graph_path):
    return graph_from_payload(get_graph_content(graph_path, directory=""))


@state_manager
def open_project(graph_path, project_name=None):
    payload = get_graph_content(graph_path, directory="")
    graph = graph_from_payload(payload)
    positions = payload.get("node_pos") or {}
    if project_name is None:
        project_name = os.path.splitext(os.path.basename(graph_path))[0]

    state_manager.set_project(graph, project_name, positions, project_path=os.path.realpath(graph_path))
    return graph


def get_node_pos(graph_path):
    return get_graph_content(graph_path, directory="")["node_pos"]
