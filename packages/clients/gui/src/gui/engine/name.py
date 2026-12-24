import dearpygui.dearpygui as dpg

from fireforge.api.client import project as project_api

from gui.engine.console.console import log
from gui.engine.rebuild import rebuild_ui
from gui.api.window import FireForgeWindow
from gui.engine.neditor.render import refresh_node_pos, refresh_node_params

PROJECT_NAME_WINDOW = 'project_name_window'
PROJECT_NAME_INPUT = 'project_name_input_field'
PROJECT_NAME_DIALOG = FireForgeWindow(PROJECT_NAME_WINDOW, height=100, width=300, center=True)


def on_close(*args):
    PROJECT_NAME_DIALOG.close()


def project_name_cb(sender, app_data, user_data):
    name = dpg.get_value(PROJECT_NAME_INPUT).strip()
    if not name:
        return

    PROJECT_NAME_DIALOG.close()

    if callable(user_data):
        user_data(name)


def project_name(callback, title, label, default_value, prompt='Enter Project Name'):
    with PROJECT_NAME_DIALOG.open(label=title, modal=True, on_close=on_close):
        dpg.add_text(prompt)
        dpg.add_input_text(hint=prompt, tag=PROJECT_NAME_INPUT, default_value=default_value, on_enter=True, callback=project_name_cb, user_data=callback)
        dpg.focus_item(PROJECT_NAME_INPUT)
        dpg.add_button(label=label, callback=project_name_cb, user_data=callback)


def set_project_name(name):
    refresh_node_pos()
    refresh_node_params()
    project_api.configure(name=name)
    log(f"Project named to: {name}", "OK")
    
    rebuild_ui(flush=False)


def on_name():
    project_name(
        callback=set_project_name,
        title='Name Project',
        label='Enter',
        default_value=project_api.info()["name"] or ''
    )
