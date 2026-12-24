import time

import dearpygui.dearpygui as dpg

from fireforge.api.client import graph as graph_api


from fireforge.api.client import file as file_api
from gui.filesystem import organizer
from gui.api.window import FireForgeWindow
from gui.ui.theme import bind_library_theme
from gui.engine.console.console import log

GRAPH_SUMMARY_WINDOW = FireForgeWindow('graph_summary_window', height=220, width=300, center=True)
RENAME_GRAPH_FILE_WINDOW = FireForgeWindow('rename_graph_file', height=100, width=300, center=True)
DELETE_GRAPH_FILE_WINDOW = FireForgeWindow('delete_graph_file', height=100, width=200, center=True)


def on_close(*args):
    GRAPH_SUMMARY_WINDOW.close()
    RENAME_GRAPH_FILE_WINDOW.close()
    DELETE_GRAPH_FILE_WINDOW.close()


def on_rename_graph_file(s, a, u):
    old = u
    new = dpg.get_value('new_graph_name')
    
    if new.endswith('.ffg'):
        log("'.ffg' extension detected, removing.", "WARN")
        
        new = new[:-4]
    
    file_api.rename_file("graphs", old + ".ffg", new + ".ffg")
    organizer.rename_item("graph", old + ".ffg", new + ".ffg")
    rebuild_graph_manager_panel()
    on_close()
    log(f"Renamed '{old}' to '{new}'", "OK")

def on_delete_graph_file(s, a, u):
    graph_name = u
    
    file_api.delete_file("graphs", graph_name + ".ffg")
    organizer.remove_item("graph", graph_name + ".ffg")
    rebuild_graph_manager_panel()
    on_close()
    log(f"Deleted '{graph_name}'", "OK")

def open_rename_graph_file_popup(s, a, u):
    graph_name = u
    
    if graph_api.read()["name"] == graph_name and not graph_api.read()["is_subgraph"]:
        log(f"'{graph_name}' is currently in use. Please unload it to edit / delete.", "ERR")
        return
    
    with RENAME_GRAPH_FILE_WINDOW.open(label='Rename Graph File', modal=True, on_close=on_close, no_resize=True):
        dpg.add_text("Hint: Don't end the graph name with '.ffg'", color=(200, 200, 200))
        with dpg.group(horizontal=True):
            dpg.add_input_text(tag='new_graph_name', default_value=graph_name, hint='Enter New Filename', on_enter=True, callback=on_rename_graph_file, user_data=graph_name)
            dpg.add_button(label='Enter', callback=on_rename_graph_file, user_data=graph_name)

        dpg.focus_item('new_graph_name')
        
def open_delete_graph_file_popup(s, a, u):
    graph_name = u
    
    if graph_api.read()["name"] == graph_name and not graph_api.read()["is_subgraph"]:
        log(f"'{graph_name}' is currently in use. Please unload it to edit / delete.", "ERR")
        return
    
    with DELETE_GRAPH_FILE_WINDOW.open(label='Delete Graph File', modal=True, on_close=on_close, no_resize=True):
        with dpg.group():
            dpg.add_text("WARNING: CAN NOT BE UNDONE", color=(255, 165, 0))
            dpg.add_button(label='Delete', callback=on_delete_graph_file, user_data=graph_name, width=-1)


def on_load_graph_file(s, a, u):
    from gui.filesystem.load import open_project

    open_project(u, on_close=on_close, root="graphs")


def open_graph_popup(s, a, u):
    graph = u
    graph_name = u[:-4] if u.endswith('.ffg') else u

    n_nodes, n_connections, size, mtime = extract_graph_info(graph)

    mtime_str = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(mtime)) if mtime else 'N/A'
    size_k = f"{size/1024:.1f}KB"
    
    with GRAPH_SUMMARY_WINDOW.open(label=f'{graph}', on_close=on_close, no_resize=True):
        dpg.add_text(graph_name)
        dpg.add_separator()
        
        dpg.add_text(f"Nodes: {n_nodes}")
        dpg.add_text(f"Connections: {n_connections}")
        dpg.add_separator()
        dpg.add_text(f"Size: {size_k}")
        dpg.add_text(f"Last Modified: {mtime_str}")
        dpg.add_separator()
        dpg.add_spacer()
        
        with dpg.group(horizontal=True):
            dpg.add_button(label='Load', width=75, callback=on_load_graph_file, user_data=graph)
            dpg.add_button(label='Rename', width=75, callback=open_rename_graph_file_popup, user_data=graph_name)
            dpg.add_button(label='Delete', width=-1, callback=open_delete_graph_file_popup, user_data=graph_name)

def extract_graph_info(graph):
    info = file_api.stat_file("graphs", graph)
    payload = file_api.read_json("graphs", graph)
    return len(payload["nodes"]), len(payload["connections"]), info["size"], info["modified"]


def rebuild_graph_manager_panel():
    names = [entry["name"] for entry in file_api.list_files("graphs")
             if not entry["is_dir"] and entry["name"].endswith(".ffg")]
    organized_graphs, unorganized_graphs = organizer.group_items("graph", {name: name for name in names})

    if dpg.does_item_exist('graph_manager_content'):
        dpg.delete_item('graph_manager_content')

    with dpg.child_window(tag='graph_manager_content', parent='graph_manager_panel',
                          border=False, horizontal_scrollbar=True):
        for category, graphs in organized_graphs.items():
            with dpg.collapsing_header(label=category):
                for graph in graphs:
                    dpg.add_button(label=graph[:-4], callback=open_graph_popup,
                                   user_data=graph, width=-1, height=28)
        if organized_graphs and unorganized_graphs:
            dpg.add_spacer(height=4)
        for graph in unorganized_graphs:
            dpg.add_button(label=graph[:-4], callback=open_graph_popup,
                           user_data=graph, width=-1, height=28)

    bind_library_theme('graph_manager_content')
