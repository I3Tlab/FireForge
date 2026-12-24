import dearpygui.dearpygui as dpg

import fireforge.constants as constants

from fireforge.api.client import graph as graph_api
from fireforge.api.client import project as project_api
from fireforge.api.client.manifest import export_manifest



from gui.engine.rebuild import rebuild_ui
from gui.engine.server import on_server_close
from gui.engine.console.console import log
from gui.engine.neditor.render import refresh_node_params, refresh_node_pos, flush_internal_node_registry

from gui.engine.name import project_name
from gui.api.window import FireForgeWindow

SAVE_PROJECT_CONFIRMATION_WINDOW = FireForgeWindow('save_proj_confirmation_window', height=50, width=400, center=True)

def on_toggle_subgraph_mode():
    if graph_api.read()["name"]:
        log("Project already loaded, please create a new project before toggling SubGraph mode.", "ERR")
        
        return 
    
    refresh_node_pos()
    refresh_node_params()
    project_api.configure(is_subgraph=not graph_api.read()["is_subgraph"])
    rebuild_ui(flush=False)
    log(f"SubGraph mode turned {'ON' if graph_api.read()["is_subgraph"] else 'OFF'}.", "OK")

def on_save_as():
    if not graph_api.read()["is_subgraph"]:
        project_name(
            callback=save_as_cb,
            title='Save Graph',
            label='Save',
            default_value=graph_api.read()["name"] or ''
        )
        
    elif graph_api.read()["is_subgraph"]:
        project_name(
            callback=save_as_subgraph_cb,
            title='Save SubGraph',
            label='Save',
            default_value=graph_api.read()["name"] or ''
        )

def save_as_cb(name):
    proj_name = name.strip()
    if proj_name.endswith('.ffg'):
        log("'.ffg' extension detected, removing.", "WARN")
        proj_name = proj_name[:-4]
    elif proj_name.endswith('.ffsg'):
        log("'.ffsg' extension detected, removing.", "WARN")
        proj_name = proj_name[:-5]

    if not proj_name:
        return

    refresh_node_pos()
    refresh_node_params()
    project_api.configure(is_subgraph=False, name=proj_name)
    project_api.save()
    
    rebuild_ui(flush=False)
    log(f"Graph successfully saved as {proj_name}.ffg. SubGraph mode is OFF.", "OK")


def save_as_subgraph_cb(name):
    proj_name = name.strip()
    if proj_name.endswith('.ffsg'):
        log("'.ffsg' extension detected, removing.", "WARN")
        proj_name = proj_name[:-5]
    elif proj_name.endswith('.ffg'):
        log("'.ffg' extension detected, removing.", "WARN")
        proj_name = proj_name[:-4]

    if not proj_name:
        return

    refresh_node_pos()
    refresh_node_params()
    project_api.configure(is_subgraph=True, name=proj_name)
    project_api.save()
    
    rebuild_ui(flush=False)
    log(f"SubGraph successfully saved as {proj_name}.ffsg. SubGraph mode is ON.", "OK")


def new_cb():
    SAVE_PROJECT_CONFIRMATION_WINDOW.close()
    on_server_close()
        
    project_api.new()
    flush_internal_node_registry()

    log("New project opened.", "OK")
    rebuild_ui(flush=False)

def on_new():
    with SAVE_PROJECT_CONFIRMATION_WINDOW.open(label='Save Project Before Leaving?', modal=True, on_close=SAVE_PROJECT_CONFIRMATION_WINDOW.close, no_resize=True):
        with dpg.group(horizontal=True):
            dpg.add_button(label='Save', callback=lambda s, a, u: on_save(new=True), width=200)
            dpg.add_button(label="Don't Save", callback=new_cb, width=-1)
        
        dpg.add_text("Be sure to save your project (.ffg / .ffsg)", color=(100, 100, 100))
        dpg.add_text("(ctrl-s / ctrl-shift-s)", color=(100, 100, 100))

def on_save(new=False):
    project_name = graph_api.read()["name"]
    if not project_name:
        if new:
            SAVE_PROJECT_CONFIRMATION_WINDOW.close()
            log("Project must be saved first (ctrl-s / ctrl-shift-s)", "ERR")
            return
        
        on_save_as()
        
    else:
        refresh_node_pos()
        refresh_node_params()


        project_api.save()

        log(f"{'SubGraph' if graph_api.read()["is_subgraph"] else 'Graph'} successfully saved.", "OK")
        rebuild_ui(flush=False)
        
        if new:
            new_cb()

def save_manifest_cb(s, a, u):
    path = a['current_path']

    def save_named_manifest(name):
        try:
            saved_path = export_manifest(path, name)["path"]
        except (OSError, ValueError, RuntimeError) as error:
            log(f"Could not save manifest: {error}", "ERR")
            return
        log(f"Manifest successfully saved at {saved_path}", "OK")

    project_name(
        callback=save_named_manifest,
        title='Save Manifest',
        label='Save',
        default_value=constants.DEF_MNAME,
        prompt='Enter Manifest Name',
    )

def on_save_manifest():
    if dpg.does_item_exist('manifest_location_selector'):
        dpg.delete_item('manifest_location_selector')
    with dpg.file_dialog(
        label='Select Manifest Location',
        directory_selector=True,
        show=False,
        callback=save_manifest_cb,
        tag="manifest_location_selector",
        modal=True,
        width=600,
        height=400,
    ):
        pass

    dpg.show_item('manifest_location_selector')
