import numpy as np
import pytest
from scipy.ndimage import gaussian_filter

from fireforge.nodelib.engine import img


pytestmark = pytest.mark.nodes


@pytest.mark.parametrize("dtype", [np.uint8, np.int16, np.float32, np.float64])
def test_minmax_normalization_avoids_integer_overflow_and_input_mutation(dtype):
    value = np.array([0, 64, 128, 255], dtype=dtype)
    original = value.copy()
    actual = img.minmax_norm(value)
    np.testing.assert_allclose(actual, np.array([0, 64, 128, 255]) / 255, rtol=1e-6)
    assert np.issubdtype(actual.dtype, np.floating)
    np.testing.assert_array_equal(value, original)


@pytest.mark.parametrize("constant", [0, 7, -4])
@pytest.mark.parametrize("function", [img.minmax_norm, img.auto_scale])
def test_normalization_of_constant_images_returns_finite_zeros(function, constant):
    value = np.full((2, 5, 7), constant, dtype=np.float32)
    actual = function(value)
    np.testing.assert_array_equal(actual, np.zeros_like(value))


def test_auto_scale_clips_outliers_and_uses_complex_magnitude():
    value = np.arange(101, dtype=np.float32) * 1j
    actual = img.auto_scale(value, low_pct=10, high_pct=90)
    expected = np.clip((np.arange(101) - 10) / 80, 0, 1)
    np.testing.assert_allclose(actual, expected, atol=1e-7)
    assert np.isrealobj(actual)


@pytest.mark.parametrize("low, high", [(-1, 99), (0, 101), (50, 50), (90, 10)])
def test_auto_scale_rejects_invalid_percentiles(low, high):
    with pytest.raises(ValueError, match="percentiles"):
        img.auto_scale(np.ones((3, 4)), low_pct=low, high_pct=high)


@pytest.mark.parametrize("shape, width, height", [
    ((7, 9), 3, 4), ((7, 9), 4, 3), ((7, 9), 100, 100), ((7, 9), 1, 1),
    ((2, 7, 9), 3, 4), ((3, 2, 7, 9), 4, 3),
])
def test_center_crop_preserves_leading_axes(shape, width, height):
    value = np.arange(np.prod(shape)).reshape(shape)
    actual = img.crop(value, width=width, height=height)
    ny, nx = min(height, shape[-2]), min(width, shape[-1])
    y0, x0 = (shape[-2] - ny) // 2, (shape[-1] - nx) // 2
    np.testing.assert_array_equal(actual, value[..., y0:y0 + ny, x0:x0 + nx])


@pytest.mark.parametrize("width, height", [(0, 2), (2, 0), (-1, 3), (3, -1)])
def test_crop_requires_positive_dimensions(width, height):
    with pytest.raises(ValueError, match="positive"):
        img.crop(np.ones((3, 4)), width=width, height=height)


def test_crop_requires_spatial_axes():
    with pytest.raises(ValueError, match="at least two"):
        img.crop(np.ones(4))


@pytest.mark.parametrize("sigma", [0, 0.5, 2])
def test_gaussian_blur_on_complex_image_matches_magnitude_reference(complex_array, sigma):
    value = complex_array((2, 7, 9))
    actual = img.gaussian_blur(value, sigma=sigma)
    np.testing.assert_allclose(actual, gaussian_filter(np.abs(value), sigma=sigma))


def test_invert_contrast_has_known_values():
    value = np.array([[1, 2], [3, 9]], dtype=np.float32)
    np.testing.assert_array_equal(img.invert_contrast(value), [[8, 7], [6, 0]])


@pytest.mark.parametrize("mode, expected", [("above", [0.5, 1, 0]), ("below", [0, 1, 2])])
def test_threshold_is_strict_at_cutoff_and_preserves_phase(mode, expected):
    value = np.array([0.5j, 1j, 2j], dtype=np.complex64)
    np.testing.assert_array_equal(img.threshold(value, mode=mode, cutoff=1), np.array(expected) * 1j)


def test_manual_window_level_clips_at_limits():
    value = np.array([-5, 0, 1, 2, 3, 5], dtype=np.float32)
    actual = img.window_level(value, auto=False, center=2, width=2)
    np.testing.assert_allclose(actual, np.clip((np.abs(value) - 1) / 2, 0, 1), atol=1e-7)


def test_auto_window_level_on_constant_image_is_finite():
    np.testing.assert_array_equal(img.window_level(np.ones((3, 4))), 0)


