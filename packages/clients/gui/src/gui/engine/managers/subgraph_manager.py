import time

import dearpygui.dearpygui as dpg

from fireforge.api.client import graph as graph_api


from fireforge.api.client import file as file_api
from gui.filesystem import organizer
from gui.api.window import FireForgeWindow
from gui.ui.theme import bind_library_theme
from gui.engine.console.console import log

SUBGRAPH_SUMMARY_WINDOW = FireForgeWindow('subgraph_summary_window', height=220, width=300, center=True)
RENAME_SUBGRAPH_FILE_WINDOW = FireForgeWindow('rename_subgraphfile', height=100, width=300, center=True)
DELETE_SUBGRAPH_FILE_WINDOW = FireForgeWindow('delete_subgraphfile', height=100, width=200, center=True)


def on_close(*args):
    SUBGRAPH_SUMMARY_WINDOW.close()
    RENAME_SUBGRAPH_FILE_WINDOW.close()
    DELETE_SUBGRAPH_FILE_WINDOW.close()


def on_rename_subgraphfile(s, a, u):
    old = u
    new = dpg.get_value('new_subgraphname')

    if new.endswith('.ffsg'):
        log("'.ffsg' extension detected, removing.", "WARN")
        new = new[:-5]

    file_api.rename_file("subgraphs", old + ".ffsg", new + ".ffsg")
    organizer.rename_item("subgraph", old + ".ffsg", new + ".ffsg")
    rebuild_subgraph_manager_panel()
    on_close()
    log(f"Renamed '{old}' to '{new}'", "OK")


def on_delete_subgraphfile(s, a, u):
    sgname = u

    file_api.delete_file("subgraphs", sgname + ".ffsg")
    organizer.remove_item("subgraph", sgname + ".ffsg")
    rebuild_subgraph_manager_panel()
    on_close()
    log(f"Deleted '{sgname}'", "OK")


def open_rename_subgraphfile_popup(s, a, u):
    sgname = u

    if graph_api.read()["name"] == sgname and graph_api.read()["is_subgraph"]:
        log(f"'{sgname}' is currently in use. Please unload it to edit / delete.", "ERR")
        return

    with RENAME_SUBGRAPH_FILE_WINDOW.open(label='Rename Subgraph File', modal=True, on_close=on_close, no_resize=True):
        dpg.add_text("Hint: Don't end name with '.ffsg'", color=(200, 200, 200))
        with dpg.group(horizontal=True):
            dpg.add_input_text(tag='new_subgraphname', default_value=sgname, hint='Enter New Filename', on_enter=True, callback=on_rename_subgraphfile, user_data=sgname)
            dpg.add_button(label='Enter', callback=on_rename_subgraphfile, user_data=sgname)

        dpg.focus_item('new_subgraphname')


def open_delete_subgraphfile_popup(s, a, u):
    sgname = u

    if graph_api.read()["name"] == sgname and graph_api.read()["is_subgraph"]:
        log(f"'{sgname}' is currently in use. Please unload it to edit / delete.", "ERR")
        return

    with DELETE_SUBGRAPH_FILE_WINDOW.open(label='Delete Subgraph File', modal=True, on_close=on_close, no_resize=True):
        with dpg.group():
            dpg.add_text("WARNING: CAN NOT BE UNDONE", color=(255, 165, 0))
            dpg.add_button(label='Delete', callback=on_delete_subgraphfile, user_data=sgname, width=-1)


def on_load_subgraph_file(s, a, u):
    from gui.filesystem.load import open_project

    open_project(u, on_close=on_close, root="subgraphs")


def open_subgraph_popup(s, a, u):
    subgraph = u
    subgraph_name = u[:-5] if u.endswith('.ffsg') else u

    n_nodes, n_connections, size, mtime = extract_subgraph_info(subgraph)

    mtime_str = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(mtime)) if mtime else 'N/A'
    size_k = f"{size/1024:.1f}KB"

    with SUBGRAPH_SUMMARY_WINDOW.open(label=f'{subgraph}', on_close=on_close, no_resize=True):
        dpg.add_text(subgraph_name)
        dpg.add_separator()

        dpg.add_text(f"Nodes: {n_nodes}")
        dpg.add_text(f"Connections: {n_connections}")
        dpg.add_separator()
        dpg.add_text(f"Size: {size_k}")
        dpg.add_text(f"Last Modified: {mtime_str}")
        dpg.add_separator()
        dpg.add_spacer()

        with dpg.group(horizontal=True):
            dpg.add_button(label='Load', width=75, callback=on_load_subgraph_file, user_data=subgraph)
            dpg.add_button(label='Rename', width=75, callback=open_rename_subgraphfile_popup, user_data=subgraph_name)
            dpg.add_button(label='Delete', width=-1, callback=open_delete_subgraphfile_popup, user_data=subgraph_name)


def extract_subgraph_info(subgraph):
    info = file_api.stat_file("subgraphs", subgraph)
    payload = file_api.read_json("subgraphs", subgraph)
    return len(payload["nodes"]), len(payload["connections"]), info["size"], info["modified"]


def rebuild_subgraph_manager_panel():
    names = [entry["name"] for entry in file_api.list_files("subgraphs")
             if not entry["is_dir"] and entry["name"].endswith(".ffsg")]
    organized_graphs, unorganized_graphs = organizer.group_items("subgraph", {name: name for name in names})

    if dpg.does_item_exist('subgraph_manager_content'):
        dpg.delete_item('subgraph_manager_content')

    with dpg.child_window(tag='subgraph_manager_content', parent='subgraph_manager_panel',
                          border=False, horizontal_scrollbar=True):
        for category, graphs in organized_graphs.items():
            with dpg.collapsing_header(label=category):
                for subgraph in graphs:
                    dpg.add_button(label=subgraph[:-5], callback=open_subgraph_popup,
                                   user_data=subgraph, width=-1, height=28)
        if organized_graphs and unorganized_graphs:
            dpg.add_spacer(height=4)
        for subgraph in unorganized_graphs:
            dpg.add_button(label=subgraph[:-5], callback=open_subgraph_popup,
                           user_data=subgraph, width=-1, height=28)

    bind_library_theme('subgraph_manager_content')
