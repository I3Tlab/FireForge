from pathlib import Path, PurePosixPath
import threading

import dearpygui.dearpygui as dpg
import numpy as np

from fireforge.api.client import diagnostics
from fireforge.api.client import file as file_api
from gui.api.window import FireForgeWindow
from gui.engine.console.console import log
from gui.engine.tools import viewer


MAIN_WINDOW = 'debugviewer_window'
IMG_WINDOW = 'debugviewer_img_window'
IMG_TEXTURE = 'debugviewer_img_texture'
IMG_TEXTURE_REGISTRY = 'debugviewer_img_texture_registry'
SLICE_TEXT = 'debugviewer_slice_text'
SLICE_SLIDER = 'debugviewer_slice_slider'

DEBUGVIEWER_WINDOW = FireForgeWindow(MAIN_WINDOW, height=200, width=400, center=True)
DEBUGVIEWER_IMAGE_WINDOW = FireForgeWindow(IMG_WINDOW, height=360, width=274, center=True)


_viewer = viewer.create_viewer(
    DEBUGVIEWER_IMAGE_WINDOW, IMG_TEXTURE, IMG_TEXTURE_REGISTRY, SLICE_TEXT,
    SLICE_SLIDER, 'capture_viewer_btn', 'DebugViewer', 'Debug capture', slider_width=150,
)


def delete(item):
    if dpg.does_item_exist(item):
        dpg.delete_item(item)


def delete_debugviewer_img_items():
    viewer.delete_image_items(_viewer)


def release_render_data():
    return viewer.release_render_data(_viewer)


def close_debugviewer_img():
    viewer.close_image(_viewer)


def begin_render(slices):
    return viewer.begin_render(_viewer, slices)


def render_to_dpg(slices, title, cancel_event):
    viewer.render_to_dpg(_viewer, slices, title, cancel_event)


def open_debugviewer_img(s, a, u):
    selected_folder = dpg.get_value('select_debug_folder_dv')
    selected_capture = dpg.get_value('capture_selector')

    if not selected_folder or not selected_capture:
        return

    dpg.configure_item('capture_viewer_btn', enabled=False)

    log(f"Loading debug capture '{selected_capture}' ...")
    try:
        path = file_api.stat_file("captures", selected_folder + "/" + selected_capture)["path"]
        slices = extract_data(path)
    except (OSError, ValueError, RuntimeError) as error:
        dpg.configure_item('capture_viewer_btn', enabled=True)
        log(f"Could not load '{selected_capture}': {error}", "ERR")
        return

    height, width = slices.shape
    log(f"Loaded '{selected_capture}': {len(slices)} images at {height} x {width}.")
    log(f"Starting render for '{selected_capture}' ...")

    cancel_event = begin_render(slices)
    thread = threading.Thread(
        target=render_to_dpg,
        args=(slices, selected_capture, cancel_event),
        daemon=True,
    )
    thread.start()


class CaptureSlices:
    """The [y, x] slices of a capture, read from disk one at a time."""

    def __init__(self, path):
        self.path = path
        array = self.open()
        if array.ndim < 2:
            raise ValueError(f"expected at least 2 dimensions, got shape {array.shape}")
        if not array.size:
            raise ValueError(f"the array is empty, with shape {array.shape}")
        if not (np.issubdtype(array.dtype, np.number) or array.dtype == bool):
            raise ValueError(f"cannot show values of type {array.dtype}")
        self.leading, self.shape = array.shape[:-2], array.shape[-2:]
        self.is_kspace = 'kspace' in Path(path).stem.lower()
        self.is_complex = np.iscomplexobj(array)

    def open(self):
        return np.load(self.path, mmap_mode='r', allow_pickle=False)

    def __len__(self):
        return int(np.prod(self.leading))

    def __getitem__(self, index):
        if not 0 <= index < len(self):
            raise IndexError(index)
        data = np.array(self.open()[np.unravel_index(index, self.leading)] if self.leading else self.open())
        if self.is_kspace:
            return np.log1p(np.abs(data) + 1e-8)
        return np.abs(data) if self.is_complex else data


def extract_data(path):
    slices = CaptureSlices(path)
    if slices.is_kspace:
        log("Applying logarithmic magnitude scaling to k-space capture ...")
    elif slices.is_complex:
        log("Converting complex capture to magnitude ...")
    if len(slices.leading) > 1:
        log(f"Showing every [y, x] slice across the leading dimensions {slices.leading}.")
    return slices


def rebuild_debugviewer():
    rebuild_capture_selector()


def rebuild_capture_selector():
    selected_folder = dpg.get_value('select_debug_folder_dv')
    delete('debugviewer_selection')

    captures = []
    if selected_folder:
        captures = sorted(PurePosixPath(entry["name"]).relative_to(selected_folder).as_posix()
                          for entry in file_api.list_files("captures", selected_folder, recursive=True)
                          if not entry["is_dir"] and entry["name"].lower().endswith(".npy"))

    with dpg.group(tag='debugviewer_selection', parent=MAIN_WINDOW):
        dpg.add_combo(
            tag='select_debug_folder_dv',
            items=[entry["name"] for entry in diagnostics.list_captures()],
            default_value=selected_folder,
            callback=rebuild_capture_selector,
            width=-1
        )

        dpg.add_combo(
            tag='capture_selector',
            items=captures,
            default_value=captures[0] if captures else '',
            width=-1
        )

        dpg.add_button(tag='capture_viewer_btn', label='View Capture', width=-1, callback=open_debugviewer_img, user_data=selected_folder)


def close_debugviewer():
    DEBUGVIEWER_WINDOW.close()
    close_debugviewer_img()


def open_debugviewer():
    with DEBUGVIEWER_WINDOW.open(
        label='DebugViewer',
        no_resize=True,
        on_close=close_debugviewer
    ):

        debug_folders = [entry["name"] for entry in diagnostics.list_captures()]


        with dpg.group(tag='debugviewer_selection'):
            dpg.add_combo(
                tag='select_debug_folder_dv',
                items=debug_folders,
                default_value=debug_folders[0] if debug_folders else '',
                callback=rebuild_capture_selector,
                width=-1
            )

        dpg.add_spacer()

        # rebuild_capture_selector()

    rebuild_debugviewer()
