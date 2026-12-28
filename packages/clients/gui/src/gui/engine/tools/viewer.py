import gc
import threading

import dearpygui.dearpygui as dpg
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
import numpy as np

from gui.engine.console.console import log


def create_viewer(window, texture, registry, text, slider, button, name, ready_label, *, slider_width=185):
    return {
        'window': window, 'texture': texture, 'registry': registry,
        'text': text, 'slider': slider, 'button': button, 'name': name,
        'ready_label': ready_label, 'slider_width': slider_width, 'lock': threading.Lock(),
        'cancel': None, 'source': None,
    }


def delete(item):
    if dpg.does_item_exist(item):
        dpg.delete_item(item)


def delete_image_items(viewer):
    viewer['window'].close()
    delete(viewer['texture'])
    delete(viewer['registry'])


def release_render_data(viewer):
    with viewer['lock']:
        cancel_event = viewer['cancel']
        viewer['cancel'] = None
        viewer['source'] = None

    if cancel_event is None:
        return False
    cancel_event.set()
    gc.collect()
    return True


def close_image(viewer, *args):
    delete_image_items(viewer)
    if release_render_data(viewer):
        log(f"Released {viewer['name']} image data from memory.")


def begin_render(viewer, slices):
    close_image(viewer)
    cancel_event = threading.Event()
    with viewer['lock']:
        viewer['cancel'] = cancel_event
        viewer['source'] = slices
    return cancel_event


def render_slice(slice_data):
    """Draw one slice as a flat RGBA texture, scaled to its own range."""
    figure = Figure(figsize=(5, 5), dpi=100, facecolor='none')
    canvas = FigureCanvasAgg(figure)
    axes = figure.add_axes((0, 0, 1, 1))
    axes.imshow(slice_data, cmap='gray')
    axes.axis('off')
    canvas.draw()
    rgba = np.asarray(canvas.buffer_rgba(), dtype=np.float32) / 255
    height, width = rgba.shape[:2]
    return width, height, rgba.ravel()


def fail(viewer, title, error):
    log(f"Could not display '{title}': {error or type(error).__name__}", "ERR")
    if dpg.does_item_exist(viewer['button']):
        dpg.configure_item(viewer['button'], enabled=True)


def render_to_dpg(viewer, slices, title, cancel_event):
    """Draw the first slice, then open the window. Other slices are drawn when selected."""
    if cancel_event.is_set():
        return
    total_slices = len(slices)
    if not total_slices:
        log(f"No renderable images found in '{title}'.", "WARN")
        dpg.configure_item(viewer['button'], enabled=True)
        return
    try:
        texture = render_slice(slices[0])
    except Exception as error:
        fail(viewer, title, error)
        return

    def show_images():
        create_dpg_objects(viewer, title, texture, total_slices, cancel_event)

    dpg.split_frame(delay=1)
    dpg.set_frame_callback(dpg.get_frame_count() + 1, show_images)


def create_dpg_objects(viewer, title, texture, total_slices, cancel_event):
    if cancel_event.is_set():
        return

    width, height, pixels = texture

    delete_image_items(viewer)

    def on_close():
        close_image(viewer)

    with dpg.texture_registry(tag=viewer['registry']):
        dpg.add_dynamic_texture(
            width=width,
            height=height,
            default_value=pixels,
            tag=viewer['texture'],
        )

    with viewer['window'].open(
        label=f"{viewer['name']} - {title}",
        no_resize=True,
        on_close=on_close,
    ):
        dpg.add_image(viewer['texture'], width=256, height=256)

        if total_slices > 1:
            dpg.add_separator()
            dpg.add_text(f"Slice 1 / {total_slices}", tag=viewer['text'])

            def update_slice(sender, app_data, user_data=None):
                slices = viewer['source']
                if cancel_event.is_set() or slices is None:
                    return

                current_val = dpg.get_value(viewer['slider'])
                if user_data == 'prev':
                    current_val = max(1, current_val - 1)
                elif user_data == 'next':
                    current_val = min(total_slices, current_val + 1)
                else:
                    current_val = int(app_data)
                try:
                    _, _, pixels = render_slice(slices[current_val - 1])
                except Exception as error:
                    fail(viewer, title, error)
                    return
                if cancel_event.is_set():
                    return
                dpg.set_value(viewer['slider'], current_val)
                dpg.set_value(viewer['texture'], pixels)
                dpg.set_value(viewer['text'], f"Slice {current_val} / {total_slices}")

            with dpg.group(horizontal=True):
                dpg.add_button(label=' < ', callback=update_slice, user_data='prev')
                dpg.add_slider_int(
                    tag=viewer['slider'],
                    default_value=1,
                    min_value=1,
                    max_value=total_slices,
                    width=viewer['slider_width'],
                    callback=update_slice
                )
                dpg.add_button(label=' > ', callback=update_slice, user_data='next')
        else:
            dpg.add_text("Slice 1 / 1", color=(150, 150, 150))

    dpg.configure_item(viewer['button'], enabled=True)
    log(f"{viewer['ready_label']} '{title}' is ready ({total_slices} images).", "OK")
