from concurrent.futures import ThreadPoolExecutor
from queue import Empty, SimpleQueue
import threading
import time

import dearpygui.dearpygui as dpg

from fireforge.api.client import compilation, data, execution
from gui.api.window import FireForgeWindow

MODULESIMU_WINDOW = FireForgeWindow('modulesimu_window', height=700, width=1000, center=True)

class ModuleSimuState:
    def __init__(self):
        self.STATUS_REGISTRY = {
            "NOT RUNNING": (150, 150, 150),
            "RUNNING": (255, 190, 0),
            "PASS": (50, 200, 50),
            "FAIL": (255, 75, 75)
        }
        
        
        self.results = SimpleQueue()
        self.cancel = threading.Event()
        self.running = False
        self.simu_status = 'NOT RUNNING'

    def get_status_color(self):
        return self.STATUS_REGISTRY.get(self.simu_status, self.STATUS_REGISTRY['NOT RUNNING'])

    def reset(self):
        self.running = False
        self.simu_status = 'NOT RUNNING'
        
    
state = ModuleSimuState()


def receive_simulation_output(text):
    for line in text.splitlines(keepends=True):
        for source in ("server", "client"):
            prefix = f"[{source}] "
            if line.startswith(prefix):
                state.results.put({"source": source, "text": line[len(prefix):].rstrip("\r\n") + "\n"})
                break


def run_simulation(module, infile, outfile):
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:
            result = worker.submit(execution.reconstruct, module, infile, outfile,
                                   verbose=True, on_output=receive_simulation_output)
            while not result.done():
                if state.cancel.is_set():
                    execution.cancel_reconstruction()
                time.sleep(0.25)
            state.results.put(dict(result.result(), finished=True))
    except (RuntimeError, OSError, ValueError) as error:
        state.results.put({"finished": True, "passed": False,
                           "server_log": str(error), "client_log": ""})


def on_close(*args):
    stop_simulation_cb()
    rebuild_simu_logs()
    update_simustatus_display()
    if not state.running:
        state.reset()
    
    MODULESIMU_WINDOW.close()

def update_simustatus_display():
    if dpg.does_item_exist('simustatus'):
        dpg.set_value('simustatus', f'SIMUSTATUS: [{state.simu_status}]')
        dpg.configure_item('simustatus', color=state.get_status_color())


def rebuild_simu_logs():
    while True:
        try:
            result = state.results.get_nowait()
        except Empty:
            break
        if result.get("finished"):
            state.running = False
            state.simu_status = ('NOT RUNNING' if state.cancel.is_set() else
                                 'PASS' if result['passed'] else 'FAIL')
            update_simustatus_display()
        if MODULESIMU_WINDOW.exists():
            if "source" in result:
                tag = f"modulesimu_{result['source']}_text"
                dpg.set_value(tag, dpg.get_value(tag) + result["text"])
            else:
                dpg.set_value("modulesimu_server_text", result["server_log"])
                dpg.set_value("modulesimu_client_text", result["client_log"])
            for tag in ("modulesimu_server_window", "modulesimu_client_window"):
                dpg.set_y_scroll(tag, dpg.get_y_scroll_max(tag))


def start_simulation_cb():
    if state.running:
        return

    outfile = dpg.get_value('outfile_selector')
    infile = dpg.get_value('infile_selector')
    module = dpg.get_value('module_selector')
    
    dpg.set_value("modulesimu_server_text", "")
    dpg.set_value("modulesimu_client_text", "")
    state.cancel.clear()
    state.running = True
    state.simu_status = 'RUNNING'
    threading.Thread(target=run_simulation, args=(module, infile, outfile), daemon=True).start()

    update_simustatus_display()


def stop_simulation_cb():
    if state.running:
        state.cancel.set()
    state.simu_status = 'NOT RUNNING'
    update_simustatus_display()

    dpg.set_value("modulesimu_server_text", 'Server')
    dpg.set_value("modulesimu_client_text", 'Client')

def open_modulesimu():
    with MODULESIMU_WINDOW.open(label='ModuleSimu', no_resize=True, modal=True, on_close=on_close):
        with dpg.group(horizontal=True):
            dpg.add_text("ModuleSimu")
            dpg.add_text("Simulate a client-server recon", color=(100, 100, 100))
            
        dpg.add_text(
            f'SIMUSTATUS: [{state.simu_status}]',
            tag='simustatus',
            color=state.get_status_color()
        )
        
        with dpg.group(horizontal=True):
            modules = [entry["name"] for entry in compilation.list_library("modules")]
            
            dpg.add_text('Select Module', color=(100, 100, 100))
        
            dpg.add_combo(
                tag='module_selector',
                items=modules,
                default_value=modules[0] if modules else ""
            )
            
            dpg.add_button(label='Start Simulation', callback=start_simulation_cb, width=-1)

        with dpg.group(horizontal=True):
            infiles = [entry["name"] for entry in data.list_data("input") if entry["name"].endswith(".h5")]
            
            dpg.add_text('Select Data File', color=(100, 100, 100))
        
            dpg.add_combo(
                tag='infile_selector',
                items=infiles,
                default_value=infiles[0] if infiles else ""
            )
            
            dpg.add_button(label='Stop', callback=stop_simulation_cb, width=-1)

        with dpg.group(horizontal=True):
            dpg.add_text('Name Out File   ', color=(100, 100, 100))
            dpg.add_input_text(tag='outfile_selector', default_value='output.h5', hint='Example: output.h5')
        
        dpg.add_spacer()
            
        
        with dpg.group(horizontal=True, tag='server_client_group'):
            with dpg.child_window(tag='modulesimu_server_window', height=-1, width=500, border=True, horizontal_scrollbar=True) as essw:
                dpg.add_text("Server", tag='modulesimu_server_text')
            
                max_scroll = dpg.get_y_scroll_max("modulesimu_server_window")
                dpg.set_y_scroll("modulesimu_server_window", max_scroll)

                max_x = dpg.get_x_scroll_max("modulesimu_server_window")
                dpg.set_x_scroll("modulesimu_server_window", max_x)

            with dpg.theme() as essw_theme:
                with dpg.theme_component(dpg.mvAll):
                    dpg.add_theme_color(
                        dpg.mvThemeCol_ChildBg, 
                        (27, 27, 27, 255), 
                        category=dpg.mvThemeCat_Core
                    )
                    
            dpg.bind_item_theme(essw, essw_theme)
            

            with dpg.child_window(tag='modulesimu_client_window', height=-1, width=-1, border=True, horizontal_scrollbar=True) as escw:
                dpg.add_text("Client", tag='modulesimu_client_text')

                max_scroll = dpg.get_y_scroll_max("modulesimu_client_window")
                dpg.set_y_scroll("modulesimu_client_window", max_scroll)

                max_x = dpg.get_x_scroll_max("modulesimu_client_window")
                dpg.set_x_scroll("modulesimu_client_window", max_x)

            with dpg.theme() as escw_theme:
                with dpg.theme_component(dpg.mvAll):
                    dpg.add_theme_color(
                        dpg.mvThemeCol_ChildBg, 
                        (27, 27, 27, 255), 
                        category=dpg.mvThemeCat_Core
                    )
                    
            dpg.bind_item_theme(escw, escw_theme)
            
