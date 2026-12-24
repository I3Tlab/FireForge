import dearpygui.dearpygui as dpg

from fireforge.api.client import graph as graph_api
from fireforge.api.client import execution
from gui.engine.neditor import clipboard
from gui.engine.console import console
from gui.api.window import FireForgeWindow

STATE_VIEWER_WINDOW = FireForgeWindow('state_viewer_window', height=400, width=700, center=True)

def close_stateviewer(*args):
    STATE_VIEWER_WINDOW.close()


def add_state_entry(name, value):
        if isinstance(value, dict):
            dpg.add_text(f"{name}:")
            if not value.items():
                dpg.add_text("N/A", parent="state_viewer_content")
            for key, item in value.items():
                dpg.add_text(f"  {key}: {item}", parent='state_viewer_content')
        else:
            dpg.add_text(f"{name}: {value}", parent='state_viewer_content')


def rebuild_state_viewer():
    
    if not dpg.does_item_exist('state_viewer_content_window'):
        return
    
    if dpg.does_item_exist('state_viewer_content'):
        dpg.delete_item('state_viewer_content')
        
    with dpg.group(tag='state_viewer_content', parent='state_viewer_content_window'):
        values = dict(graph_api.read(), server=execution.server_status(),
                      clipboard=clipboard.clipboard, console_messages=console.console_messages)
        for name, value in values.items():
            add_state_entry(name, value)


def open_stateviewer():
    with STATE_VIEWER_WINDOW.open(label='StateViewer', modal=False, on_close=close_stateviewer, no_resize=False):
        with dpg.group(horizontal=True):
            dpg.add_text("StateViewer")
            dpg.add_text("[Current GUI State]", color=(100, 100, 100))
            
            dpg.add_button(label="Reload", callback=rebuild_state_viewer, width=-1)

        dpg.add_separator()

        with dpg.child_window(tag='state_viewer_content_window', horizontal_scrollbar=True) as svcw:

            rebuild_state_viewer()

            max_scroll = dpg.get_y_scroll_max("state_viewer_content_window")
            dpg.set_y_scroll("state_viewer_content_window", max_scroll)

            max_x = dpg.get_x_scroll_max("state_viewer_content_window")
            dpg.set_x_scroll("state_viewer_content_window", max_x)

        with dpg.theme() as svcw_theme:
            with dpg.theme_component(dpg.mvAll):
                dpg.add_theme_color(
                    dpg.mvThemeCol_ChildBg,
                    (27, 27, 27, 255),
                    category=dpg.mvThemeCat_Core
                )

        dpg.bind_item_theme(svcw, svcw_theme)