@pytest.mark.parametrize("shape", [(7, 9), (2, 7, 9)])
@pytest.mark.parametrize("mode", ["contour", "overlay", "masked"])
def test_mask_combination_preserves_shape_and_inputs(shape, mode):
    image = np.arange(np.prod(shape), dtype=np.float32).reshape(shape) * (1 + 1j)
    labels = np.zeros(shape, dtype=np.int16)
    labels[..., 2:5, 3:7] = 2
    original_image, original_labels = image.copy(), labels.copy()
    result = img.combine_mask_image(image, labels, mode=mode)
    assert result.shape == shape
    assert np.isrealobj(result)
    if mode == "masked":
        np.testing.assert_allclose(result, np.where(labels > 0, np.abs(image), 0))
    else:
        assert result.dtype == np.float32
        assert result.min() >= 0
        assert result.max() <= 1
    np.testing.assert_array_equal(image, original_image)
    np.testing.assert_array_equal(labels, original_labels)


@pytest.mark.parametrize("options, message", [
    ({"mode": "invalid"}, "Unknown.*mode"),
    ({"alpha": -0.1}, "alpha"), ({"alpha": 1.1}, "alpha"),
    ({"alpha": np.nan}, "alpha"), ({"alpha": np.inf}, "alpha"),
    ({"background_dim": -0.1}, "background_dim"),
    ({"background_dim": 1.1}, "background_dim"),
    ({"background_dim": np.nan}, "background_dim"),
    ({"line_width": -1}, "line_width"),
    ({"labels": "one,two"}, "class IDs"),
    ({"keep_largest": "unknown"}, "keep_largest"),
])
def test_mask_combination_rejects_invalid_options(options, message):
    with pytest.raises(ValueError, match=message):
        img.combine_mask_image(np.ones((5, 7)), np.ones((5, 7)), **options)


@pytest.mark.parametrize("mask", [np.full((5, 7), -1), np.full((5, 7), 0.5),
                                       np.full((5, 7), np.nan), np.full((5, 7), np.inf),
                                       np.ones((5, 7), dtype=np.complex64)])
def test_mask_combination_rejects_invalid_labels(mask):
    with pytest.raises(ValueError):
        img.combine_mask_image(np.ones((5, 7)), mask)


@pytest.mark.parametrize("shape", [(5,), (2, 3, 5, 7)])
def test_mask_combination_rejects_invalid_image_dimensions(shape):
    with pytest.raises(ValueError, match="expects"):
        img.combine_mask_image(np.ones(shape), np.ones(shape))


def test_mask_combination_rejects_shape_mismatch_and_nonfinite_image():
    with pytest.raises(ValueError, match="shapes must match"):
        img.combine_mask_image(np.ones((5, 7)), np.ones((7, 5)))
    with pytest.raises(ValueError, match="NaN or infinite"):
        img.combine_mask_image(np.full((5, 7), np.nan), np.ones((5, 7)))


@pytest.mark.parametrize("selection", ["2", "2;2", [2], [" 2 "]])
def test_mask_label_selection(selection):
    labels = np.array([[0, 1, 2], [3, 2, 0]])
    image = np.ones_like(labels, dtype=np.float32)
    result = img.combine_mask_image(image, labels, mode="masked", labels=selection)
    np.testing.assert_array_equal(result, labels == 2)


@pytest.mark.parametrize("scope", ["slice", "volume"])
def test_largest_component_filter_discards_small_islands(scope):
    labels = np.zeros((2, 9, 11), dtype=np.int16)
    labels[:, 1:4, 1:4] = 1
    labels[:, 7, 9] = 1
    result = img.combine_mask_image(np.ones_like(labels), labels, mode="masked", keep_largest=scope)
    assert np.count_nonzero(result) == 18
    assert not result[:, 7, 9].any()


def test_volume_contours_do_not_create_boundaries_between_slices():
    labels = np.zeros((3, 7, 7), dtype=np.int16)
    labels[1, 1:6, 1:6] = 1
    result = img.combine_mask_image(np.zeros_like(labels), labels, mode="contour", alpha=1)
    assert result[1, 3, 3] == 0
    assert result[1, 1, 3] == 1
    assert result[0].sum() == 0


def test_overlay_label_levels_are_deterministic():
    labels = np.array([[1, 2, 3], [4, 5, 6]])
    result = img.combine_mask_image(np.zeros_like(labels), labels, mode="overlay", alpha=1, line_width=0)
    np.testing.assert_allclose(result, [[1, 0.70, 0.85], [0.60, 0.925, 0.775]])


def test_empty_mask_logs_and_returns_dimmed_image(caplog):
    with caplog.at_level("WARNING"):
        result = img.combine_mask_image(np.zeros((5, 7)), np.zeros((5, 7)))
    assert "Mask is empty" in caplog.text
    np.testing.assert_array_equal(result, 0)


def test_wider_contour_and_halo_change_only_in_plane_pixels():
    labels = np.zeros((3, 11, 11), dtype=np.int16)
    labels[1, 4:7, 4:7] = 1
    result = img.combine_mask_image(np.ones_like(labels), labels, alpha=1, line_width=2, halo=True)
    assert result[1, 3, 3] == 1
    assert result[1, 2, 2] == 0
    np.testing.assert_allclose(result[0], 0.75)
    np.testing.assert_allclose(result[2], 0.75)
