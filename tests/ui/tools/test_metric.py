from pathlib import Path
from unittest.mock import Mock

import dearpygui.dearpygui as dpg
import h5py
import numpy as np
import pytest

from fireforge.api.handlers import data as data_handler
from gui.engine.console import console
from gui.engine.tools.data import metric


pytestmark = pytest.mark.ui


@pytest.fixture
def manager(ui, ff, monkeypatch):
    monkeypatch.setattr(data_handler, "compute_metrics", Mock(return_value={
        "NMSE": 0.25, "PSNR (dB)": np.inf, "SSIM": 0.9,
    }))
    return ui


@pytest.fixture
def outputs(manager, ff):
    directory = Path(ff.constants.OUTPUT_DATA_PATH)
    for name, values in (("reference.h5", (0, 1)), ("target.h5", (0.25, 0.75))):
        with h5py.File(directory / name, "w") as output:
            for index, value in enumerate(values):
                output.create_dataset(f"dataset/image_{index}/data", data=np.full((1, 1, 6, 8), value))
    metric.open_metric()
    dpg.set_value("target_outfile_selector_metric", "target.h5")
    return manager


@pytest.fixture
def report(outputs):
    outputs.invoke(outputs.find("Compute Metrics", "metric_window"))
    return outputs


def test_empty_outputs_show_message_without_compute_button(manager):
    metric.open_metric()
    assert dpg.get_item_label("metric_window") == "RunMetric"
    assert "No Outfiles Detected ..." in manager.texts("metric_window")
    assert not manager.widgets("metric_window", "mvButton")


def test_selectors_list_only_output_h5_files(manager, ff):
    for name in ("b.H5", "a.h5", "notes.txt"):
        (Path(ff.constants.OUTPUT_DATA_PATH) / name).touch()
    metric.open_metric()
    for selector in ("reference_outfile_selector_metric", "target_outfile_selector_metric"):
        assert dpg.get_item_configuration(selector)["items"] == ["a.h5", "b.H5"]
        assert dpg.get_value(selector) == "a.h5"


def test_compute_uses_selected_files_and_builds_report_and_previews(report):
    reference, target = data_handler.compute_metrics.call_args.args
    assert reference.shape == target.shape == (2, 6, 8)
    np.testing.assert_array_equal(reference[:, 0, 0], [0, 1])
    np.testing.assert_array_equal(target[:, 0, 0], [0.25, 0.75])
    texts = report.texts("metric_results")
    assert "Comparison report" in texts
    assert {"NMSE", "PSNR (dB)", "SSIM", "0.25", "inf", "0.9"} <= set(texts)
    assert not {"MSE", "RMSE"} & set(texts)
    table, = report.widgets("metric_results", "mvTable")
    assert [dpg.get_item_label(column) for column in report.widgets(table, "mvTableColumn")] == [
        "Metric", "Value", "Best value"]
    images = report.widgets("metric_results", "mvImage")
    assert [dpg.get_item_alias(dpg.get_item_configuration(image)["texture_tag"]) for image in images] == [
        "metric_reference_texture", "metric_target_texture"]
    assert "Slice 1 / 2" in texts


def test_slice_slider_updates_both_previews_on_shared_scale(report):
    slider, = report.widgets("metric_results", "mvSliderInt")
    config = dpg.get_item_configuration(slider)
    assert (config["min_value"], config["max_value"]) == (1, 2)
    for index, expected in ((1, (0, 0.25)), (2, (1, 0.75)), (1, (0, 0.25))):
        dpg.set_value(slider, index)
        report.invoke(slider, index)
        assert dpg.get_value("metric_slice_text") == f"Slice {index} / 2"
        for texture, value in zip(("metric_reference_texture", "metric_target_texture"), expected):
            rgba = np.asarray(dpg.get_value(texture)).reshape(6, 8, 4)
            np.testing.assert_allclose(rgba[:, :, :3], value)
            np.testing.assert_array_equal(rgba[:, :, 3], 1)


def test_single_slice_shows_previews_without_slider(manager, ff):
    with h5py.File(Path(ff.constants.OUTPUT_DATA_PATH) / "single.h5", "w") as output:
        output.create_dataset("dataset/image_0/data", data=np.ones((1, 1, 6, 8)))
    metric.open_metric()
    manager.invoke(manager.find("Compute Metrics", "metric_window"))
    assert "Slice 1 / 1" in manager.texts("metric_results")
    assert len(manager.widgets("metric_results", "mvImage")) == 2
    assert not manager.widgets("metric_results", "mvSliderInt")


