import json
import os
import uuid

import fireforge.constants as constants
from fireforge.state import state, state_manager


def setup_node(nodes):
    out = {}

    for node in nodes:
        out[node] = {"type": nodes[node].NAME, "params": nodes[node].get_params()}

    return out

@state_manager
def save_graph(graph, node_pos, path):
    if path is None:
        raise ValueError(f"No Project Name Specified (got '{path}').")

    filename = os.path.basename(path)
    if not graph.is_subgraph:
        ext = '.ffg'
        if not filename.endswith(ext):
            filename += ext
        metadata = {
            "projname": state.project_name,
            "projtype": "fireforge.graph",
            "fireforge.version": constants.VERSION,
        }
        SAVE_PATH = constants.SAVE_PATH
    else:
        ext = '.ffsg'
        if not filename.endswith(ext):
            filename += ext
        metadata = {
            "projname": state.project_name,
            "projtype": "fireforge.subgraph",
            "fireforge.version": constants.VERSION,
        }
        SAVE_PATH = constants.SAVE_SUBGRAPH_PATH

    payload = {
        "metadata": metadata,
        "nodes": setup_node(graph.nodes),
        "node_pos": node_pos,
        "connections": graph.connections
    }

    os.makedirs(SAVE_PATH, exist_ok=True)
    full_path = os.path.join(SAVE_PATH, filename)

    temporary_path = os.path.join(SAVE_PATH, f'.{filename}.{uuid.uuid4().hex}.tmp')
    try:
        with open(temporary_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=4)
        os.replace(temporary_path, full_path)
    finally:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)

    if graph is state.graph:
        state.project_path = os.path.realpath(full_path)
        
    return ext, SAVE_PATH


