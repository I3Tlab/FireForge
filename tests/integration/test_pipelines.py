import ismrmrd
import numpy as np
import pytest

from fireforge.graph.compiler.compiler import GraphCompiler
from fireforge.graph.graph import Graph
from fireforge.runtime.volume.images import format_images
from fireforge.state import state
from fireforge.subgraph.compiler import SubGraphCompiler


pytestmark = pytest.mark.integration


def reference_rss(kspace):
    coils = np.fft.fftshift(np.fft.ifft2(np.fft.ifftshift(kspace, axes=(-2, -1)),
                                       axes=(-2, -1), norm="ortho"), axes=(-2, -1))
    return np.sqrt(np.sum(np.abs(coils) ** 2, axis=0))


def formatted_pixels(data, bits=12):
    return np.around(data * ((2 ** bits - 1) / data.max())).astype(np.int16)


@pytest.mark.parametrize("debug", [False, "named_capture"])
def test_compiled_pipeline_receives_real_acquisitions_and_sends_mrd_images(
        recon, ff, load_pipeline, cartesian_measurement, connection, mrd_header, debug):
    state.set_project_name("end_to_end")
    compiler = GraphCompiler(recon)
    compiler.compile(debug=debug)
    pipeline = load_pipeline(compiler.output_path)
    assert pipeline.debugname == (debug or "")
    data, acquisitions = cartesian_measurement
    stream = connection([*acquisitions, None])
    pipeline.process(stream, "test config", mrd_header())
    actual = np.stack([image.data[0, 0] for image in stream.images])
    np.testing.assert_allclose(actual, formatted_pixels(reference_rss(data)), atol=1)
    assert [image.slice for image in stream.images] == [0, 1]
    assert [image.image_index for image in stream.images] == [1, 2]
    if debug:
        captures = list((ff.tmp / "debug").rglob("*.npy"))
        np.testing.assert_allclose(np.load(next(path for path in captures if path.stem == "rss_img")),
                                   reference_rss(data), rtol=2e-6, atol=1e-6)


def test_empty_measurement_sends_no_images(recon, load_pipeline, connection, mrd_header, caplog):
    state.set_project_name("empty_measurement")
    compiler = GraphCompiler(recon)
    compiler.compile()
    stream = connection([None])
    with caplog.at_level("WARNING"):
        load_pipeline(compiler.output_path).process(stream, "", mrd_header())
    assert stream.images == []
    assert "No imaging acquisitions" in caplog.text


def test_compiled_subgraph_embedded_in_real_reconstruction(
        subgraph, ff, load_pipeline, cartesian_measurement, connection, mrd_header):
    state.set_project_name("nested_reconstruction")
    SubGraphCompiler(subgraph).compile("NestedReconstruction")
    graph = Graph()
    for nid, kind in (("acq", "input_recon"), ("nested", "nested_reconstruction"), ("out", "output_img")):
        graph.add(nid, kind)
    graph.connect("acq", "kspace", "nested", "kspace")
    graph.connect("nested", "img", "out", "img")
    state.set_project_name("outer_pipeline")
    compiler = GraphCompiler(graph)
    compiler.compile()
    data, acquisitions = cartesian_measurement
    stream = connection([*acquisitions, None])
    load_pipeline(compiler.output_path).process(stream, "", mrd_header())
    actual = np.stack([image.data[0, 0] for image in stream.images])
    np.testing.assert_allclose(actual, formatted_pixels(reference_rss(data)), atol=1)


@pytest.mark.parametrize("bits", [8, 12, 15])
def test_image_formatter_respects_bits_and_metadata(acquisition, mrd_header, bits):
    data = np.arange(2 * 6 * 8, dtype=np.float32).reshape(2, 6, 8)
    header = mrd_header(bits=bits)
    images = format_images(data, [acquisition(z=0), acquisition(z=1)], header)
    actual = np.stack([image.data[0, 0] for image in images])
    np.testing.assert_array_equal(actual, formatted_pixels(data, bits))
    assert tuple(images[0].field_of_view) == (220, 200, 5)
    metadata = ismrmrd.Meta.deserialize(images[0].attribute_string)
    assert metadata["DataRole"] == "Image"
    assert metadata["ImageProcessingHistory"] == ["FIRE", "PYTHON"]


def test_image_formatter_center_crops_to_reconstruction_matrix(acquisition, mrd_header):
    value = np.arange(2 * 8 * 10, dtype=np.float32).reshape(2, 8, 10)
    images = format_images(value, [acquisition()], mrd_header(nx=10, ny=8, recon_x=6, recon_y=4))
    actual = np.stack([image.data[0, 0] for image in images])
    np.testing.assert_array_equal(actual, formatted_pixels(value[:, 2:6, 2:8]))


def test_image_formatter_handles_complex_single_slice_and_zero_data(acquisition, mrd_header):
    value = np.full((6, 8), 3 + 4j, dtype=np.complex64)
    image = format_images(value, [acquisition()], mrd_header(nz=1))[0]
    np.testing.assert_array_equal(image.data, 4095)
    image = format_images(np.zeros((6, 8)), [acquisition()], mrd_header(nz=1))[0]
    np.testing.assert_array_equal(image.data, 0)


@pytest.mark.parametrize("shape", [(6,), (2, 3, 6, 8)])
def test_image_formatter_rejects_non_image_output(acquisition, mrd_header, shape):
    with pytest.raises(ValueError, match="expects graph output"):
        format_images(np.ones(shape), [acquisition()], mrd_header())


def test_image_formatters_reject_nan(acquisition, mrd_header):
    from fireforge.runtime.volume.images3d import format_images_3d

    data = np.ones((2, 6, 8))
    data[0, 0, 0] = np.nan
    for formatter in (format_images, format_images_3d):
        with pytest.raises(ValueError, match="NaN"):
            formatter(data, [acquisition()], mrd_header())
