import time
import dearpygui.dearpygui as dpg

from fireforge import constants
from fireforge.api.client import project as project_api
from fireforge.api.client import registry as registry_api
from fireforge.api.client import compilation

from fireforge.subgraph.colors import SUBGRAPH_COLORS

from gui.engine.console.console import log
from gui.engine.neditor.render import refresh_node_params
from gui.engine.rebuild import rebuild_ui
from gui.api.window import FireForgeWindow

COMPILATION_WINDOW = FireForgeWindow('compilation_window', height=230, width=500, center=True)
SUBGRAPH_COMPILATION_WINDOW = FireForgeWindow('subgraph_compilation_window', height=190, width=500, center=True)


def on_close(*args):
    COMPILATION_WINDOW.close()
    SUBGRAPH_COMPILATION_WINDOW.close()

def on_compile():
    if not project_api.info()["name"]:
        log("No project loaded. Please load / save your project before compiling.", "ERR")
        return
    
    if not project_api.info()["is_subgraph"]:
        on_compile_graph()
    else:
        on_compile_subgraph()

def compile_graph_cb():
    template = dpg.get_value('select_template').strip()
    output_file = dpg.get_value('output_filename').strip()
    debug = dpg.get_value('select_debug_mode')
    
    if debug:
        debug = dpg.get_value('enter_debug_name').strip()

    on_close()
    refresh_node_params()

    start = time.time()
    
    project_api.compile_project(output=output_file, template=template, debug=debug, verbose=True)
    
    end = time.time()
    ttime = end - start

    log(f"Graph '{project_api.info()["name"]}' successfully compiled. View compilation / validation logs in logviewer", "OK")
    log(f"Compilation Time: {ttime:.4f}s")

def toggle_debug_folder_input(sender, app_data, user_data):
    if app_data:
        dpg.configure_item('enter_debug_name', enabled=True)
    else:
        dpg.configure_item('enter_debug_name', enabled=False)

def on_compile_graph():
    on_close()
    project_name = project_api.info()["name"]

    with COMPILATION_WINDOW.open(label='Configure Compilation', modal=True, on_close=on_close, no_resize=True):
        dpg.add_text(f'Compile Graph: {project_name}')
        dpg.add_separator()
        
        templates = compilation.list_templates()

        
        dpg.add_combo(
            tag='select_template',
            items=templates,
            label='Choose Template',
            default_value=(constants.DEFAULT_TEMPLATE if constants.DEFAULT_TEMPLATE in templates
                           else templates[0] if templates else ''),
            callback=None
        )

        dpg.add_input_text(
            tag='output_filename',
            label='Enter Output Filename',
            default_value=f'{project_name}.py',
        )

        dpg.add_spacer()
        dpg.add_separator()
        dpg.add_spacer()
        
        with dpg.group(horizontal=True):
            dpg.add_checkbox(
                label="Enable Debug Mode", 
                default_value=False,
                callback=toggle_debug_folder_input,
                tag="select_debug_mode"
            )
            
            dpg.add_input_text(tag='enter_debug_name', hint="Enter Debug Folder Name", enabled=False, default_value=project_name, width=-1)

        dpg.add_spacer()
        
        dpg.add_button(label='Compile', callback=compile_graph_cb)


def compile_subgraph_cb():
    class_name = dpg.get_value('subgraph_class_name').strip()
    output_filename = dpg.get_value('output_filename').strip()
    color = SUBGRAPH_COLORS[dpg.get_value('subgraph_color')]
    
    if not class_name:
        log("Class name cannot be empty.", "ERR")
        return

    on_close()
    refresh_node_params()

    start = time.time()
    
    project_api.compile_project(output=output_filename, class_name=class_name, color=color, verbose=True)

    end = time.time()
    ttime = end - start
    
    rebuild_ui()

    log(f"SubGraph '{project_api.info()["name"]}' successfully compiled as node class '{class_name}'. View compilation / validation logs in logviewer", "OK")
    log(f"Compilation Time: {ttime:.4f}s")
    
def on_compile_subgraph():
    project_name = project_api.info()["name"]
    if not project_name:
        log("No project loaded. Please load / save your project before compiling as a subgraph.", "ERR")
        return

    if not project_api.info()["is_subgraph"]:
        log("SubGraph mode is not set to true", "ERR")
        return

    on_close()
    parts = project_name.replace('-', '_').split('_')
    default_class_name = "".join(word.capitalize() for word in parts if word)
    if not default_class_name:
        default_class_name = "MySubGraph"

    with SUBGRAPH_COMPILATION_WINDOW.open(label='Compile as SubGraph', modal=True, on_close=on_close, no_resize=True):
        dpg.add_text(f'Compile SubGraph: {project_name}')
        dpg.add_separator()

        dpg.add_input_text(
            tag='subgraph_class_name',
            label='Node Class Name',
            default_value=default_class_name,
        )

        dpg.add_input_text(
            tag='output_filename',
            label='Enter Output Filename',
            default_value=f'{project_name}.py',
        )
        existing_color = registry_api.read().get(project_name, {}).get("color")
        default_color = next((name for name, color in SUBGRAPH_COLORS.items() if list(color) == existing_color), 'Green')
        dpg.add_combo(
            tag='subgraph_color',
            label='Node Color',
            items=list(SUBGRAPH_COLORS),
            default_value=default_color,
        )
        
        dpg.add_spacer(height=5)
        dpg.add_button(label='Compile SubGraph', callback=compile_subgraph_cb, width=-1)

