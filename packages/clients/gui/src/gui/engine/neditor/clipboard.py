from copy import deepcopy

from fireforge.api.client import graph as graph_api


clipboard = None


def has_nodes():
    return bool(clipboard and clipboard["nodes"])


def copy_nodes(graph, selected):
    global clipboard

    clipboard = {
        "nodes": {nid: deepcopy(node) for nid, node in graph["nodes"].items() if nid in selected},
        "positions": {nid: deepcopy(graph["positions"].get(nid, [250, 250])) for nid in selected},
        "connections": [list(connection) for connection in graph["connections"]
                        if connection[0] in selected and connection[2] in selected],
    }


def paste_nodes(position):
    result = graph_api.insert(**clipboard, offset=[position[0] // 2, position[1] // 2])
    return list(result["node_ids"].values())
