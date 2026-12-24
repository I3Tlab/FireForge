import dearpygui.dearpygui as dpg

from fireforge.api.client import graph as graph_api
from fireforge.api.client import registry as registry_api

from gui.engine.neditor.pallete import rebuild_pallete
from gui.engine.neditor.render import rebuild_node_editor
from gui.engine.console.console import rebuild_console
from gui.engine.server import update_server_output
from gui.engine.managers.graph_manager import rebuild_graph_manager_panel
from gui.engine.managers.subgraph_manager import rebuild_subgraph_manager_panel
from gui.engine.tools.moduletools.moduleviewer import rebuild_moduleviewer
from gui.engine.tools.stateviewer import rebuild_state_viewer


def rebuild_ui(flush=True):
    graph = graph_api.read()
    project_name = graph["name"]
    title = 'Untitled' if project_name is None else project_name
    mode_str = "SubGraph Mode" if graph["is_subgraph"] else "Graph Mode"
    
    dpg.set_viewport_title(f'FireForge - {title} [{mode_str}]')
    registry_api.refresh()
    
    rebuild_pallete()
    rebuild_node_editor(flush=flush)
    rebuild_console()
    rebuild_graph_manager_panel()
    rebuild_subgraph_manager_panel()
    rebuild_state_viewer()
    rebuild_moduleviewer()
    
    update_server_output()

