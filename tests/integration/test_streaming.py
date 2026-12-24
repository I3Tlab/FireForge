import ismrmrd
import numpy as np
import pytest

from fireforge.graph.compiler.compiler import GraphCompiler
from fireforge.runtime.sbs import assembly, classification, images
from fireforge.state import state


pytestmark = pytest.mark.integration


def test_slice_classifier_yields_at_last_line_before_stream_ends(acquisition):
    first = acquisition(y=0, z=7)
    last = acquisition(y=1, z=7, flags=(ismrmrd.ACQ_LAST_IN_SLICE,))

    def source():
        yield first
        yield last
        pytest.fail("stream was consumed beyond a completed slice")

    stream = classification.classify_slices(source())
    result = next(stream)
    assert result["imaging"] == [first, last]
    stream.close()


def test_interleaved_slices_and_noise_are_kept_separate(acquisition):
    noise = acquisition(flags=(ismrmrd.ACQ_IS_NOISE_MEASUREMENT,))
    a = acquisition(z=1, y=0)
    b = acquisition(z=2, y=0)
    b_last = acquisition(z=2, y=1, flags=(ismrmrd.ACQ_LAST_IN_SLICE,))
    a_last = acquisition(z=1, y=1, flags=(ismrmrd.ACQ_LAST_IN_SLICE,))
    groups = list(classification.classify_slices([noise, a, b, b_last, a_last, None]))
    assert [group["imaging"] for group in groups] == [[b, b_last], [a, a_last]]
    assert all(group["noise"] == [noise] for group in groups)


def test_unfinished_slice_is_flushed_and_auxiliary_only_group_is_ignored(acquisition, caplog):
    imaging = acquisition(z=1)
    reference = acquisition(z=2, flags=(ismrmrd.ACQ_IS_PARALLEL_CALIBRATION,))
    with caplog.at_level("WARNING"):
        groups = list(classification.classify_slices([imaging, reference, None]))
    assert [group["imaging"] for group in groups] == [[imaging]]
    assert "without ACQ_LAST_IN_SLICE" in caplog.text
    assert "no imaging acquisitions" in caplog.text


@pytest.mark.parametrize("field", ["average", "contrast", "phase", "repetition", "set"])
def test_streaming_groups_separate_measurement_counters(acquisition, field):
    first = acquisition(y=0)
    second = acquisition(y=0, **{field: 1})
    first_last = acquisition(y=1, flags=(ismrmrd.ACQ_LAST_IN_SLICE,))
    second_last = acquisition(y=1, flags=(ismrmrd.ACQ_LAST_IN_SLICE,), **{field: 1})
    groups = list(classification.classify_slices([first, second, first_last, second_last]))
    assert [group["imaging"] for group in groups] == [[first, first_last], [second, second_last]]


@pytest.mark.parametrize("unsupported", ["encoding", "partition"])
def test_streaming_rejects_other_encoding_spaces_and_3d_partitions(acquisition, unsupported):
    item = acquisition()
    if unsupported == "encoding":
        item.encoding_space_ref = 1
    else:
        item.idx.kspace_encode_step_2 = 1
    with pytest.raises(ValueError, match="SBS runtime supports"):
        list(classification.classify_slices([item]))


def test_streaming_assembly_does_not_allocate_up_to_physical_slice(acquisition, mrd_header):
    item = acquisition(z=50, value=2)
    streams = classification.empty_streams()
    streams["imaging"] = [item]
    result = assembly.assemble_pipeline_inputs(streams, mrd_header(nz=1))
    assert result["kspace"].shape == (2, 1, 6, 8)
    assert result["acquisition_headers"][0].idx.slice == 50
    assert item.idx.slice == 50
    np.testing.assert_array_equal(result["kspace"][:, 0, 0], 2)


def test_streaming_assembly_rejects_empty_mixed_and_volume_data(acquisition, mrd_header):
    streams = classification.empty_streams()
    with pytest.raises(ValueError, match="requires imaging"):
        assembly.assemble_pipeline_inputs(streams, mrd_header(nz=1))
    streams["imaging"] = [acquisition(z=1), acquisition(z=2)]
    with pytest.raises(ValueError, match="one 2D slice"):
        assembly.assemble_pipeline_inputs(streams, mrd_header(nz=1))
    with pytest.raises(ValueError, match="2D encoding"):
        assembly.assemble_pipeline_inputs(streams, mrd_header(nz=2))


def test_streaming_image_preserves_physical_slice_index(acquisition, mrd_header):
    item = acquisition(z=17)
    result = images.format_images(np.ones((1, 6, 8)), [item], mrd_header(nz=1))
    assert len(result) == 1
    assert result[0].slice == 17
    np.testing.assert_array_equal(result[0].position, item.position)


@pytest.mark.parametrize("shape", [(6,), (2, 6, 8), (2, 1, 6, 8)])
def test_streaming_formatter_requires_single_image(acquisition, mrd_header, shape):
    with pytest.raises(ValueError, match="expects one image"):
        images.format_images(np.ones(shape), [acquisition()], mrd_header(nz=1))


def test_compiled_streaming_template_emits_images_for_each_completed_slice(
        recon, load_pipeline, acquisition, connection, mrd_header, complex_array):
    state.set_project_name("streaming_reconstruction")
    compiler = GraphCompiler(recon, template_file="template_2d_slice.py")
    compiler.compile(debug="streaming_capture")
    values = complex_array((2, 2, 6, 8))
    items = []
    for z in (0, 1):
        for y in range(6):
            item = acquisition(y=y, z=z, flags=(ismrmrd.ACQ_LAST_IN_SLICE,) if y == 5 else ())
            item.data[:] = values[:, z, y]
            items.append(item)
    stream = connection([*items, None])
    load_pipeline(compiler.output_path).process(stream, "", mrd_header(nz=1))
    assert [image.slice for image in stream.images] == [0, 1]
    assert [image.image_index for image in stream.images] == [1, 2]
    for z, image in enumerate(stream.images):
        coil_images = np.fft.fftshift(np.fft.ifft2(np.fft.ifftshift(values[:, z], axes=(-2, -1)),
                                                 norm="ortho"), axes=(-2, -1))
        expected = np.sqrt(np.sum(np.abs(coil_images) ** 2, axis=0))
        expected = np.around(expected * (4095 / expected.max())).astype(np.int16)
        np.testing.assert_allclose(image.data[0, 0], expected, atol=1)
