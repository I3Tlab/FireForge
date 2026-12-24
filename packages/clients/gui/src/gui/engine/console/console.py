import datetime
import os
import queue
import threading

import dearpygui.dearpygui as dpg

from gui import constants


CONSOLE_REGISTRY = {
    "USER": (255, 255, 255),
    "INTRO": (150, 150, 150),
    "INFO": (135, 206, 235),
    "LOG": (135, 206, 235),
    "OK": (50, 200, 50),
    "WARN": (255, 165, 0),
    "ERR": (255, 75, 75)
}

CONSOLE_CONTENT = "console_content"
CONSOLE_CONTENT_WINDOW = "console_content_window"

console_messages = []
message_queue = queue.SimpleQueue()
log_file_lock = threading.Lock()
scroll_pending = False
scroll_last_max = None
    

def send_console_message():
    msg = dpg.get_value('console_command').strip()
    
    if not msg:
        return
    
    log(msg, "USER")

def list_console_output():
    try:
        with open(constants.CONSOLE_GUI_LOG, "r", encoding="utf-8", errors="replace") as file:
            return file.read()
    except FileNotFoundError:
        return "File not found."

def init_console_log(init):
    os.makedirs(os.path.dirname(constants.CONSOLE_GUI_LOG), exist_ok=True)
    open(constants.CONSOLE_GUI_LOG, "w", encoding="utf-8").close()
    
    with open(constants.CONSOLE_GUI_LOG, "a", encoding="utf-8") as f:
        f.write(f"\n{init}")

def _set_console_messages(messages):
    console_messages[:] = messages


def _append_console_message(text, level):
    console_messages.append((text, level))


def init_console():
    init = format("INTRO", "Welcome to FireForge (type '?' for help).")
    

    _set_console_messages([(init, "INTRO")])
    init_console_log(init)
    rebuild_console()
    
def clear_console():
    _set_console_messages([(format("INTRO", "Welcome to FireForge (type '?' for help)."), "INTRO")])
    
    flush_queue()
    rebuild_console()


def scroll_bottom():
    if dpg.does_item_exist(CONSOLE_CONTENT_WINDOW):
        dpg.set_y_scroll(
            CONSOLE_CONTENT_WINDOW,
            dpg.get_y_scroll_max(CONSOLE_CONTENT_WINDOW),
        )

def flush_queue():
    while True:
        try:
            message_queue.get_nowait()
        except queue.Empty:
            break

def flush_console_messages():
    global scroll_pending, scroll_last_max

    added = False
    
    while True:
        try:
            text, level = message_queue.get_nowait()
        except queue.Empty:
            break

        _append_console_message(text, level)
        add_console_message(text, level)
        added = True

    if added:
        scroll_pending = True
        scroll_last_max = None


def flush_console_scroll():
    global scroll_pending, scroll_last_max

    if not scroll_pending or not dpg.does_item_exist(CONSOLE_CONTENT_WINDOW):
        return

    scroll_max = dpg.get_y_scroll_max(CONSOLE_CONTENT_WINDOW)
    dpg.set_y_scroll(CONSOLE_CONTENT_WINDOW, scroll_max)

    if scroll_last_max == scroll_max:
        scroll_pending = False
        scroll_last_max = None
    else:
        scroll_last_max = scroll_max


def add_console_message(message, level):
    if not dpg.does_item_exist(CONSOLE_CONTENT):
        rebuild_console()
        return

    dpg.add_text(
        message,
        color=CONSOLE_REGISTRY[level],
        parent=CONSOLE_CONTENT,
        wrap=0,
    )


def rebuild_console():
    global scroll_pending, scroll_last_max

    if dpg.does_item_exist(CONSOLE_CONTENT):
        dpg.delete_item(CONSOLE_CONTENT)

    with dpg.group(tag=CONSOLE_CONTENT, parent=CONSOLE_CONTENT_WINDOW):
        for msg, level in console_messages:
            dpg.add_text(msg, color=CONSOLE_REGISTRY[level], wrap=0)

    scroll_pending = True
    scroll_last_max = None


def format(level, text):
    timestamp = datetime.datetime.now().strftime("%H:%M:%S")
    
    if level == "LOG":
        return f"[{timestamp}] {text}"
    return f"[{timestamp}] {level} - {text}"

def update_console_log(text):
    with log_file_lock:
        os.makedirs(os.path.dirname(constants.CONSOLE_GUI_LOG), exist_ok=True)
        with open(constants.CONSOLE_GUI_LOG, "a", encoding="utf-8") as f:
            f.write(f"\n{text}")
        

def log(message, level="INFO"):
    text = format(level, message)

    update_console_log(text)
    message_queue.put((text, level))


def log_activity(message):
    """Queue compiler and validator activity without a level label."""
    log(message, "LOG")


def receive_output(text):
    for line in text.splitlines():
        if line.strip():
            log_activity(line)
