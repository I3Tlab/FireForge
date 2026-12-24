import dearpygui.dearpygui as dpg

from gui.engine.rebuild import rebuild_ui
from gui.engine.console.console import send_console_message, log, clear_console

def reset_layout():
    from gui.ui import resize
    resize.reset_layout()


COMMAND_REGISTRY = {
    "clear": clear_console,
    "rl": reset_layout,
    "rebuild": rebuild_ui,
    "leave": dpg.stop_dearpygui
}

def run_command(msg):
    COMMAND_REGISTRY[msg]()

def process_command():
    msg = dpg.get_value('console_command').strip()
    
    if not msg:
        return
    
    if msg not in COMMAND_REGISTRY:
        log(f"'{msg}' is not a valid command.", "ERR")
        dpg.focus_item('console_command')
        dpg.set_value('console_command', "")
    
        return
    
    send_console_message()
    run_command(msg)

    dpg.focus_item('console_command')
    dpg.set_value('console_command', "")
