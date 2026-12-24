import os

import numpy as np
import pytest

from fireforge.debugtool import Debugger
from fireforge.debugtool import utils


pytestmark = pytest.mark.core


@pytest.fixture
def captures(ff):
    root = ff.tmp / "debug" / "capture"
    root.mkdir()
    np.save(root / "acq_kspace.npy", np.ones((2, 1, 6, 8), dtype=np.complex64))
    np.save(root / "ifft_coil_img.npy", np.ones((2, 1, 6, 8), dtype=np.complex64))
    np.save(root / "rss_img.npy", np.ones((1, 6, 8), dtype=np.float32))
    return root


def test_debugger_reports_inputs_and_outputs_with_topological_order(recon, captures):
    debugger = Debugger(recon, "capture")
    records = debugger.inspect()
    input_record = next(record for record in records if record.nid == "ifft" and record.type == "input")
    assert input_record.shape == (2, 1, 6, 8)
    assert input_record.dtype == "complex64"
    assert input_record.path == str(captures / "acq_kspace.npy")
    output_record = next(record for record in records if record.nid == "rss" and record.type == "output")
    assert output_record.shape == (1, 6, 8)
    assert output_record.dtype == "float32"
    assert debugger.order == ["acq", "ifft", "rss", "out"]


def test_missing_and_corrupt_captures_are_reported_as_unavailable(recon, captures):
    (captures / "rss_img.npy").write_bytes(b"not a numpy file")
    debugger = Debugger(recon, "capture")
    assert not debugger.record("rss", "img", "output", "rss_img").is_available
    record = debugger.record("acq", "noise", "output", "acq_noise")
    assert not record.is_available
    assert debugger.describe(record) == "not captured"


def test_debugger_does_not_load_pickled_objects(recon, captures):
    np.save(captures / "acq_noise.npy", np.array([{"unsafe": "object"}], dtype=object))
    record = Debugger(recon, "capture").record("acq", "noise", "output", "acq_noise")
    assert not record.is_available


def test_rendered_trace_contains_node_names_shapes_and_missing_values(recon, captures, capsys):
    debugger = Debugger(recon, "capture")
    text = debugger.render()
    assert "Data shape trace: capture" in text
    assert "[ifft2c]" in text
    assert "2 x 1 x 6 x 8" in text
    assert "not captured" in text
    rendered = debugger.render_dict()
    assert list(rendered) == ["acq", "ifft", "rss", "out"]
    assert rendered["rss"]["index"] == 3
    debugger.display()
    assert capsys.readouterr().out.strip() == text


def test_debug_file_listing_is_recursive_sorted_and_filtered(captures):
    (captures / "nested").mkdir()
    np.save(captures / "nested" / "other.npy", np.zeros(2))
    (captures / "ignore.txt").write_text("ignored")
    assert utils.get_debug_files(str(captures)) == sorted(str(captures / name) for name in (
        "acq_kspace.npy", "ifft_coil_img.npy", "rss_img.npy", "nested/other.npy"))


def test_missing_debug_directory_is_reported(tmp_path):
    with pytest.raises(FileNotFoundError, match="Debug path not found"):
        utils.get_debug_files(str(tmp_path / "missing"))


def test_debug_folder_listing_and_removal(ff, captures):
    (ff.tmp / "debug" / "other").mkdir()
    assert utils.get_debug_folders() == ["capture", "other"]
    utils.remove_debug_folder("capture")
    assert not captures.exists()
    assert utils.get_debug_folders() == ["other"]


@pytest.mark.parametrize("name", [
    "", ".", "..", "../outside",
    pytest.param("..\\outside", marks=pytest.mark.skipif(
        os.name != "nt", reason="Backslash path traversal requires Windows")),
])
def test_debug_removal_rejects_root_and_escape_paths(ff, name):
    with pytest.raises(ValueError, match="escapes debug root"):
        utils.remove_debug_folder(name)
    assert (ff.tmp / "debug").is_dir()


@pytest.mark.parametrize("value", [
    np.arange(12, dtype=np.float32).reshape(3, 4),
    np.array([1 + 2j, 3 - 4j], dtype=np.complex64),
    np.array(7, dtype=np.int16),
])
def test_load_returns_original_numpy_shape_dtype_and_values(recon, captures, value):
    np.save(captures / "rss_img.npy", value)
    result = Debugger(recon, "capture").load("rss", "img")
    assert isinstance(result, np.ndarray)
    assert result.shape == value.shape
    assert result.dtype == value.dtype
    np.testing.assert_array_equal(result, value)


def test_load_uses_existing_recursive_variable_index(recon, captures):
    nested = captures / "nested"
    nested.mkdir()
    (captures / "rss_img.npy").rename(nested / "rss_img.npy")
    debugger = Debugger(recon, "capture")
    assert debugger.file_variables["rss_img"] == str(nested / "rss_img.npy")
    np.testing.assert_array_equal(debugger.load("rss", "img"), np.ones((1, 6, 8), dtype=np.float32))
    with pytest.raises(KeyError, match="acq_noise"):
        debugger.load("acq", "noise")


def test_load_propagates_numpy_errors_and_rejects_pickles(recon, captures):
    path = captures / "rss_img.npy"
    path.write_bytes(b"not a numpy file")
    debugger = Debugger(recon, "capture")
    with pytest.raises(ValueError):
        debugger.load("rss", "img")
    np.save(path, np.array([{"object": "data"}], dtype=object))
    with pytest.raises(ValueError, match="allow_pickle=False"):
        debugger.load("rss", "img")


def test_debugtool_import_and_loading_work_without_gui(tmp_path):
    import subprocess
    import sys
    script = """
import importlib.abc
import sys
from pathlib import Path
from types import SimpleNamespace

class BlockGui(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'dearpygui' or fullname.startswith(('dearpygui.', 'gui')):
            raise ImportError('GUI must not be imported by the debugger: ' + fullname)

sys.meta_path.insert(0, BlockGui())
import numpy as np
from fireforge import constants
from fireforge.debugtool import Debugger, get_debug_files
constants.DEBUG_DIR = sys.argv[1]
root = Path(constants.DEBUG_DIR) / 'capture'
root.mkdir()
np.save(root / 'node_img.npy', np.array([1 + 2j], dtype=np.complex64))
graph = SimpleNamespace(nodes={'node': SimpleNamespace(NAME='test', INPUTS={}, OUTPUTS={'img': None})},
                        connections=[], graph=['node'], generate_graph=lambda: None)
debugger = Debugger(graph, 'capture')
np.testing.assert_array_equal(debugger.load('node', 'img'), np.array([1 + 2j], dtype=np.complex64))
assert debugger.inspect()[0].is_available
assert 'test' in debugger.render()
assert len(get_debug_files(str(root))) == 1
"""
    subprocess.run([sys.executable, "-c", script, str(tmp_path)], check=True,
                   capture_output=True, text=True)
