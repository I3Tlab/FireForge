import dearpygui.dearpygui as dpg

from gui.engine.rebuild import rebuild_ui
from gui.engine.neditor.pallete import rebuild_pallete

from gui.engine.name import on_name
from gui.engine.neditor.node import on_delink, on_link, clear_graph, delete_selected_nodes, delete_selected_links,  copy_selected_nodes, paste_cache

from gui.engine.graph.validate import on_validate
from gui.engine.graph.compile import on_compile

from gui.engine.console.console import clear_console
from gui.engine.console.console_engine import process_command

from gui.engine.tools.moduletools.moduleviewer import open_moduleviewer
from gui.engine.tools.moduletools.modulesimu import open_modulesimu
from gui.engine.tools.stateviewer import open_stateviewer
from gui.engine.tools.organizer import open_organizer
from gui.engine.tools.debug.logviewer import open_logviewer
from gui.engine.tools.data.simuviewer import open_simuviewer
from gui.engine.tools.data.datamanager import open_datamanager
from gui.engine.tools.data.metric import open_metric
from gui.engine.tools.debug.debugtool import open_debugtool
from gui.engine.tools.debug.debugviewer import open_debugviewer


from gui.engine.data.phantom import open_generate_phantom

from gui.engine.server import server_creation_prompt
from gui.filesystem.save import on_save, on_save_as, on_new, on_toggle_subgraph_mode, on_save_manifest
from gui.filesystem.load import on_open

from gui.api.window import FireForgeWindow
from gui.api.panel import FireForgePanel

MAIN_WINDOW = FireForgeWindow('main_window', height=0, width=0, center=False)
HELP_WINDOW = FireForgeWindow('help_window', height=200, width=500, center=True)

PALLETE_PANEL = FireForgePanel('pallete_panel', height=600, width=200)
NODE_EDITOR_PANEL = FireForgePanel('node_editor', height=600, width=800)
GRAPH_MANAGER_PANEL = FireForgePanel('graph_manager_panel', height=350, width=200)
SUBGRAPH_MANAGER_PANEL = FireForgePanel('subgraph_manager_panel', height=-1, width=200)
CONSOLE_PANEL = FireForgePanel('console_window', height=35, width=-1)
CONSOLE_CONTENT_PANEL = FireForgePanel('console_content_window', height=140, width=-1)

SPLITTER_SIZE = 4
LAYOUT_GAP = 4

def build_main_window():
    with MAIN_WINDOW.open():
        build_menubar()
        dpg.add_separator()
        with dpg.group(horizontal=True, horizontal_spacing=LAYOUT_GAP):
            build_pallete()
            add_splitter('palette_splitter', vertical=True)
            build_node_editor()
            add_splitter('manager_splitter', vertical=True)
            with dpg.group(horizontal=False):
                build_graph_manager_panel()
                add_splitter('graph_splitter')
                build_subgraph_manager_panel()
        add_splitter('console_splitter')
        build_console()
        build_console_prompt()
    rebuild_ui()
    
    dpg.set_primary_window(MAIN_WINDOW.tag, True)

def add_splitter(tag, vertical=False):
    dpg.add_button(tag=tag, label='', width=SPLITTER_SIZE if vertical else -1,
                   height=600 if vertical else SPLITTER_SIZE)
    if not dpg.does_item_exist('panel_splitter_theme'):
        with dpg.theme(tag='panel_splitter_theme'):
            with dpg.theme_component(dpg.mvButton):
                dpg.add_theme_color(dpg.mvThemeCol_Button, (54, 59, 66, 255))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, (235, 112, 45, 255))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, (247, 132, 62, 255))
                dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, 0)
    dpg.bind_item_theme(tag, 'panel_splitter_theme')


