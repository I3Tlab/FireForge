import dearpygui.dearpygui as dpg

from fireforge.api.client import graph as graph_api
from gui.engine.console.console import log
from gui.engine.neditor import clipboard
from gui.engine.neditor import render


def process_tag(attr_tag):
    if attr_tag is None:
        return None, None

    if not isinstance(attr_tag, str):
        try:
            attr_tag = dpg.get_item_alias(attr_tag)
        except Exception:
            attr_tag = str(attr_tag)

    if not isinstance(attr_tag, str):
        return None, None

    if '_out_' in attr_tag:
        node_id, _, port = attr_tag.partition('_out_')
        return node_id, port
    if '_in_' in attr_tag:
        node_id, _, port = attr_tag.partition('_in_')
        return node_id, port

    return None, None


def process_data(sender, app_data):
    a1, a2 = app_data

    src, src_port = process_tag(a1)
    dst, dst_port = process_tag(a2)

    return src, src_port, dst, dst_port


def edit(method, *args):
    try:
        render.refresh_node_pos()
        render.refresh_node_params()
        return True, method(*args)
    except RuntimeError as error:
        log(str(error), "ERR")
        return False, None


def on_link(sender, app_data):
    src, src_port, dst, dst_port = process_data(sender, app_data)

    def connect():
        graph_api.connect(src, src_port, dst, dst_port)

    changed, _ = edit(connect)
    render.rebuild_node_editor(flush=False)
    if changed:
        log(f"Connected {src}:{src_port} -> {dst}:{dst_port}")


def on_delink(s, a, u):
    deleted_link_tag = dpg.get_item_alias(a)

    def disconnect():
        connection = next((tuple(connection) for connection in graph_api.list_connections()
                           if render.get_link_tag(*connection) == deleted_link_tag), None)
        if connection is not None:
            graph_api.disconnect(*connection)
        return connection

    _, connection = edit(disconnect)
    render.rebuild_node_editor(flush=False)
    if connection is not None:
        src, src_port, dst, dst_port = connection
        log(f"Disconnected {src}.{src_port} -> {dst}:{dst_port}")


def copy_selected_nodes():
    selected = dpg.get_selected_nodes('node_editor_interface')
    selected = {dpg.get_item_alias(nid) or nid for nid in selected}
    selected.discard(None)
    if not selected:
        return
    render.refresh_node_pos()
    render.refresh_node_params()
    graph = graph_api.read()

    clipboard.copy_nodes(graph, selected & graph["nodes"].keys())


def paste_cache():
    if not clipboard.has_nodes():
        return
    changed, pasted = edit(clipboard.paste_nodes, dpg.get_mouse_pos())
    render.rebuild_node_editor(flush=False)
    if changed:
        log(f"Pasted Nodes: {pasted}")


def delete_selected_links():
    selected = dpg.get_selected_links('node_editor_interface')
    if not selected:
        return
    selected_set = {dpg.get_item_alias(link) or link for link in selected}
    selected_set.discard(None)

    def delete():
        connections = [connection for connection in graph_api.list_connections()
                       if render.get_link_tag(*connection) in selected_set]
        graph_api.disconnect_batch(connections)

    changed, _ = edit(delete)
    render.rebuild_node_editor(flush=False)
    if changed:
        log(f"Deleted links: {selected_set}")


def delete_selected_nodes():
    selected = dpg.get_selected_nodes('node_editor_interface')
    if not selected:
        return
    selected = [dpg.get_item_alias(nid) or nid for nid in selected]
    selected_set = {nid for nid in selected if nid is not None}
    if not selected_set:
        return

    def delete():
        graph_api.remove_nodes(selected_set)

    changed, _ = edit(delete)
    dpg.clear_selected_nodes('node_editor_interface')
    render.rebuild_node_editor(flush=False)
    if changed:
        log(f"Deleted Nodes: {selected}")


def clear_graph():
    def clear():
        graph_api.replace({})
        render.flush_internal_node_registry()

    changed, _ = edit(clear)
    render.rebuild_node_editor(flush=False)
    if changed:
        log("Cleared Graph", "OK")


def spawn_node(u):
    def add():
        return graph_api.add_node(None, u)["node_id"]

    changed, nid = edit(add)
    render.rebuild_node_editor(flush=False)
    if changed:
        log(f"Node ({nid}) - {u} Added")
