import ismrmrd
import numpy as np
import pytest

from fireforge.runtime.volume import assembly, classification


pytestmark = pytest.mark.integration


@pytest.mark.parametrize("flag, expected", [
    (None, ("imaging",)), (ismrmrd.ACQ_IS_NOISE_MEASUREMENT, ("noise",)),
    (ismrmrd.ACQ_IS_PHASECORR_DATA, ("phasecorr",)),
    (ismrmrd.ACQ_IS_NAVIGATION_DATA, ("navigator",)),
    (ismrmrd.ACQ_IS_PARALLEL_CALIBRATION, ("reference",)),
    (ismrmrd.ACQ_IS_PARALLEL_CALIBRATION_AND_IMAGING, ("imaging", "reference")),
])
def test_classify_real_acquisition_flags(acquisition, flag, expected):
    item = acquisition(flags=() if flag is None else (flag,))
    streams = classification.classify_acquisitions([item, None])
    assert {name for name, values in streams.items() if values} == set(expected)
    assert all(values == [item] for values in streams.values() if values)


def test_classification_stops_on_sentinel_and_ignores_unsupported_types(acquisition):
    first, ignored = acquisition(), acquisition(y=1)
    streams = classification.classify_acquisitions([object(), "config", first, None, ignored])
    assert streams["imaging"] == [first]


def test_noise_flag_takes_precedence_over_calibration(acquisition):
    item = acquisition(flags=(ismrmrd.ACQ_IS_NOISE_MEASUREMENT, ismrmrd.ACQ_IS_PARALLEL_CALIBRATION))
    streams = classification.classify_acquisitions([item])
    assert streams["noise"] == [item]
    assert streams["reference"] == []


@pytest.mark.parametrize("z, partition, expected", [(0, 0, 0), (2, 4, 2), (0, 3, 3)])
def test_spatial_index_prefers_slice_and_falls_back_to_partition(acquisition, z, partition, expected):
    item = acquisition(y=5, z=z, kspace_encode_step_2=partition)
    assert classification.spatial_index(item) == (expected, 5)


def test_matrix_shape_expands_header_dimensions_to_fit_acquisitions(acquisition, mrd_header):
    items = [acquisition(y=8, z=3, coils=4, samples=10)]
    assert assembly.matrix_shape(items, mrd_header(nx=8, ny=6, nz=2)) == (4, 4, 9, 10)


def test_cartesian_assembly_preserves_data_and_mask(cartesian_measurement):
    data, acquisitions = cartesian_measurement
    actual, mask = assembly.assemble_cartesian(acquisitions, data.shape, data.dtype)
    np.testing.assert_array_equal(actual, data)
    assert mask.shape == data.shape[1:]
    assert mask.dtype == np.bool_
    assert mask.all()


def test_all_zero_placeholder_lines_are_unsampled(acquisition, caplog):
    items = [acquisition(y=0, value=0), acquisition(y=2, value=2)]
    with caplog.at_level("WARNING"):
        data, mask = assembly.assemble_cartesian(items, (2, 1, 6, 8), np.complex64)
    assert not mask[0, 0].any()
    assert mask[0, 2].all()
    assert "all-zero acquisitions as unsampled" in caplog.text
    np.testing.assert_array_equal(data[:, 0, 2], 2)


@pytest.mark.parametrize("center, offset", [(2, 2), (0, 2), (1, 3)])
def test_partial_echo_is_centered_and_whole_line_masked(acquisition, center, offset):
    item = acquisition(samples=4, center=center, value=3 + 2j)
    data, mask = assembly.assemble_cartesian([item], (2, 1, 3, 8), np.complex64)
    np.testing.assert_array_equal(data[:, 0, 0, offset:offset + 4], item.data)
    assert np.count_nonzero(data) == 8
    assert mask[0, 0].all()


def test_echo_that_does_not_fit_is_rejected(acquisition):
    with pytest.raises(ValueError, match="does not fit"):
        assembly.assemble_cartesian([acquisition(samples=8, center=7)], (2, 1, 6, 8), np.complex64)


def test_overlapping_acquisitions_are_rejected(acquisition):
    with pytest.raises(ValueError, match="Overlapping acquisitions"):
        assembly.assemble_cartesian([acquisition(), acquisition()], (2, 1, 6, 8), np.complex64)


@pytest.mark.parametrize("field", ["average", "contrast", "phase", "repetition", "set", "user"])
def test_mixed_measurement_groups_are_rejected(acquisition, field):
    first, second = acquisition(), acquisition(y=1)
    if field == "user":
        second.idx.user[0] = 1
    else:
        setattr(second.idx, field, 1)
    with pytest.raises(ValueError, match="one measurement group"):
        assembly.assemble_cartesian([first, second], (2, 1, 6, 8), np.complex64)


