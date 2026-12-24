import json
import os
import uuid

import fireforge.constants as constants
from fireforge.state import state, state_manager

def save_manifest(outpath, mname=constants.DEF_MNAME):
    mname = mname.strip()
    if not mname or mname in {'.', '..'} or any(char in mname for char in '/\\:'):
        raise ValueError("Enter a manifest filename, not a path.")
    if not mname.lower().endswith('.ffm'):
        mname += '.ffm'
    if os.path.realpath(outpath) == os.path.realpath(constants.MANIFEST_DIR) and mname != constants.DEF_MNAME:
        raise ValueError("Save named manifests outside the managed manifest directory.")

    with open(os.path.join(constants.MANIFEST_DIR, constants.DEF_MNAME), "r", encoding="utf-8") as f:
        contents = json.load(f)

    saved_path = os.path.join(outpath, mname)
    with open(saved_path, 'w', encoding="utf-8") as f:
        json.dump(contents, f, indent=4)
    return saved_path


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


