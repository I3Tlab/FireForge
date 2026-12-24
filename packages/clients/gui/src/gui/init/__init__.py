import os
import sys
import queue
import traceback

from functools import partial

from fireforge.api import transport
from fireforge.api.client import manifest as manifest_api, registry as registry_api
from gui.engine.console.console import init_console, receive_output
from gui.engine.neditor.pallete import add_to_pallete
from gui.ui.layout import build_main_window

from gui.engine.console.console import log


c_queue = queue.Queue()

class ConsoleRedirect:
    def __init__(self, mode):
        self.mode = mode

    def write(self, message):
        if message and message.strip():
            c_queue.put((message.strip(), self.mode))

    def flush(self):
        pass

def configure_connection(connection):
    transport.configure(partial(connection.request, on_output=receive_output))


def init(connection):
    configure_connection(connection)

    registry = registry_api.refresh()
    manifest = manifest_api.read_manifest()

    add_to_pallete(manifest['pallete_positions'], registry=registry)
    build_main_window()
    init_console()

def handle_exception_verbose(exc_type, exc_value, exc_traceback):
    if exc_type is KeyboardInterrupt:
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    log(''.join(traceback.format_exception(exc_type, exc_value, exc_traceback)), level='ERR')

def handle_exception(exc_type, exc_value, exc_traceback):
    if exc_type is KeyboardInterrupt:
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return

    log(f"{exc_type.__module__}.{exc_type.__name__}: {exc_value}", level='ERR')