def test_mixed_encoding_spaces_are_rejected(acquisition):
    first, second = acquisition(), acquisition(y=1)
    second.encoding_space_ref = 1
    with pytest.raises(ValueError, match="one measurement group"):
        assembly.assemble_cartesian([first, second], (2, 1, 6, 8), np.complex64)


def test_out_of_range_acquisition_is_skipped_with_warning(acquisition, caplog):
    with caplog.at_level("WARNING"):
        data, mask = assembly.assemble_cartesian([acquisition(y=9)], (2, 1, 6, 8), np.complex64)
    assert not data.any()
    assert not mask.any()
    assert "out-of-range acquisition" in caplog.text


def test_noise_assembly_pads_coils_and_concatenates_samples(acquisition):
    first = acquisition(coils=1, samples=3, value=1)
    second = acquisition(coils=2, samples=4, value=2)
    noise = assembly.assemble_noise([first, second], 2, np.complex64)
    np.testing.assert_array_equal(noise, [[1, 1, 1, 2, 2, 2, 2], [0, 0, 0, 2, 2, 2, 2]])
    assert assembly.assemble_noise([], 2, np.complex64) is None


def test_auxiliary_data_copies_samples(acquisition):
    item = acquisition(value=3)
    result = assembly.auxiliary_data([item])
    assert len(result["headers"]) == 1
    np.testing.assert_array_equal(result["samples"][0], item.data)
    item.data[:] = 7
    np.testing.assert_array_equal(result["samples"][0], 3)
    assert assembly.auxiliary_data([]) is None


@pytest.mark.parametrize("mode, merged", [("embedded", True), ("separate", False), (None, False)])
def test_embedded_calibration_merges_only_missing_imaging_lines(acquisition, mrd_header, mode, merged):
    imaging = [acquisition(y=0)]
    duplicate, additional = acquisition(y=0), acquisition(y=1)
    result = assembly.embedded_calibration_lines(imaging, [duplicate, additional], mrd_header(calibration=mode))
    assert result == ([additional] if merged else [])


def test_full_pipeline_inputs_expose_optional_streams(acquisition, mrd_header):
    streams = {"imaging": [acquisition(y=0)], "reference": [acquisition(y=1)],
               "noise": [acquisition(samples=4)], "phasecorr": [acquisition()], "navigator": [acquisition()]}
    header = mrd_header(calibration="embedded")
    inputs = assembly.assemble_pipeline_inputs(streams, header)
    assert inputs["kspace"].shape == (2, 2, 6, 8)
    assert inputs["sampling_mask"][0, :2].all()
    assert inputs["reference_mask"][0, 1].all()
    assert inputs["noise"].shape == (2, 4)
    assert len(inputs["acquisition_headers"]) == 2
    assert len(inputs["reference_headers"]) == 1
    assert inputs["mrd_header"] is header
    assert inputs["phasecorr"] is not None
    assert inputs["navigator"] is not None


def test_header_centre_line_moves_to_the_middle(acquisition, mrd_header):
    header = mrd_header(ny=8)
    header.encoding[0].encodingLimits.kspace_encoding_step_1 = ismrmrd.xsd.limitType(minimum=0, maximum=5, center=2)
    streams = classification.classify_acquisitions([acquisition(y=2, value=5)])
    inputs = assembly.assemble_pipeline_inputs(streams, header)
    assert inputs["kspace"][0, 0, 4, 0] == 5
    assert np.flatnonzero(inputs["sampling_mask"][0, :, 0]).tolist() == [4]


def classify_sbs(items):
    from fireforge.runtime.sbs.classification import classify_slices
    return next(classify_slices(items))


@pytest.mark.parametrize("classify", [classification.classify_acquisitions, classify_sbs])
def test_dummy_lines_are_skipped_and_reversed_lines_rejected(acquisition, classify):
    line = acquisition()
    dummy = acquisition(y=1, flags=(ismrmrd.ACQ_IS_DUMMYSCAN_DATA,))
    phasecorr = acquisition(flags=(ismrmrd.ACQ_IS_REVERSE, ismrmrd.ACQ_IS_PHASECORR_DATA))
    streams = classify([dummy, phasecorr, line])
    assert streams["imaging"] == [line]
    assert streams["phasecorr"] == [phasecorr]
    with pytest.raises(ValueError, match="Reversed readouts"):
        classify([acquisition(flags=(ismrmrd.ACQ_IS_REVERSE,))])
