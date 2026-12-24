import os
from pathlib import Path
from unittest.mock import Mock

import h5py
import numpy as np
import pytest

from fireforge.api import transport
from fireforge.data.metrics import get_data
from gui import constants
from gui.engine.tools.data import simuviewer
from gui.filesystem import organizer


pytestmark = pytest.mark.core


@pytest.mark.parametrize("shape", [(4, 5), (2, 4, 5), (2, 2, 4, 5), (1, 1, 4, 5)])
@pytest.mark.parametrize("layout", ["images/image_0/data", "images/data"])
def test_gui_preview_and_backend_metrics_preserve_image_values(connection, ff, monkeypatch, shape, layout):
    path = ff.tmp / "output" / "images.h5"
    values = np.arange(np.prod(shape)).reshape(shape).astype(np.complex64) * (1 + 2j)
    with h5py.File(path, "w") as output:
        output.create_dataset(layout, data=values)
    send = transport.sender
    def metadata(operation, arguments):
        assert operation == "file.stat", "Preview image bytes must remain local"
        return send(operation, arguments)
    monkeypatch.setattr(transport, "sender", metadata)
    expected = np.abs(values).reshape(-1, 4, 5)
    np.testing.assert_array_equal(np.stack(simuviewer.extract_data("images.h5")), expected)
    np.testing.assert_array_equal(get_data(path), expected)


def test_image_groups_are_loaded_in_numeric_order(connection, ff):
    path = ff.tmp / "output" / "ordered.h5"
    with h5py.File(path, "w") as output:
        output.create_dataset("images/image_10/data", data=np.full((4, 5), 10))
        output.create_dataset("images/image_2/data", data=np.full((4, 5), 2))
    assert [array[0, 0] for array in simuviewer.extract_data("ordered.h5")] == [2, 10]
    np.testing.assert_array_equal(get_data(path)[:, 0, 0], [2, 10])


@pytest.mark.parametrize("layout", ["empty", "no-images", "scalar"])
def test_empty_and_scalar_files_keep_preview_and_metrics_contracts(connection, ff, layout):
    path = ff.tmp / "output" / "empty.h5"
    with h5py.File(path, "w") as output:
        if layout == "no-images":
            output.create_group("images")
        elif layout == "scalar":
            output.create_dataset("images/data", data=1)
    if layout == "scalar":
        with pytest.raises(ValueError, match="scalar dataspace"):
            simuviewer.extract_data(path.name)
        with pytest.raises(ValueError, match="scalar dataspace"):
            get_data(path)
    else:
        assert simuviewer.extract_data(path.name) == []
        with pytest.raises(ValueError, match="No image data found"):
            get_data(path)


def test_missing_backend_image_file_remains_an_error(tmp_path):
    with pytest.raises(ValueError, match="No image data found"):
        get_data(tmp_path / "missing.h5")


@pytest.mark.parametrize("kind, name", [("graph", "GRAPH_ORGANIZER_CONFIG"),
                                       ("subgraph", "SUBGRAPH_ORGANIZER_CONFIG"),
                                       ("compiled_subgraph", "COMPILED_SUBGRAPH_ORGANIZER_CONFIG")])
def test_organizer_uses_constant_paths_and_keeps_preferences_local(tmp_path, monkeypatch, kind, name):
    path = os.path.join(str(tmp_path), kind + "_organizer.json")
    monkeypatch.setattr(constants, name, path)
    monkeypatch.setattr(transport, "sender", Mock(side_effect=AssertionError("Preferences must stay local")))
    assert organizer.config_path(kind) == path
    assert organizer.read_config(kind) == {"sections": [], "assignments": {}}
    organizer.add_section(kind, "First")
    organizer.set_category(kind, "example", "First")
    organizer.rename_section(kind, "First", "Renamed")
    organizer.rename_item(kind, "example", "other")
    assert organizer.read_config(kind) == {"sections": ["Renamed"], "assignments": {"other": "Renamed"}}
    organizer.remove_item(kind, "other")
    organizer.delete_section(kind, "Renamed")
    assert organizer.read_config(kind) == {"sections": [], "assignments": {}}
    assert Path(path).is_file()


def test_organizer_failed_save_preserves_preferences_and_removes_temporary_file(tmp_path, monkeypatch):
    path = tmp_path / "graph_organizer.json"
    monkeypatch.setattr(constants, "GRAPH_ORGANIZER_CONFIG", str(path))
    organizer.add_section("graph", "Original")
    before = path.read_bytes()
    def fail(*args):
        raise OSError("disk full")
    monkeypatch.setattr(organizer.os, "replace", fail)
    with pytest.raises(OSError, match="disk full"):
        organizer.add_section("graph", "Replacement")
    assert path.read_bytes() == before
    assert not list(tmp_path.glob("*.tmp"))
    with pytest.raises(ValueError, match="Unknown organizer"):
        organizer.read_config("unknown")


def test_newest_run_in_a_file_is_used(connection, ff):
    path = ff.tmp / "output" / "runs.h5"
    with h5py.File(path, "w") as output:
        for second, value in (("09", 1), ("10", 2)):
            output.create_dataset(f"2026-01-01 00:00:{second}/image_0/data", data=np.full((4, 5), value))
    assert simuviewer.extract_data("runs.h5")[0].max() == 2
    assert get_data(path).max() == 2