def test_recomputing_replaces_report_and_textures(report):
    previous = [dpg.get_alias_id(tag) for tag in ("metric_reference_texture", "metric_table_theme")]
    report.invoke(report.find("Compute Metrics", "metric_window"))
    assert all(not dpg.does_item_exist(item) for item in previous)
    assert report.texts("metric_results").count("Comparison report") == 1
    assert len(report.widgets("metric_results", "mvTable")) == 1
    assert len(report.widgets("metric_results", "mvImage")) == 2
    assert data_handler.compute_metrics.call_count == 2


@pytest.mark.parametrize("selector", ["reference_outfile_selector_metric", "target_outfile_selector_metric"])
def test_changing_selection_clears_report_and_releases_resources(report, selector):
    expanded_height = dpg.get_item_configuration("metric_window")["height"]
    selected = "target.h5" if dpg.get_value(selector) == "reference.h5" else "reference.h5"
    dpg.set_value(selector, selected)
    report.invoke(selector, selected)
    assert not report.widgets("metric_results")
    assert not dpg.does_item_exist("metric_texture_registry")
    assert not dpg.does_item_exist("metric_table_theme")
    assert dpg.get_item_configuration("metric_window")["height"] < expanded_height


@pytest.mark.parametrize("action", ["close", "reopen"])
def test_closing_or_reopening_releases_preview_resources(report, action):
    if action == "close":
        callback = dpg.get_item_configuration("metric_window")["on_close"]
        dpg.run_callbacks([(callback, "metric_window", None, None)])
        assert not dpg.does_item_exist("metric_window")
    else:
        metric.open_metric()
        assert not report.widgets("metric_results")
    assert not dpg.does_item_exist("metric_texture_registry")
    assert not dpg.does_item_exist("metric_table_theme")


def test_missing_selection_displays_error_without_computing(outputs):
    dpg.set_value("reference_outfile_selector_metric", "")
    outputs.invoke(outputs.find("Compute Metrics", "metric_window"))
    assert "Could not compute metrics: Select a reference and target output file." in outputs.texts("metric_results")
    data_handler.compute_metrics.assert_not_called()
    assert not outputs.widgets("metric_results", "mvImage")


@pytest.mark.parametrize("failure", ["missing", "invalid", "empty", "compute"])
def test_failed_run_removes_stale_report_and_allows_retry(report, ff, failure):
    with dpg.child_window(tag="console_content_window", parent=report.root):
        dpg.add_group(tag="console_content")
    path = Path(ff.constants.OUTPUT_DATA_PATH) / "bad.h5"
    if failure == "invalid":
        path.write_bytes(b"not an HDF5 file")
    elif failure == "empty":
        with h5py.File(path, "w"):
            pass
    if failure == "compute":
        data_handler.compute_metrics.side_effect = ValueError("Image shapes do not match.")
    else:
        dpg.set_value("target_outfile_selector_metric", path.name)
    run = report.find("Compute Metrics", "metric_window")
    report.invoke(run)
    message, = report.texts("metric_results")
    assert message.startswith("Could not compute metrics:")
    console.flush_console_messages()
    logged, = report.texts("console_content")
    assert f"ERR - {message}" in logged
    assert not report.widgets("metric_results", "mvTable")
    assert not report.widgets("metric_results", "mvImage")
    assert not dpg.does_item_exist("metric_texture_registry")
    assert not dpg.does_item_exist("metric_table_theme")
    data_handler.compute_metrics.side_effect = None
    dpg.set_value("target_outfile_selector_metric", "target.h5")
    report.invoke(run)
    assert "Comparison report" in report.texts("metric_results")
    assert len(report.widgets("metric_results", "mvImage")) == 2


@pytest.mark.parametrize("viewport_height", [900, 600])
def test_report_expansion_stays_inside_viewport(outputs, monkeypatch, viewport_height):
    monkeypatch.setattr(dpg, "get_viewport_client_height", lambda: viewport_height)
    dpg.set_item_pos("metric_window", (220, viewport_height - 180))
    for _ in range(2):
        outputs.invoke(outputs.find("Compute Metrics", "metric_window"))
        x, y = dpg.get_item_pos("metric_window")
        config = dpg.get_item_configuration("metric_window")
        assert x == 220
        assert y >= 20
        assert y + config["height"] <= viewport_height - 20
        assert not config["no_scrollbar"]
        assert "Comparison report" in outputs.texts("metric_results")
