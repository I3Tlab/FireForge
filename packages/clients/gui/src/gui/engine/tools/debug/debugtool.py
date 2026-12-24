import dearpygui.dearpygui as dpg

from fireforge.api.client import diagnostics
from fireforge.api.client import file as file_api
from gui.api.window import FireForgeWindow
from gui.engine.console.console import log

DEBUGTOOL_WINDOW = FireForgeWindow("debugtool_window", height=700, width=1000, center=True)
REMOVE_DEBUG_CONFIRMATION_WINDOW = FireForgeWindow("remove_debug_confirmation", height=110, width=300, center=True)


def delete(tag):
    if dpg.does_item_exist(tag):
        dpg.delete_item(tag)


def close_debugtool(*args):
    REMOVE_DEBUG_CONFIRMATION_WINDOW.close()
    DEBUGTOOL_WINDOW.close()


def on_run_debug(s, a, u):
    debug_folder = u
    
    trace = {}
    for record in diagnostics.inspect_capture(debug_folder):
        node = trace.setdefault(record["nid"], {"index": len(trace) + 1,
                                              "node_name": record["node_name"], "records": []})
        dimensions = " x ".join(str(size) for size in record["shape"] or []) or "scalar"
        description = f"({dimensions})  {record['dtype']}" if record["path"] else "not captured"
        node["records"].append(dict(record, description=description))

    delete("debugtool_results")
    
    with dpg.group(tag="debugtool_results", parent="debugtool_trace"):
        for node in trace.values():
            dpg.add_text(f"{node['index']}. {node['node_name']}", color=(235, 112, 45))
            with dpg.table(header_row=True, borders_innerH=True, borders_outerH=True,
                           borders_innerV=True, borders_outerV=True, resizable=True,
                           policy=dpg.mvTable_SizingStretchProp):
                dpg.add_table_column(label="Type")
                dpg.add_table_column(label="Port")
                dpg.add_table_column(label="Captured shape / dtype")
                for record in node["records"]:
                    with dpg.table_row():
                        dpg.add_text(record["type"].upper())
                        dpg.add_text(record["port"])
                        color = (150, 150, 150) if record["description"] == "not captured" else (230, 230, 230)
                        dpg.add_text(record["description"], color=color)
            dpg.add_spacer(height=8)
    
    dpg.add_button(label='Delete Captures', callback=open_remove_confirmation, user_data=debug_folder, width=-1, parent='debugtool_results')
    


def on_rmv_debug_folder(s, a, u):
    REMOVE_DEBUG_CONFIRMATION_WINDOW.close()
    diagnostics.delete_capture(u)

    log(f"Removed debug capture  '{u}'.", "OK")
    open_debugtool()


def open_remove_confirmation(s, a, u):
    with REMOVE_DEBUG_CONFIRMATION_WINDOW.open(label="Remove Debug Captures", modal=True, no_resize=True):
        dpg.add_text(f"Delete all captures in '{u}'?", wrap=275)
        with dpg.group(horizontal=True):
            dpg.add_button(label="Cancel", callback=REMOVE_DEBUG_CONFIRMATION_WINDOW.close, width=130)
            dpg.add_button(label="Delete", callback=on_rmv_debug_folder, user_data=u, width=-1)


def rebuild_debugtool():
    if not dpg.does_item_exist("debugtool_content"):
        return
    
    debug_folder = dpg.get_value('debug_capture_selector')

    delete("debugtool_body")
    
    
    with dpg.group(tag="debugtool_body", parent="debugtool_content"):
        dpg.add_text(f"DebugFolder: {debug_folder}", color=(50, 50, 50))

        files = file_api.list_files("captures", debug_folder, recursive=True)
        count = sum(not entry["is_dir"] and entry["name"].lower().endswith(".npy") for entry in files)
        
        dpg.add_text(f"Capture folder found - {count} array file(s)", color=(80, 200, 120))

            
        with dpg.group(horizontal=True):
            dpg.add_button(label="Run Debug Trace", callback=on_run_debug, user_data=debug_folder, width=-1)
            
        dpg.add_separator()
        
        with dpg.child_window(tag="debugtool_trace", height=-1, horizontal_scrollbar=True) as dtr:
            dpg.add_group(tag="debugtool_results")

        with dpg.theme() as dtr_theme:    
            with dpg.theme_component(dpg.mvAll):
                dpg.add_theme_color(
                    dpg.mvThemeCol_ChildBg, 
                    (27, 27, 27, 255), 
                    category=dpg.mvThemeCat_Core
                )
        
        dpg.bind_item_theme(dtr, dtr_theme)


def open_debugtool():
    close_debugtool()

    with DEBUGTOOL_WINDOW.open(label="DebugTool", no_resize=True, modal=False, on_close=close_debugtool):
        
        with dpg.group(tag="debugtool_content"):
            with dpg.group(horizontal=True):
                dpg.add_text("DebugTool")
                dpg.add_text("Trace intermediate arrays through the pipeline", color=(100, 100, 100))
            dpg.add_separator()
            
            
            debug_folders = [entry["name"] for entry in diagnostics.list_captures()]
            
            with dpg.group(tag='debug_capture_selection_g'):        
                dpg.add_text("Select Debug Capture Folder", color=(100, 100, 100))
                
                dpg.add_combo(
                    items=debug_folders if debug_folders else [],
                    tag='debug_capture_selector',
                    width=-1,
                    callback=rebuild_debugtool
                )
                
                dpg.add_separator()
