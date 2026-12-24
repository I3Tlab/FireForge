import numpy as np
import pytest

from fireforge.nodelib.engine import kspace_processing as engine


pytestmark = pytest.mark.nodes


@pytest.mark.parametrize("ny, lines", [(5, 1), (5, 4), (8, 3), (8, 4), (6, 6), (7, 100)])
def test_acs_extract_contains_centered_dc(ny, lines):
    value = np.arange(2 * ny * 9).reshape(2, ny, 9)
    count = min(lines, ny)
    start = ny // 2 - count // 2
    actual = engine.acs_extract(value, acs_lines=lines)
    np.testing.assert_array_equal(actual, value[..., start:start + count, :])


@pytest.mark.parametrize("lines", [0, -1])
def test_acs_extract_rejects_nonpositive_size(lines):
    with pytest.raises(ValueError, match="positive"):
        engine.acs_extract(np.ones((2, 5, 7)), lines)


@pytest.mark.parametrize("shape, pad_x, pad_y", [
    ((2, 5, 7), 0, 0), ((2, 5, 7), 1, 0), ((2, 5, 7), 2, 3),
    ((3, 2, 6, 8), 0, 1), ((3, 2, 6, 8), 1, 1), ((3, 2, 6, 8), 5, 4),
])
def test_zero_fill_preserves_samples_and_dc_alignment(shape, pad_x, pad_y, complex_array):
    value = complex_array(shape)
    original = value.copy()
    actual = engine.zero_fill(value, pad_x, pad_y)
    ny, nx = shape[-2:]
    y0 = (ny + pad_y) // 2 - ny // 2
    x0 = (nx + pad_x) // 2 - nx // 2
    assert actual.shape == (*shape[:-2], ny + pad_y, nx + pad_x)
    assert actual.dtype == value.dtype
    np.testing.assert_array_equal(actual[..., y0:y0 + ny, x0:x0 + nx], value)
    outside = actual.copy()
    outside[..., y0:y0 + ny, x0:x0 + nx] = 0
    assert not outside.any()
    np.testing.assert_array_equal(value, original)


@pytest.mark.parametrize("pad_x, pad_y", [(-1, 0), (0, -1)])
def test_zero_fill_rejects_negative_padding(pad_x, pad_y):
    with pytest.raises(ValueError, match="non-negative"):
        engine.zero_fill(np.ones((2, 5, 7)), pad_x, pad_y)


def test_zero_fill_requires_spatial_dimensions():
    with pytest.raises(ValueError, match="at least two"):
        engine.zero_fill(np.ones(5))


@pytest.mark.parametrize("accel, acs", [(1, 0), (2, 0), (4, 2), (3, 4), (2, 12)])
def test_sampling_mask_keeps_accelerated_lines_and_acs(accel, acs):
    value = np.ones((3, 2, 12, 7), dtype=np.complex64)
    actual = engine.kspace_mask(value, accel=accel, acs=acs)
    kept = set(range(0, 12, accel)) | set(range(6 - acs // 2, 6 - acs // 2 + acs))
    for index in range(12):
        np.testing.assert_array_equal(actual[..., index, :], 1 if index in kept else 0)


@pytest.mark.parametrize("shape", [(2, 6, 8), (3, 2, 6, 8)])
def test_full_hanning_filter_matches_separable_window(shape):
    value = np.ones(shape, dtype=np.complex64)
    expected = np.outer(np.hanning(shape[-2]), np.hanning(shape[-1]))
    np.testing.assert_allclose(engine.hanning_filter(value, 1), np.broadcast_to(expected, shape))


def test_zero_width_hanning_filter_is_identity():
    value = np.ones((2, 6, 8), dtype=np.complex64)
    np.testing.assert_array_equal(engine.hanning_filter(value, 0), value)


def test_legacy_readout_crop():
    value = np.arange(2 * 5 * 8).reshape(2, 5, 8)
    np.testing.assert_array_equal(engine.remove_ro_oversampling(value, target_size=4), value[..., 2:6])
