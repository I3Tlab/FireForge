import inspect
from pathlib import Path
from unittest.mock import Mock

import dearpygui.dearpygui as dpg
import h5py
import numpy as np
import pytest

from gui import constants as gui_constants
from gui.engine.tools import viewer
from gui.engine.tools.data import simuviewer
from gui.engine.tools.debug import debugviewer


pytestmark = pytest.mark.ui


@pytest.mark.parametrize("shape, padding_axis", [((4, 8), 0), ((8, 4), 1)])
def test_render_slice_has_transparent_padding(shape, padding_axis):
    width, height, pixels = viewer.render_slice(np.zeros(shape))
    alpha = pixels.reshape(height, width, 4)[..., 3]
    assert np.all(alpha.take([0, -1], axis=padding_axis) == 0)
    assert np.all(alpha.take(alpha.shape[padding_axis] // 2, axis=padding_axis) == 1)


@pytest.fixture(params=[simuviewer, debugviewer], ids=["simuviewer", "debugviewer"])
def image_viewer(ui, monkeypatch, request):
    tool = request.param
    config = tool._viewer
    dpg.add_button(tag=config["button"], parent=ui.root, enabled=False)
    monkeypatch.setattr(dpg, "split_frame", lambda **kwargs: None)
    monkeypatch.setattr(dpg, "get_frame_count", lambda: 5)
    monkeypatch.setattr(dpg, "set_frame_callback", Mock())
    try:
        yield tool, config
    finally:
        viewer.close_image(config)


def test_render_frame_callback_opens_image_and_close_callback_releases_data(image_viewer, ui):
    tool, config = image_viewer
    slices = [np.zeros((3, 4)), np.ones((3, 4))]
    cancel = tool.begin_render(slices)
    tool.render_to_dpg(slices, "example", cancel)
    frame, callback = dpg.set_frame_callback.call_args.args
    # The native DPG dispatcher requires function metadata, unlike run_callbacks.
    assert inspect.isfunction(callback)
    dpg.run_callbacks([(callback, frame, None, None)])

    assert dpg.get_item_configuration(config["button"])["enabled"]
    assert "Slice 1 / 2" in ui.texts(config["window"].tag)
    ui.invoke(config["slider"], 2)
    assert dpg.get_value(config["text"]) == "Slice 2 / 2"

    on_close = dpg.get_item_configuration(config["window"].tag)["on_close"]
    assert inspect.isfunction(on_close)
    dpg.run_callbacks([(on_close, config["window"].tag, None, None)])
    assert cancel.is_set()
    assert not config["window"].exists()
    assert not dpg.does_item_exist(config["registry"])
    assert config["source"] is None


def test_cancelled_render_frame_callback_does_not_reopen_image(image_viewer):
    tool, config = image_viewer
    slices = [np.ones((3, 4))]
    cancel = tool.begin_render(slices)
    tool.render_to_dpg(slices, "example", cancel)
    viewer.close_image(config)

    frame, callback = dpg.set_frame_callback.call_args.args
    dpg.run_callbacks([(callback, frame, None, None)])
    assert not config["window"].exists()
    assert not dpg.does_item_exist(config["registry"])


def show(tool, config, slices):
    cancel = tool.begin_render(slices)
    tool.render_to_dpg(slices, "example", cancel)
    frame, callback = dpg.set_frame_callback.call_args.args
    dpg.run_callbacks([(callback, frame, None, None)])


def test_volume_slices_are_drawn_only_when_shown(image_viewer, ui, monkeypatch):
    tool, config = image_viewer
    drawn = []
    draw = viewer.render_slice
    monkeypatch.setattr(viewer, "render_slice", lambda data: drawn.append(data[0, 0]) or draw(data))
    volume = np.arange(200)[:, None, None] * np.ones((1, 3, 4)) + np.eye(3, 4) / 2
    show(tool, config, list(volume))
    assert drawn == [volume[0, 0, 0]]
    ui.invoke(config["slider"], 150)
    assert drawn == [volume[0, 0, 0], volume[149, 0, 0]]
    assert dpg.get_value(config["text"]) == "Slice 150 / 200"


def test_unreadable_slice_is_reported_and_keeps_the_viewer_usable(image_viewer, ui):
    tool, config = image_viewer
    broken = np.array([["not", "an"], ["image", "!"]])
    slices = [broken]
    tool.render_to_dpg(slices, "example", tool.begin_render(slices))
    dpg.set_frame_callback.assert_not_called()
    assert dpg.get_item_configuration(config["button"])["enabled"]
    assert "Could not display 'example'" in Path(gui_constants.CONSOLE_GUI_LOG).read_text()

    show(tool, config, [np.eye(3), broken, np.eye(3)])
    ui.invoke(config["slider"], 2)
    assert dpg.get_value(config["text"]) == "Slice 1 / 3"
    ui.invoke(config["slider"], 3)
    assert dpg.get_value(config["text"]) == "Slice 3 / 3"


def test_3d_template_output_opens_as_one_slice_per_partition(connection, ff):
    volume = np.arange(5 * 6 * 7, dtype=np.int16).reshape(5, 6, 7)
    with h5py.File(ff.tmp / "output" / "volume.h5", "w") as output:
        output.create_dataset("dataset/image_0/data", data=volume[:, None, None])
    np.testing.assert_array_equal(np.stack(simuviewer.extract_data("volume.h5")), volume)


def test_multi_coil_3d_capture_is_read_one_slice_at_a_time(tmp_path, monkeypatch):
    monkeypatch.setattr(debugviewer, "log", Mock())
    volume = np.arange(2 * 3 * 4 * 5).reshape(2, 3, 4, 5) * (1 + 1j)
    np.save(tmp_path / "coil_img.npy", volume)
    slices = debugviewer.extract_data(tmp_path / "coil_img.npy")
    assert len(slices) == 6
    np.testing.assert_allclose(slices[4], np.abs(volume[1, 1]))


@pytest.mark.parametrize("values, message", [
    (np.ones(4), "at least 2 dimensions"),
    (np.ones((2, 0, 4)), "empty"),
    (np.array([["a", "b"]]), "cannot show values"),
])
def test_unsupported_captures_give_a_clear_error(tmp_path, values, message):
    np.save(tmp_path / "capture.npy", values)
    with pytest.raises(ValueError, match=message):
        debugviewer.extract_data(tmp_path / "capture.npy")
