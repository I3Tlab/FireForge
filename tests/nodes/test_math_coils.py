import numpy as np
import pytest

from fireforge.nodelib.engine import coils, math, multi_coil_processing


pytestmark = pytest.mark.nodes


@pytest.mark.parametrize("dtype, shape, layout", [
    (np.complex64, (3, 7, 9), "c"), (np.complex128, (4, 2, 6, 8), "c"),
    (np.complex64, (4, 2, 6, 8), "fortran"), (np.complex128, (3, 7, 9), "fortran"),
    (np.complex64, (3, 7, 9), "strided"), (np.complex128, (4, 2, 6, 8), "strided"),
])
def test_rss_and_magnitude_against_numpy(complex_array, dtype, shape, layout):
    value = complex_array(shape, dtype)
    if layout == "fortran":
        value = np.asfortranarray(value)
    elif layout == "strided":
        value = value[..., ::-1, ::2]
    original = value.copy()
    np.testing.assert_allclose(math.magnitude(value), np.abs(value), rtol=2e-6, atol=2e-7)
    actual = multi_coil_processing.rss(value)
    assert np.isrealobj(actual)
    np.testing.assert_allclose(actual, np.sqrt(np.sum(np.abs(value) ** 2, axis=0)), rtol=2e-6, atol=2e-7)
    np.testing.assert_array_equal(value, original)


@pytest.mark.parametrize("source_dtype", [np.uint8, np.int16, np.float32, np.float64, np.complex64, np.complex128])
@pytest.mark.parametrize("function, dtype", [(math.to_complex64, np.complex64), (math.to_complex128, np.complex128)])
def test_complex_casts_preserve_shape_and_values(source_dtype, function, dtype):
    source = np.arange(24).reshape(2, 3, 4).astype(source_dtype)[..., ::-1]
    if np.iscomplexobj(source):
        source += 1j * source
    result = function(source)
    assert result.dtype == dtype
    np.testing.assert_array_equal(result, source.astype(dtype))


def test_zero_data_and_single_coil_rss():
    source = np.zeros((1, 2, 3, 4), dtype=np.complex64)
    np.testing.assert_array_equal(multi_coil_processing.rss(source), np.zeros((2, 3, 4)))
    source[:] = 3 + 4j
    np.testing.assert_allclose(multi_coil_processing.rss(source), 5)


@pytest.mark.parametrize("shape", [(7, 9), (2, 6, 8)])
def test_sensitivity_weighted_combination_recovers_image(complex_array, shape):
    image = complex_array(shape)
    sensitivities = complex_array((4, *shape))
    coil_images = sensitivities * image
    result = coils.coil_combine(coil_images, sensitivities)
    np.testing.assert_allclose(result, image, rtol=2e-6, atol=5e-7)


def test_coil_combination_handles_zero_sensitivities():
    value = np.ones((3, 2, 5, 7), dtype=np.complex64)
    result = coils.coil_combine(value, np.zeros_like(value))
    np.testing.assert_array_equal(result, 0)


@pytest.mark.parametrize("keep", [0, 1, 2, 4, 10])
def test_coil_reduction_selects_highest_energy_in_original_order(keep):
    value = np.array([1, 7, 3, 5], dtype=np.complex64)[:, None, None] * np.ones((4, 3, 5))
    actual = coils.coil_reduction(value, n_coils=keep)
    selected = sorted([1, 3, 2, 0][:min(keep, 4)])
    np.testing.assert_array_equal(actual, value[selected])


def test_single_coil_espirit_requires_no_bart():
    value = np.zeros((1, 2, 5, 7), dtype=np.complex64)
    np.testing.assert_array_equal(coils.espirit(value), np.ones_like(value))


@pytest.mark.parametrize("dtype, expected", [(np.complex64, np.float32), (np.complex128, np.float64)])
def test_magnitude_preserves_numpy_precision(dtype, expected):
    value = np.array([1.234567890123 + 2.345678901234j], dtype=dtype)
    result = math.magnitude(value)
    assert result.dtype == expected
    np.testing.assert_array_equal(result, np.abs(value))


@pytest.mark.parametrize("function, dtype", [(math.to_complex64, np.complex64), (math.to_complex128, np.complex128)])
def test_same_dtype_cast_keeps_strided_input(function, dtype):
    value = np.arange(24).astype(dtype).reshape(4, 6)[:, ::-1]
    assert function(value) is value
