import argparse
import ctypes
import sys
import time
import traceback
import queue
import time
import os

import dearpygui.dearpygui as dpg

from fireforge import constants

from gui import constants as gconstants
from gui.ui.resize import resize_callback, update_panel_resize
from gui.ui.theme import apply_global_theme

from gui.engine.console.console import (
    flush_console_messages,
    flush_console_scroll,
    log,
)

from gui.engine.server import update_server_output
from gui.engine.tools.moduletools import modulesimu

from gui.shortcuts import init_handlers
from gui.init import init, handle_exception_verbose, handle_exception, ConsoleRedirect, c_queue
from gui.init.login import login
    
os.environ.setdefault("LP_NUM_THREADS", "2")


def run(host=constants.IPC_HOST, master_port=constants.MASTER_PORT):
    if sys.platform == "win32":
        set_app_id = (
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID
        )
        set_app_id.argtypes = [ctypes.c_wchar_p]
        set_app_id.restype = ctypes.c_long
        set_app_id("MGH.FireForge")

    dpg.create_context()
    
    previous_stderr = sys.stderr
    previous_excepthook = sys.excepthook
    
    try:
        dpg.create_viewport(
            title="FireForge",
            height=300,
            width=440,
            small_icon=str(gconstants.ICON_PATH),
            large_icon=str(gconstants.ICON_PATH),
        )


        dpg.setup_dearpygui()
        dpg.show_viewport()

        apply_global_theme()
        connection = login(host, master_port)
        if connection is None:
            return
        dpg.configure_viewport(0, width=1200, height=800)

        init(connection)

        sys.stderr = ConsoleRedirect(mode='ERR')
        sys.excepthook = handle_exception_verbose


        with dpg.handler_registry(tag='main_handler_registry'):
            init_handlers()

        dpg.set_viewport_resize_callback(resize_callback)
        resize_callback()

        FRAME_INTERVAL = 1 / 60
        last_update = time.time()
        while dpg.is_dearpygui_running():
            frame_start = time.perf_counter()
            if time.time() - last_update >= 0.1:
                modulesimu.rebuild_simu_logs()
                if not modulesimu.state.running:
                    update_server_output()
                last_update = time.time()

            while not c_queue.empty():
                msg, lvl = c_queue.get()

                log(msg, lvl)

            flush_console_messages()
            dpg.render_dearpygui_frame()
            update_panel_resize()
            flush_console_scroll()

            time.sleep(max(0.0, FRAME_INTERVAL - (time.perf_counter() - frame_start)))
    finally:
        sys.stderr = previous_stderr
        sys.excepthook = previous_excepthook
        dpg.destroy_context()


def main():
    parser = argparse.ArgumentParser(description="FireForge graphical client")
    parser.add_argument('--host', default=constants.IPC_HOST)
    parser.add_argument('--master-port', type=int, default=constants.MASTER_PORT)
    arguments = parser.parse_args()
    run(host=arguments.host, master_port=arguments.master_port)
