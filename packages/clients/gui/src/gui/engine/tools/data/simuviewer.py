import os
import threading

import dearpygui.dearpygui as dpg
import h5py
import numpy as np

from fireforge.api.client import data
from gui.api.window import FireForgeWindow
from gui.engine.console.console import log
from gui.engine.tools import viewer



MAIN_WINDOW = 'simuviewer_window'
IMG_WINDOW = 'simuviewer_image_window'
IMG_TEXTURE = 'simuviewer_image_texture'
IMG_TEXTURE_REGISTRY = 'simuviewer_image_texture_registry'
SLICE_TEXT = 'simuviewer_slice_text'
SLICE_SLIDER = 'simuviewer_slice_slider'
VIEW_BUTTON = 'simuviewer_view_button'

SIMUVIEWER_WINDOW = FireForgeWindow(MAIN_WINDOW, height=200, width=400, center=True)
SIMUVIEWER_IMAGE_WINDOW = FireForgeWindow(IMG_WINDOW, height=360, width=274, center=True)
RENAME_OUTFILE_WINDOW = FireForgeWindow('rename_outfile_window', height=120, width=300, center=True)
DELETE_OUTFILE_WINDOW = FireForgeWindow('delete_outfile_window', height=120, width=250, center=True)


_viewer = viewer.create_viewer(
    SIMUVIEWER_IMAGE_WINDOW, IMG_TEXTURE, IMG_TEXTURE_REGISTRY, SLICE_TEXT,
    SLICE_SLIDER, VIEW_BUTTON, 'SimuViewer', 'Simulation output',
)


def delete(item):
    if dpg.does_item_exist(item):
        dpg.delete_item(item)


def delete_simuviewer_image_items():
    viewer.delete_image_items(_viewer)


def release_render_data():
    return viewer.release_render_data(_viewer)


def close_simuviewer_image():
    viewer.close_image(_viewer)


def begin_render(slices):
    return viewer.begin_render(_viewer, slices)


def extract_data(outfile):
    filepath = data.info(outfile, "output")["path"]
    slices = []
    if not os.path.exists(filepath):
        return slices
    with h5py.File(filepath, "r") as f:
        if not f.keys():
            return slices
        newest = list(f.keys())[-1]  # one group per run, named by time
        group = f[newest]
        img_keys = [k for k in group.keys() if k.startswith('image_')]
        if img_keys:
            img_keys.sort(key=lambda x: int(x.split('_')[1]) if x.split('_')[1].isdigit() else x)
        elif 'data' in group:
            img_keys = ['']
        else:
            return slices

        for k in img_keys:
            array = group[k]['data'][:] if k else group['data'][:]
            if np.iscomplexobj(array) or np.issubdtype(array.dtype, np.complexfloating):
                array = np.abs(array)
            sq = array.squeeze()
            if sq.ndim == 2:
                slices.append(sq)
            elif sq.ndim == 3:
                for i in range(sq.shape[0]):
                    slices.append(sq[i])
            elif sq.ndim > 3:
                reshaped = sq.reshape(-1, sq.shape[-2], sq.shape[-1])
                for i in range(reshaped.shape[0]):
                    slices.append(reshaped[i])
    return slices


def get_outfiles():
    return [entry["name"] for entry in data.list_data("output") if entry["name"].endswith(".h5")]


def render_to_dpg(slices, title, cancel_event):
    viewer.render_to_dpg(_viewer, slices, title, cancel_event)


def open_simuviewer_image():
    if not dpg.does_item_exist('outfile_selector_simuviewer'):
        return
    outfile = dpg.get_value('outfile_selector_simuviewer')
    if not outfile:
        return

    dpg.configure_item(VIEW_BUTTON, enabled=False)
    log(f"Loading simulation output '{outfile}' ...")
    try:
        slices = extract_data(outfile)
    except (RuntimeError, OSError, ValueError, KeyError, TypeError) as error:
        dpg.configure_item(VIEW_BUTTON, enabled=True)
        log(f"Could not load '{outfile}': {error}", "ERR")
        return

    if not slices:
        dpg.configure_item(VIEW_BUTTON, enabled=True)
        log(f"No image data found in '{outfile}'", "WARN")
        return

    log(
        f"Loaded '{outfile}': {len(slices)} images at "
        f"{slices[0].shape[0]} x {slices[0].shape[1]}."
    )
    log(f"Starting render for '{outfile}' ...")

    cancel_event = begin_render(slices)
    t = threading.Thread(
        target=render_to_dpg,
        args=(slices, outfile, cancel_event),
        daemon=True,
    )
    t.start()


