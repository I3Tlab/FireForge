import dearpygui.dearpygui as dpg

from fireforge.api.client import diagnostics

from gui.engine.console.console import list_console_output
from gui.api.window import FireForgeWindow

from gui.utils import add_line_numbers

LOGVIEWER_WINDOW = FireForgeWindow('logviewer_window', height=600, width=800, center=True)


def rebuild_logviewer():
    LOGVIEWER_WINDOW.close()

    open_logviewer()

LOG_OPTIONS = [
    "Server Output",
    "Client Output",
    "Console Output",
    "Graph Compilation Log",
    "Subgraph Compilation Log",
    "Validation Log",
]

def get_log_contents(log_name):
    if log_name == "Server Output":
        return add_line_numbers(diagnostics.read_log("server"))
    if log_name == "Client Output":
        return add_line_numbers(diagnostics.read_log("client"))
    if log_name == "Console Output":
        return add_line_numbers(list_console_output())

    log_paths = {
        "Graph Compilation Log": "compilation",
        "Subgraph Compilation Log": "subgraph-compilation",
        "Validation Log": "validation",
    }
    return add_line_numbers(diagnostics.read_log(log_paths[log_name]))


def on_log_selected(_sender, log_name):
    dpg.set_value('selected_logviewer_content', get_log_contents(log_name))
    dpg.set_y_scroll('selected_logviewer', dpg.get_y_scroll_max('selected_logviewer'))
    dpg.set_x_scroll('selected_logviewer', dpg.get_x_scroll_max('selected_logviewer'))


def build_log_selector():
    dpg.add_combo(LOG_OPTIONS, default_value=LOG_OPTIONS[0], callback=on_log_selected, width=-1)

    with dpg.child_window(tag='selected_logviewer', horizontal_scrollbar=True) as log_view:
        dpg.add_text(get_log_contents(LOG_OPTIONS[0]), tag='selected_logviewer_content')
        
        dpg.set_y_scroll('selected_logviewer', dpg.get_y_scroll_max('selected_logviewer'))
        dpg.set_x_scroll('selected_logviewer', dpg.get_x_scroll_max('selected_logviewer'))

    with dpg.theme() as log_theme:
        with dpg.theme_component(dpg.mvAll):
            dpg.add_theme_color(dpg.mvThemeCol_ChildBg, (27, 27, 27, 255), category=dpg.mvThemeCat_Core)

    dpg.bind_item_theme(log_view, log_theme)


def open_logviewer():
    with LOGVIEWER_WINDOW.open(label="LogViewer"):
        dpg.add_text("LogViewer")
        build_log_selector()
