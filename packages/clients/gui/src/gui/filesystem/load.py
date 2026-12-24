import dearpygui.dearpygui as dpg

from fireforge.api.client import project as project_api
from fireforge.api.client import file as file_api
from gui.api.window import FireForgeWindow
from gui.engine.console.console import log
from gui.engine.neditor.render import flush_internal_node_registry
from gui.engine.rebuild import rebuild_ui


LOAD_PROJECT_WINDOW = FireForgeWindow('load_project_window', height=300, width=400, center=True)

def get_graphs():
    return [entry["name"] for entry in file_api.list_files("graphs")
            if not entry["is_dir"] and entry["name"].endswith(".ffg")]

def get_subgraphs():
    return [entry["name"] for entry in file_api.list_files("subgraphs")
            if not entry["is_dir"] and entry["name"].endswith(".ffsg")]

def open_cb():
    selected = dpg.get_value('select_project')
    if not selected:
        return

    is_sg = selected.endswith('.ffsg')
    open_project(selected, on_close=LOAD_PROJECT_WINDOW.close, root="subgraphs" if is_sg else "graphs")


def open_project(path, on_close=None, root="graphs"):
    """Open a project and refresh the editor for every UI entry point."""
    if root not in ('graphs', 'subgraphs'):
        raise ValueError('Expected graphs or subgraphs.')
    graph = project_api.open(path=path, is_subgraph=root == "subgraphs")
    flush_internal_node_registry()
    if on_close is not None:
        on_close()
    rebuild_ui(flush=False)
    kind = "SubGraph" if graph["is_subgraph"] else "Graph"
    log(f"{kind} loaded from {path}.", "OK")


def load_select_project_combo(s, a, u):
    if dpg.does_item_exist('select_project_window'):
        dpg.delete_item('select_project_window')
    
    with dpg.group(tag='select_project_window', parent='load_project_window'):
        dpg.add_spacer()
        dpg.add_text(f'Select {a} File')
        dpg.add_separator()
        
        gtype = a
        
        g, sg = get_graphs(), get_subgraphs()
        
        files = g if gtype == 'Graph' else sg
        
        dpg.add_combo(
            tag='select_project',
            items=files,
            label='Choose File',
            default_value=files[0] if files else '',
            callback=None,
        )
        
        dpg.add_button(tag='load_project_btn', label='Load File', callback=open_cb, width=-1)

def on_open():
    g, sg = get_graphs(), get_subgraphs()
    
    with LOAD_PROJECT_WINDOW.open(label='Open Graph / SubGraph', modal=True, no_resize=True):
        
        dpg.add_text('Select Project Type')
        dpg.add_separator()
        
        dpg.add_combo(
            tag='select_project_type',
            items=['Graph', 'SubGraph'],
            callback=lambda s, a, u: load_select_project_combo(s, a, u),
            width=-1
        )

