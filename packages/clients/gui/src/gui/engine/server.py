import dearpygui.dearpygui as dpg

from fireforge.api.client import execution, diagnostics
from fireforge.api.client import file as file_api


from gui.api.window import FireForgeWindow
from gui.engine.console.console import log

SERVER_CREATION_WINDOW = FireForgeWindow('server_creation_window', height=100, width=300, center=True)
SERVER_WINDOW = FireForgeWindow('server_window', height=400, width=600, center=True)

def parse_name(name):
    return f'fireforge.{name[:-3]}'

def on_prompt_close(*args):
    SERVER_CREATION_WINDOW.close()

def on_server_close(*args):
    execution.stop_server()
    SERVER_WINDOW.close()


def update_server_output():
    if dpg.does_item_exist('server_content_window') and execution.server_status()["running"]:
        if dpg.does_item_exist('server_content'):
            dpg.delete_item('server_content')

        output = diagnostics.read_log("server").splitlines()

        with dpg.group(parent='server_content_window', tag='server_content'):
            for line in output:
                dpg.add_text(line)
                
        dpg.set_y_scroll("server_content_window", dpg.get_y_scroll_max("server_content_window"))

def server_creation_prompt():
    with SERVER_CREATION_WINDOW.open(label='Create Server', modal=True, on_close=on_prompt_close, no_resize=True):
        dpg.add_input_int(label='Server Port', tag='server_port', default_value=9002)

        modules = [entry["name"] for entry in file_api.list_files("modules")
                   if entry.get("metadata", {}).get("fireforge")]

        with dpg.group():
            dpg.add_combo(
                tag='select_config_file',
                items=modules,
                default_value=modules[0] if modules else '',
                label='Config'
            )

            dpg.add_button(label='Launch Server', callback=create_server)

def create_server():
    selected_config = parse_name(dpg.get_value('select_config_file'))

    port = dpg.get_value('server_port')
    try:
        execution.start_server(port, config=selected_config)
    except (OSError, RuntimeError) as error:
        log(f"Could not launch server: {error}", "ERR")
        return

    SERVER_CREATION_WINDOW.close()

    with SERVER_WINDOW.open(label='ISMRMRD Server', modal=False, on_close=on_server_close, no_resize=False):
        with dpg.group(horizontal=True):
            dpg.add_text("PYTHON-ISMRMRD-SERVER")
            dpg.add_text(f"PORT: {port}", color=(200, 200, 200))
            dpg.add_button(label="STOP SERVER", callback=on_server_close, width=-1)
 
        with dpg.child_window(tag='server_content_window', horizontal_scrollbar=True) as scw:
            pass

            max_scroll = dpg.get_y_scroll_max("server_content_window")
            dpg.set_y_scroll("server_content_window", max_scroll)

            max_x = dpg.get_x_scroll_max("server_content_window")
            dpg.set_x_scroll("server_content_window", max_x)

        with dpg.theme() as scw_theme:
            with dpg.theme_component(dpg.mvAll):
                dpg.add_theme_color(
                    dpg.mvThemeCol_ChildBg, 
                    (27, 27, 27, 255), 
                    category=dpg.mvThemeCat_Core
                )

        dpg.bind_item_theme(scw, scw_theme)