def build_menubar():
    with dpg.viewport_menu_bar():
        with dpg.menu(label='File'):
            dpg.add_menu_item(label="New", callback=on_new)
            dpg.add_menu_item(label="Save", callback=lambda s, a, u: on_save(new=False))
            dpg.add_menu_item(label='Save As', callback=on_save_as)
            dpg.add_menu_item(label='Open', callback=on_open)
            dpg.add_separator()
            dpg.add_menu_item(label='Save Manifest', callback=on_save_manifest)
        
        with dpg.menu(label='Mode'):
            dpg.add_menu_item(label='Toggle SubGraph Mode', callback=on_toggle_subgraph_mode)

        with dpg.menu(label='Run'):
            dpg.add_menu_item(label='Validate', callback=on_validate)
            dpg.add_menu_item(label='Compile', callback=on_compile)
            dpg.add_menu_item(label='Run ISMRMRD Server', callback=server_creation_prompt)
        
        with dpg.menu(label='Edit'):
            dpg.add_menu_item(label='Clear Graph', callback=clear_graph)
            dpg.add_menu_item(label='Rename Graph', callback=on_name)
            dpg.add_menu_item(label='Delete Selected Nodes', callback=delete_selected_nodes)
            dpg.add_menu_item(label='Delete Selected Links', callback=delete_selected_links)
            dpg.add_menu_item(label='Copy Selected Nodes', callback=copy_selected_nodes)
            dpg.add_menu_item(label='Paste', callback=paste_cache)
        
        with dpg.menu(label='Tools'):
            with dpg.menu(label='Usage'):
                dpg.add_menu_item(label='Organizer', callback=open_organizer)

            with dpg.menu(label='Compilation'):
                dpg.add_menu_item(label='ModuleViewer', callback=open_moduleviewer)
                dpg.add_menu_item(label='ModuleSimu', callback=open_modulesimu)
            
            with dpg.menu(label='Data & Results'):
                dpg.add_menu_item(label='DataManager', callback=open_datamanager)
                dpg.add_menu_item(label='SimuViewer', callback=open_simuviewer)
                dpg.add_menu_item(label='RunMetric', callback=open_metric)
            
            with dpg.menu(label='Debugging'):
                dpg.add_menu_item(label='DebugTool', callback=open_debugtool)
                dpg.add_menu_item(label='DebugViewer', callback=open_debugviewer)
                dpg.add_menu_item(label='LogViewer', callback=open_logviewer)
                dpg.add_menu_item(label='StateViewer', callback=open_stateviewer)


        with dpg.menu(label='Data'):
            dpg.add_menu_item(label='Generate Shepp-Logan Phantom', callback=open_generate_phantom)
        

    dpg.add_separator()

def build_pallete():
    with PALLETE_PANEL.open(border=True,):
        dpg.add_text("NODES", color=(200, 200, 200))
        dpg.add_separator()
        
        ps = dpg.add_input_text(tag='pallete_search', hint='Search Nodes . . .', width=-1, callback=rebuild_pallete)

        with dpg.theme() as ps_theme:
            with dpg.theme_component(dpg.mvInputText):
                dpg.add_theme_color(
                    dpg.mvThemeCol_FrameBg, 
                    (17, 19, 22, 255), 
                    category=dpg.mvThemeCat_Core
                )
        
        dpg.bind_item_theme(ps, ps_theme)
        
def build_node_editor():
    with NODE_EDITOR_PANEL.open(border=True):
        dpg.add_text("NODE EDITOR", color=(200, 200, 200))
        dpg.add_separator()
        with dpg.node_editor(tag='node_editor_interface', callback=on_link, delink_callback=on_delink, minimap=True, minimap_location=dpg.mvNodeMiniMap_Location_BottomRight):
            pass
        
def build_graph_manager_panel():
    with GRAPH_MANAGER_PANEL.open(border=True, horizontal_scrollbar=True, no_scrollbar=True, ):
        dpg.add_text("GRAPH MANAGER", color=(200, 200, 200))
        dpg.add_separator()

def build_subgraph_manager_panel():
    with SUBGRAPH_MANAGER_PANEL.open(border=True, horizontal_scrollbar=True, no_scrollbar=True):
        dpg.add_text("SUBGRAPH MANAGER", color=(200, 200, 200))
        dpg.add_separator()
    

def build_help_window():
    with HELP_WINDOW.open(label='Help', no_resize=True):
        pass
    

def build_console():
    with CONSOLE_PANEL.open(border=True, no_scrollbar=True):
        with dpg.group(horizontal=True):
            dpg.add_text("CONSOLE", color=(200, 200, 200))

            dpg.add_button(label="CLEAR", callback=clear_console)

    with CONSOLE_CONTENT_PANEL.open(border=True, horizontal_scrollbar=False):
        with dpg.group(tag='console_content'):
            pass

    with dpg.theme() as ccw_theme:
        with dpg.theme_component(dpg.mvAll):
            dpg.add_theme_color(
                dpg.mvThemeCol_ChildBg, 
                (27, 27, 27, 255), 
                category=dpg.mvThemeCat_Core
            )
            
    dpg.bind_item_theme(CONSOLE_CONTENT_PANEL.tag, ccw_theme)



def build_console_prompt():
    with dpg.group(horizontal=True, tag='console_prompt'):
        dpg.add_input_text(tag='console_command', hint='Terminal >' , width=-1, on_enter=True, callback=process_command)
