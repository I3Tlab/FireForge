import logging

import numpy as np
import pytest

from fireforge.nodelib.engine import debug, io


pytestmark = pytest.mark.nodes


@pytest.mark.parametrize("function", [io.pass_input, io.pass_output])
def test_io_passes_objects_without_copying(function):
    value = np.arange(12).reshape(3, 4)
    assert function(value) is value
    assert function(None) is None


def test_reconstruction_inputs_preserves_order_and_optional_values():
    names = ["kspace", "reference_kspace", "noise", "phasecorr", "navigator",
             "sampling_mask", "reference_mask", "acquisition_headers", "reference_headers", "mrd_header"]
    values = {name: object() if index % 2 else None for index, name in enumerate(names)}
    actual = io.reconstruction_inputs(values)
    assert actual == tuple(values[name] for name in names)


def test_reconstruction_inputs_reports_missing_keys():
    with pytest.raises(KeyError, match="kspace"):
        io.reconstruction_inputs({})


def test_save_debug_value_writes_loadable_array(tmp_path):
    value = np.arange(12).reshape(3, 4)
    assert debug.save_debug_value(value, str(tmp_path), "node_output") is value
    np.testing.assert_array_equal(np.load(tmp_path / "node_output.npy"), value)


@pytest.mark.parametrize("value", [None, {"header": 1}, "reference", 7])
def test_debug_ignores_non_arrays_without_writing(tmp_path, value):
    assert debug.save_debug_value(value, str(tmp_path), "metadata") is value
    assert not (tmp_path / "metadata.npy").exists()


def test_debug_write_error_does_not_abort_reconstruction(tmp_path, caplog):
    value = np.ones((3, 4))
    with caplog.at_level(logging.WARNING):
        assert debug.save_debug_value(value, str(tmp_path / "missing"), "node") is value
    assert "Could not capture debug output node" in caplog.text


def test_debug_accepts_tensor_conversion_protocol(tmp_path):
    class Tensor:
        shape = (2, 3)

        def detach(self):
            return self

        def cpu(self):
            return self

        def numpy(self):
            return np.ones(self.shape, dtype=np.float32)

    value = Tensor()
    assert debug.save_debug_value(value, str(tmp_path), "tensor") is value
    np.testing.assert_array_equal(np.load(tmp_path / "tensor.npy"), np.ones((2, 3)))


def test_builtin_image_input_compiles_without_external_engine_and_preserves_objects():
    import ast
    from fireforge.graph.graph import Graph

    graph = Graph()
    graph.add("source", "input_img")
    node = graph.nodes["source"]
    image = np.ones((2, 3, 6, 8), dtype=np.complex64)
    values = {"image": image, "image_headers": [object()],
              "image_meta": [{"Custom": "preserved"}], "mrd_header": object()}
    compiled = node.compile({}, {name: "source_" + name for name in values})
    tree = ast.fix_missing_locations(ast.Module(body=compiled.imports + compiled.operation, type_ignores=[]))
    namespace = {"pipeline_inputs": values}
    exec(compile(tree, "<builtin input_img>", "exec"), namespace)
    for name, value in values.items():
        assert namespace["source_" + name] is value
    assert node.OPERATION.module == "fireforge.nodelib.engine.io"