def close_rename_outfile():
    RENAME_OUTFILE_WINDOW.close()


def close_delete_outfile():
    DELETE_OUTFILE_WINDOW.close()


def close_simuviewer():
    SIMUVIEWER_WINDOW.close()
    close_simuviewer_image()
    close_rename_outfile()
    close_delete_outfile()


def open_rename_outfile_popup():
    if not dpg.does_item_exist('outfile_selector_simuviewer'):
        return
    outfile = dpg.get_value('outfile_selector_simuviewer')
    if not outfile:
        return
    with RENAME_OUTFILE_WINDOW.open(
        label='Rename Output File',
        modal=True,
        on_close=close_rename_outfile,
        no_resize=True
    ):
        dpg.add_text("Hint: End filename with '.h5'", color=(200, 200, 200))
        dpg.add_input_text(
            tag='new_outfile_filename',
            default_value=outfile,
            hint='Enter New Filename',
            on_enter=True,
            callback=on_rename_outfile,
            user_data=outfile
        )
        dpg.add_spacer()
        with dpg.group(horizontal=True):
            dpg.add_button(label='Rename', callback=on_rename_outfile, user_data=outfile, width=120)
            dpg.add_button(label='Cancel', callback=close_rename_outfile, width=-1)
        dpg.focus_item('new_outfile_filename')


def on_rename_outfile(s, a, u):
    old_file = u
    new_name = dpg.get_value('new_outfile_filename').strip()

    if not new_name:
        return
    if not new_name.endswith('.h5'):
        log(f"'{new_name}' does not end with '.h5', adding extension.", "WARN")
        new_name += '.h5'

    if old_file == new_name:
        close_rename_outfile()
        return

    try:
        data.rename(old_file, new_name, "output")
    except (RuntimeError, OSError, ValueError) as error:
        log(f"Cannot rename: {error}", "WARN")
        return
    log(f"Renamed '{old_file}' to '{new_name}'", "OK")

    close_simuviewer_image()

    close_rename_outfile()
    rebuild_simuviewer(selected_file=new_name)


def open_delete_outfile_popup():
    if not dpg.does_item_exist('outfile_selector_simuviewer'):
        return
    outfile = dpg.get_value('outfile_selector_simuviewer')
    if not outfile:
        return
    with DELETE_OUTFILE_WINDOW.open(
        label='Delete Output File',
        modal=True,
        on_close=close_delete_outfile,
        no_resize=True
    ):
        dpg.add_text(f"Delete '{outfile}'?")
        dpg.add_text("WARNING: CAN NOT BE UNDONE", color=(255, 165, 0))
        dpg.add_spacer()
        with dpg.group(horizontal=True):
            dpg.add_button(label='Delete', callback=on_delete_outfile, user_data=outfile, width=100)
            dpg.add_button(label='Cancel', callback=close_delete_outfile, width=-1)


def on_delete_outfile(s, a, u):
    outfile = u
    data.delete(outfile, "output")
    log(f"Deleted '{outfile}'", "OK")


    close_simuviewer_image()

    close_delete_outfile()
    rebuild_simuviewer()


def rebuild_simuviewer(selected_file=None):
    if not SIMUVIEWER_WINDOW.exists():
        return

    outfiles = get_outfiles()

    if dpg.does_item_exist('simuviewer_content'):
        dpg.delete_item('simuviewer_content')

    with dpg.group(tag='simuviewer_content', parent='simuviewer_window'):
        dpg.add_text('View ModuleSimu Outputs', color=(100, 100, 100))

        if not outfiles:
            dpg.add_text('No Outfiles Detected ...', color=(100, 100, 100))
        else:
            default_val = selected_file if (selected_file and selected_file in outfiles) else outfiles[0]
            dpg.add_combo(
                tag='outfile_selector_simuviewer',
                items=outfiles,
                default_value=default_val,
            )
            dpg.add_spacer()

            with dpg.group(horizontal=True):
                dpg.add_button(tag=VIEW_BUTTON, label='View Image', callback=open_simuviewer_image)
                dpg.add_button(label='Rename', callback=open_rename_outfile_popup)
                dpg.add_button(label='Delete', callback=open_delete_outfile_popup)


def open_simuviewer():
    with SIMUVIEWER_WINDOW.open(
        label='SimuViewer',
        no_resize=True,
        on_close=close_simuviewer
    ):
        rebuild_simuviewer()
