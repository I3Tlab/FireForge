import numpy as np
import pytest

from fireforge.graph.compiler.compiler import GraphCompiler
from fireforge.graph.graph import Graph
from fireforge.runtime.volume import images3d
from fireforge.state import state


pytestmark = pytest.mark.integration


def test_3d_single_slab_check_rejects_multiple_slabs(acquisition, mrd_header):
    with pytest.raises(ValueError, match="single slab"):
        images3d.check_single_slab([acquisition(z=0), acquisition(z=1)], mrd_header(nz=2))


def test_3d_single_partition_header_warns(acquisition, mrd_header, caplog):
    with caplog.at_level("WARNING"):
        images3d.check_single_slab([acquisition()], mrd_header(nz=1))
    assert "looks like 2D data" in caplog.text


def test_3d_formatting_crops_all_axes_and_sets_partition_geometry(acquisition, mrd_header):
    data = np.arange(6 * 8 * 10, dtype=np.float32).reshape(6, 8, 10)
    header = mrd_header(nx=10, ny=8, nz=6, recon_x=6, recon_y=4)
    header.encoding[0].reconSpace.matrixSize.z = 4
    header.encoding[0].reconSpace.fieldOfView_mm.z = 20
    reference = acquisition(z=0)
    reference.position = (10, 20, 30)
    result = images3d.format_images_3d(data, [reference], header)
    cropped = data[1:5, 2:6, 2:8]
    expected = np.around(cropped * (4095 / cropped.max())).astype(np.int16)
    np.testing.assert_array_equal(np.stack([image.data[0, 0] for image in result]), expected)
    np.testing.assert_allclose([image.position[2] for image in result], [40, 35, 30, 25])
    assert all(tuple(image.field_of_view) == (220, 200, 5) for image in result)


@pytest.mark.parametrize("shape", [(6, 8), (2, 3, 6, 8)])
def test_3d_formatter_rejects_non_volume_output(acquisition, mrd_header, shape):
    with pytest.raises(ValueError, match="expects graph output"):
        images3d.format_images_3d(np.ones(shape), [acquisition()], mrd_header())


def test_compiled_3d_template_reconstructs_partition_encoded_data(
        acquisition, mrd_header, connection, complex_array, load_pipeline):
    graph = Graph()
    for nid, kind in (("acq", "input_recon"), ("ifft", "ifft3c"), ("rss", "rss"), ("out", "output_img")):
        graph.add(nid, kind)
    graph.connect("acq", "kspace", "ifft", "kspace")
    graph.connect("ifft", "coil_img", "rss", "coil_img")
    graph.connect("rss", "img", "out", "img")
    state.set_project_name("volume_reconstruction")
    compiler = GraphCompiler(graph, template_file="template_3d_volume.py")
    compiler.compile()
    data = complex_array((2, 3, 6, 8))
    items = []
    for partition in range(3):
        for y in range(6):
            item = acquisition(y=y, z=0, kspace_encode_step_2=partition)
            item.data[:] = data[:, partition, y]
            items.append(item)
    stream = connection([*items, None])
    load_pipeline(compiler.output_path).process(stream, "", mrd_header(nz=3))
    coils = np.fft.fftshift(np.fft.ifftn(np.fft.ifftshift(data, axes=(-3, -2, -1)),
                                       axes=(-3, -2, -1), norm="ortho"), axes=(-3, -2, -1))
    expected = np.sqrt(np.sum(np.abs(coils) ** 2, axis=0))
    expected = np.around(expected * (4095 / expected.max())).astype(np.int16)
    actual = np.stack([image.data[0, 0] for image in stream.images])
    np.testing.assert_allclose(actual, expected, atol=1)
