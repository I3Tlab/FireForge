import time

import dearpygui.dearpygui as dpg

from fireforge.api.client import compilation, file as file_api

from gui.api.window import FireForgeWindow


from gui.engine.console.console import log
from gui.engine.neditor.pallete import rebuild_pallete

from gui.utils import add_line_numbers


MODULE_TYPES = {
    "graph": ("Graph", "modules"),
    "subgraph": ("SubGraph", "subgraph_modules"),
}

MODULEVIEWER_WINDOW = FireForgeWindow("moduleviewer_window", height=500, width=500, center=True)
MODULE_FILE_SUMMARY_WINDOW = FireForgeWindow("module_file_summary", height=250, width=400, center=True)
RENAME_MODULE_WINDOW = FireForgeWindow("rename_module", height=100, width=300, center=True)
DELETE_MODULE_WINDOW = FireForgeWindow("delete_module", height=100, width=200, center=True)
VIEW_MODULE_WINDOW = FireForgeWindow("view_module", height=400, width=700, center=True)

MODULEVIEWER_WINDOWS = (
    MODULEVIEWER_WINDOW,
    MODULE_FILE_SUMMARY_WINDOW,
    RENAME_MODULE_WINDOW,
    DELETE_MODULE_WINDOW,
    VIEW_MODULE_WINDOW,
)


def close(tag):
    if dpg.does_item_exist(tag):
        dpg.delete_item(tag)


def close_moduleviewer(*args):
    for window in MODULEVIEWER_WINDOWS:
        window.close()


def refresh_subgraphs(gtype):
    if gtype == "subgraph":
        rebuild_pallete()


def rebuild_moduleviewer():
    if not MODULEVIEWER_WINDOW.exists():
        return
    close("moduleviewer_content")
    
    with dpg.group(tag="moduleviewer_content", parent="moduleviewer_window"):
        dpg.add_text("ModuleViewer")
        dpg.add_text("View Graph and SubGraph modules", color=(100, 100, 100))
        dpg.add_separator()
        with dpg.tab_bar():
            for gtype, config in MODULE_TYPES.items():
                label, root = config
                files = {entry["name"]: entry for entry in compilation.list_library(root)}
                with dpg.tab(label=label):
                    if not files:
                        dpg.add_text(f"No {label} modules detected.", color=(200, 200, 200))
                    for filename in files:
                        dpg.add_button(label=filename, height=25, width=-1, user_data=(files, gtype, filename), callback=open_file_popup)
                        dpg.add_spacer()


def open_moduleviewer():
    close_moduleviewer()

    with MODULEVIEWER_WINDOW.open(label="ModuleViewer", on_close=close_moduleviewer, no_resize=True):
        rebuild_moduleviewer()


def get_info(gtype, filename):
    info = file_api.stat_file(MODULE_TYPES[gtype][1], filename)
    return info["size"], info["modified"]


def open_file_popup(sender, app_data, user_data):
    files, gtype, filename = user_data

    
    size, mtime = get_info(gtype, filename)
    modified = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(mtime)) if mtime else "N/A"
    with MODULE_FILE_SUMMARY_WINDOW.open(label=filename, no_resize=True):
        dpg.add_text(f"{MODULE_TYPES[gtype][0]} module")
        dpg.add_text(filename)
            
        dpg.add_separator()
        
        if gtype == 'subgraph':
            class_name, internal_name = files[filename]["class_name"], files[filename]["internal_name"]
            
            dpg.add_text(f"Class Name: {class_name}")
            dpg.add_text(f"Internal Name: {internal_name}")
        
        dpg.add_text(f"Size: {size / 1024:.1f}KB")
        dpg.add_text(f"Last Modified: {modified}")
        dpg.add_separator()
        with dpg.group(horizontal=True):
            dpg.add_button(label="Rename", width=75, callback=open_rename_popup, user_data=user_data)
            dpg.add_button(label="View", width=75, callback=open_view_popup, user_data=user_data)
            dpg.add_button(label="Delete", width=-1, callback=open_delete_popup, user_data=user_data)


def open_rename_popup(sender, app_data, user_data):
    files, gtype, filename = user_data
    
    with RENAME_MODULE_WINDOW.open(label=f"Rename {MODULE_TYPES[gtype][0]} Module", modal=True, no_resize=True):
        dpg.add_text("Hint: End filename with '.py'", color=(200, 200, 200))
        with dpg.group(horizontal=True):
            dpg.add_input_text(tag="new_module_filename", default_value=filename, on_enter=True, callback=on_rename_file, user_data=user_data)
            dpg.add_button(label="Enter", callback=on_rename_file, user_data=user_data)
        dpg.focus_item("new_module_filename")


def on_rename_file(sender, app_data, user_data):
    files, gtype, filename = user_data
    
    new_name = dpg.get_value("new_module_filename").strip()
    if not new_name:
        return
    if not new_name.endswith(".py"):
        log(f"'{new_name}' does not end with '.py', adding extension.", "WARN")
        new_name += ".py"
        
    
    compilation.rename_module(filename, new_name, is_subgraph=gtype == "subgraph")
    refresh_subgraphs(gtype)
    
    rebuild_moduleviewer()
    MODULE_FILE_SUMMARY_WINDOW.close()
    RENAME_MODULE_WINDOW.close()
    
    log(f"Renamed '{filename}' to '{new_name}'", "OK")


def open_delete_popup(sender, app_data, user_data):
    _, gtype, _ = user_data
    
    with DELETE_MODULE_WINDOW.open(label=f"Delete {MODULE_TYPES[gtype][0]} Module", modal=True, no_resize=True):
        dpg.add_text("WARNING: CAN NOT BE UNDONE", color=(255, 165, 0))
        dpg.add_button(label="Delete", callback=on_delete_file, user_data=user_data, width=-1)


def on_delete_file(sender, app_data, user_data):
    files, gtype, filename = user_data
    compilation.delete_module(filename, is_subgraph=gtype == "subgraph")
    
    refresh_subgraphs(gtype)
    rebuild_moduleviewer()
    
    MODULE_FILE_SUMMARY_WINDOW.close()
    DELETE_MODULE_WINDOW.close()
    
    log(f"Deleted '{filename}'", "OK")


def open_view_popup(sender, app_data, user_data):
    files, gtype, filename = user_data
    size, mtime = get_info(gtype, filename)
    modified = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(mtime)) if mtime else "N/A"
    
    contents = compilation.read_module(filename, is_subgraph=gtype == "subgraph")
    
    with VIEW_MODULE_WINDOW.open(label=f"ModuleViewer - {filename}"):
        with dpg.group(horizontal=True):
            dpg.add_text(f"{MODULE_TYPES[gtype][0]} -")
            dpg.add_text(filename, color=(200, 200, 200))
            dpg.add_text(f"[Size: {size / 1024:.1f}KB]", color=(100, 100, 100))
            dpg.add_text(f"[Last Modified: {modified}]", color=(100, 100, 100))
        dpg.add_separator()
        
        with dpg.child_window(horizontal_scrollbar=True) as viewer:
            dpg.add_text(add_line_numbers(contents))
        
        with dpg.theme() as viewer_theme:
            with dpg.theme_component(dpg.mvAll):
                dpg.add_theme_color(dpg.mvThemeCol_ChildBg, (27, 27, 27, 255), category=dpg.mvThemeCat_Core)
        
        dpg.bind_item_theme(viewer, viewer_theme)
