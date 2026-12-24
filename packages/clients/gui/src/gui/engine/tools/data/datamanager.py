import time

import dearpygui.dearpygui as dpg

from fireforge.api.client import data
from gui.api.window import FireForgeWindow
from gui.engine.console.console import log

DATAMANAGER_WINDOW = FireForgeWindow('datamanager_window', height=500, width=500, center=True)
FILE_SUMMARY_WINDOW = FireForgeWindow('file_summary_window', height=150, width=300, center=True)
RENAME_DATAFILE_WINDOW = FireForgeWindow('rename_datafile', height=100, width=300, center=True)
DELETE_DATAFILE_WINDOW = FireForgeWindow('delete_datafile', height=100, width=200, center=True)


def close_datamanager(*args):
    DATAMANAGER_WINDOW.close()
    close_datafile_summary()
    close_rename_datafile()
    close_delete_datafile()

def close_datafile_summary(*args):
    FILE_SUMMARY_WINDOW.close()

def close_rename_datafile(*args):
    RENAME_DATAFILE_WINDOW.close()


def close_delete_datafile(*args):
    DELETE_DATAFILE_WINDOW.close()


def rebuild_datamanager():
    if not DATAMANAGER_WINDOW.exists():
        return 
    
    datafiles = [entry["name"] for entry in data.list_data("input") if entry["name"].endswith(".h5")]

    if dpg.does_item_exist('datamanager_content'):
        dpg.delete_item('datamanager_content')

    with dpg.group(tag='datamanager_content', parent='datamanager_window'):
        dpg.add_text("DataManager")
        dpg.add_text("View all .h5 files", color=(100, 100, 100))
        dpg.add_separator()

        if not datafiles:
            dpg.add_text("No Data Files Detected ...", color=(200, 200, 200))
            return

        for file in datafiles:
            dpg.add_button(label=file, height=25, width=-1, user_data=file, callback=open_file_popup)
            dpg.add_spacer()

def extract_file_info(file):
    info = data.info(file, "input")
    return info["size"], info["modified"]
    
def open_datamanager():
    with DATAMANAGER_WINDOW.open(label='datamanager', modal=False, on_close=close_datamanager, no_resize=True):
        rebuild_datamanager()

def open_file_popup(s, a, u):
    file = u

    size, mtime = extract_file_info(file)

    mtime_str = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(mtime)) if mtime else 'N/A'
    size_k = f"{size/1024:.1f}KB"

    with FILE_SUMMARY_WINDOW.open(label=f'{file}', on_close=close_datafile_summary, no_resize=True):
        dpg.add_text(file)
        dpg.add_separator()

        dpg.add_text(f"Size: {size_k}")
        dpg.add_text(f"Last Modified: {mtime_str}")
        dpg.add_separator()
        dpg.add_spacer()

        with dpg.group(horizontal=True):
            dpg.add_button(label='Rename', width=75, callback=open_rename_datafile_popup, user_data=file)
            dpg.add_button(label='Delete', width=-1, callback=open_delete_datafile_popup, user_data=file)


def on_rename_datafile(s, a, u):
    file = u
    new_name = dpg.get_value('new_data_filename')

    if not new_name:
        return
    if not new_name.endswith('.h5'):
        log(f"'{new_name}' does not end with '.h5', adding extension.", "WARN")
        new_name += '.h5'
        
    data.rename(file, new_name, "input")
    rebuild_datamanager()
    close_datafile_summary()
    close_rename_datafile()
    log(f"Renamed '{file}' to '{new_name}'", "OK")
    


def on_delete_datafile(s, a, u):
    file = u

    data.delete(file, "input")
    rebuild_datamanager()
    close_datafile_summary()
    close_delete_datafile()
    log(f"Deleted '{file}'", "OK")


def open_rename_datafile_popup(s, a, u):
    file = u

    with RENAME_DATAFILE_WINDOW.open(label='Rename data File', modal=True, on_close=close_rename_datafile, no_resize=True):
        dpg.add_text("Hint: End filename with '.h5'", color=(200, 200, 200))
        with dpg.group(horizontal=True):
            dpg.add_input_text(tag='new_data_filename', default_value=file, hint='Enter New Filename', on_enter=True, callback=on_rename_datafile, user_data=file)
            dpg.add_button(label='Enter', callback=on_rename_datafile, user_data=file)

        dpg.focus_item('new_data_filename')

def open_delete_datafile_popup(s, a, u):
    file = u

    with DELETE_DATAFILE_WINDOW.open(label='Delete data File', modal=True, on_close=close_delete_datafile, no_resize=True):
        with dpg.group():
            dpg.add_text("WARNING: CAN NOT BE UNDONE", color=(255, 165, 0))
            dpg.add_button(label='Delete', callback=on_delete_datafile, user_data=file, width=-1)

