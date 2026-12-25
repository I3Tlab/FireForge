import dearpygui.dearpygui as dpg

from gui.filesystem.save import on_save, on_save_as
from gui.filesystem.load import on_open
from gui.engine.neditor.node import delete_selected_nodes, delete_selected_links, copy_selected_nodes, paste_cache


def save_cb(sender, app_data):
    if (
        app_data == dpg.mvKey_S
        and dpg.is_key_down(dpg.mvKey_LControl)
        and not dpg.is_key_down(dpg.mvKey_LShift)
    ):
        on_save()
    
def saveas_cb(sender, app_data):
    if app_data == dpg.mvKey_S and dpg.is_key_down(dpg.mvKey_LControl) and dpg.is_key_down(dpg.mvKey_LShift):
        on_save_as()
    
def open_cb(sender, app_data):
    if app_data == dpg.mvKey_O and dpg.is_key_down(dpg.mvKey_LControl):
        on_open()
        
def paste_cb(sender, app_data):
    if app_data == dpg.mvKey_V and dpg.is_key_down(dpg.mvKey_LControl):
        paste_cache()

def copy_cb(sender, app_data):
    if app_data == dpg.mvKey_C and dpg.is_key_down(dpg.mvKey_LControl):
        copy_selected_nodes()

def delete_selected_nodes_cb(sender, app_data):
    if app_data != dpg.mvKey_Delete:
        return
    focused = dpg.get_focused_item()
    if (
        focused
        and dpg.does_item_exist(focused)
        and dpg.get_item_type(focused).startswith('mvAppItemType::mvInput')
    ):
        return
    delete_selected_nodes()
    delete_selected_links()
        
def focus_terminal_input_cb(sender, app_data):
    if dpg.is_key_down(dpg.mvKey_Tab):
        dpg.focus_item('console_command')


def init_handlers():
    dpg.add_key_press_handler(key=dpg.mvKey_O, callback=open_cb)
    dpg.add_key_press_handler(key=dpg.mvKey_S, callback=save_cb)
    dpg.add_key_press_handler(key=dpg.mvKey_S, callback=saveas_cb)
    dpg.add_key_press_handler(key=dpg.mvKey_V, callback=paste_cb)
    dpg.add_key_press_handler(key=dpg.mvKey_C, callback=copy_cb)
    dpg.add_key_press_handler(key=dpg.mvKey_Delete, callback=delete_selected_nodes_cb)
    dpg.add_key_press_handler(key=dpg.mvKey_Tab, callback=focus_terminal_input_cb)
