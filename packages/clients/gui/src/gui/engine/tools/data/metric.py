import dearpygui.dearpygui as dpg
import numpy as np

from fireforge.api.client import data
from gui.engine.tools.data.simuviewer import extract_data
from gui.api.window import FireForgeWindow
from gui.engine.console.console import log


METRIC_WINDOW = FireForgeWindow('metric_window', height=180, width=475, center=True)


def close_metric(*args):
    METRIC_WINDOW.close()
    release_metric_resources()


def release_metric_resources():
    for tag in ('metric_texture_registry', 'metric_table_theme'):
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)


def resize_metric_window(height):
    margin = 20
    viewport_height = dpg.get_viewport_client_height()
    height = min(height, max(1, viewport_height - 2 * margin))
    x, y = dpg.get_item_pos(METRIC_WINDOW.tag)
    y = max(margin, min(y, viewport_height - margin - height))
    dpg.configure_item(METRIC_WINDOW.tag, height=height, pos=(x, y))


def clear_metric_results():
    dpg.delete_item('metric_results', children_only=True)
    release_metric_resources()
    resize_metric_window(180)


def show_metric_report(metrics):
    with dpg.theme(tag='metric_table_theme') as table_theme:
        with dpg.theme_component(dpg.mvTable):
            dpg.add_theme_style(dpg.mvStyleVar_CellPadding, 8, 4)

    with dpg.group(parent='metric_results'):
        dpg.add_spacer(height=4)
        dpg.add_text('Comparison report', color=(135, 206, 235))
        with dpg.table(header_row=True, row_background=True, borders_innerH=True,
                       borders_outerH=True, pad_outerX=True,
                       policy=dpg.mvTable_SizingStretchProp, width=460) as table:
            dpg.add_table_column(label='Metric')
            dpg.add_table_column(label='Value')
            dpg.add_table_column(label='Best value')
            for name, value in metrics.items():
                best = '1' if name == 'SSIM' else ('Higher' if name == 'PSNR (dB)' else '0')
                with dpg.table_row():
                    dpg.add_text(name)
                    dpg.add_text(f'{value:.6g}', color=(135, 206, 235))
                    dpg.add_text(best, color=(160, 160, 160))
        dpg.bind_item_theme(table, table_theme)
        dpg.add_spacer(height=4)
        dpg.add_text('SSIM: mean across slices, using the reference range.\n', wrap=460, color=(160, 160, 160))


def image_texture(image, low, scale):
    gray = np.clip((np.abs(image) - low) / scale, 0, 1).astype(np.float32)
    rgba = np.ones((*gray.shape, 4), dtype=np.float32)
    rgba[:, :, :3] = gray[:, :, None]
    return rgba.ravel()


def update_metric_slice(sender, app_data, user_data):
    rdata, tdata, low, scale = user_data
    index = int(app_data) - 1
    dpg.set_value('metric_reference_texture', image_texture(rdata[index], low, scale))
    dpg.set_value('metric_target_texture', image_texture(tdata[index], low, scale))
    dpg.set_value('metric_slice_text', f'Slice {index + 1} / {len(rdata)}')


def show_metric_images(rdata, tdata):
    rdata = rdata.reshape(-1, *rdata.shape[-2:])
    tdata = tdata.reshape(-1, *tdata.shape[-2:])
    low = float(np.min(rdata))
    high = float(np.max(rdata))
    if low == high:
        low = 0.0
    scale = high - low or 1.0
    height, width = rdata.shape[-2:]
    factor = min(225 / width, 225 / height)
    image_width, image_height = max(1, int(width * factor)), max(1, int(height * factor))

    with dpg.texture_registry(tag='metric_texture_registry'):
        dpg.add_dynamic_texture(width, height, image_texture(rdata[0], low, scale),
                                tag='metric_reference_texture')
        dpg.add_dynamic_texture(width, height, image_texture(tdata[0], low, scale),
                                tag='metric_target_texture')

    with dpg.group(parent='metric_results'):
        dpg.add_spacer(height=8)
        dpg.add_separator()
        with dpg.group(horizontal=True):
            for label, texture in (('Reference', 'metric_reference_texture'),
                                   ('Target', 'metric_target_texture')):
                with dpg.group(width=225):
                    dpg.add_text(label, color=(135, 206, 235))
                    dpg.add_image(texture, width=image_width, height=image_height)
        dpg.add_text(f'Slice 1 / {len(rdata)}', tag='metric_slice_text')
        if len(rdata) > 1:
            dpg.add_slider_int(min_value=1, max_value=len(rdata), default_value=1,
                               width=460, callback=update_metric_slice,
                               user_data=(rdata, tdata, low, scale))
    resize_metric_window(500 + image_height)


def run_metric():
    reference = dpg.get_value('reference_outfile_selector_metric')
    target = dpg.get_value('target_outfile_selector_metric')
    clear_metric_results()

    try:
        if not reference or not target:
            raise ValueError('Select a reference and target output file.')
        metrics = data.metrics(reference, target)
        rdata = np.stack(extract_data(reference))
        tdata = np.stack(extract_data(target))
    except (RuntimeError, OSError, ValueError, KeyError, TypeError) as error:
        message = f'Could not compute metrics: {error}'
        log(message, 'ERR')
        dpg.add_text(message, parent='metric_results',
                     wrap=460, color=(255, 100, 100))
        resize_metric_window(240)
        return

    show_metric_report(metrics)
    show_metric_images(rdata, tdata)


def rebuild_metric():
    with METRIC_WINDOW.open(label='RunMetric', on_close=close_metric, no_resize=True):
        resize_metric_window(METRIC_WINDOW.height)
        files = [entry['name'] for entry in data.list_data('output') if entry['name'].lower().endswith('.h5')]
        if not files:
            dpg.add_text('No Outfiles Detected ...', color=(100, 100, 100))
            resize_metric_window(90)
            return

        with dpg.group(horizontal=True):
            with dpg.group():
                dpg.add_text("Reference")
                dpg.add_combo(
                    tag='reference_outfile_selector_metric',
                    items=files,
                    default_value=files[0],
                    width=225,
                    callback=clear_metric_results,
                )
            with dpg.group():
                dpg.add_text("Target")
                dpg.add_combo(
                    tag='target_outfile_selector_metric',
                    items=files,
                    default_value=files[0],
                    width=225,
                    callback=clear_metric_results,
                )

        dpg.add_spacer()
        dpg.add_button(label='Compute Metrics', width=-1, callback=run_metric)
        with dpg.group(tag='metric_results'):
            pass


def open_metric():
    close_metric()
    rebuild_metric()
