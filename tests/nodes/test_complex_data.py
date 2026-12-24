import numpy as np
import pytest

from fireforge.nodelib.engine import complex_data as engine


pytestmark = pytest.mark.nodes


@pytest.mark.parametrize("dtype, real_dtype", [(np.complex64, np.float32), (np.complex128, np.float64)])
@pytest.mark.parametrize("shape", [(8,), (2, 7, 9), (3, 2, 6, 8)])
def test_phase_matches_known_complex_angles(complex_array, dtype, real_dtype, shape):
    value = complex_array(shape, dtype)
    original = value.copy()
    actual = engine.phase(value)
    assert actual.dtype == real_dtype
    np.testing.assert_allclose(actual, np.arctan2(value.imag, value.real), rtol=2e-6, atol=2e-7)
    np.testing.assert_array_equal(value, original)


@pytest.mark.parametrize("dtype, axis", [(np.complex64, 0), (np.complex64, 3), (np.complex64, -1),
                                         (np.complex128, 1), (np.complex128, -2), (np.complex128, -4)])
def test_channel_split_merge_round_trip(complex_array, dtype, axis):
    value = complex_array((2, 5, 7), dtype)
    channels = engine.complex_channels_split(value, axis=axis)
    assert channels.shape[axis] == 2
    merged = engine.complex_channels_merge(channels, axis=axis)
    assert merged.dtype == dtype
    np.testing.assert_array_equal(merged, value)


@pytest.mark.parametrize("dtype", [np.complex64, np.complex128])
def test_magnitude_phase_round_trip(complex_array, dtype):
    value = complex_array((2, 5, 7), dtype)
    rebuilt = engine.complex_from_mag_phase(np.abs(value), engine.phase(value))
    assert rebuilt.dtype == dtype
    np.testing.assert_allclose(rebuilt, value, rtol=2e-6, atol=4e-7)


def test_known_channel_values_and_noncontiguous_arrays():
    value = np.array([[1 + 2j, -3 - 4j], [5 - 6j, 7 + 8j]], dtype=np.complex64)[:, ::-1]
    channels = engine.complex_channels_split(value)
    np.testing.assert_array_equal(channels[..., 0], value.real)
    np.testing.assert_array_equal(channels[..., 1], value.imag)
    np.testing.assert_array_equal(engine.complex_channels_merge(channels), value)


@pytest.mark.parametrize("value", [np.ones((2, 3)), np.array([1, 2]), np.array(["bad"]), np.array([object()])])
@pytest.mark.parametrize("function", [engine.phase, engine.complex_channels_split])
def test_complex_only_functions_reject_other_dtypes(function, value):
    with pytest.raises(TypeError):
        function(value)


@pytest.mark.parametrize("axis", [True, np.bool_(False), 1.0, "0", None])
def test_invalid_axis_types(axis):
    value = np.ones((2, 3), dtype=np.complex64)
    with pytest.raises(TypeError, match="integer"):
        engine.complex_channels_split(value, axis)
    with pytest.raises(TypeError, match="integer"):
        engine.complex_channels_merge(value.real, axis)


@pytest.mark.parametrize("axis", [5, -6])
def test_out_of_range_axes_are_clear_errors(axis):
    with pytest.raises(ValueError, match="invalid"):
        engine.complex_channels_split(np.ones((2, 3), dtype=np.complex64), axis)
    with pytest.raises(ValueError, match="invalid"):
        engine.complex_channels_merge(np.ones((2, 3)), axis)


def test_merge_rejects_non_pair_channel_axis():
    with pytest.raises(ValueError, match="length 2"):
        engine.complex_channels_merge(np.ones((2, 3)), axis=-1)


def test_magnitude_phase_rejects_shape_mismatch_negative_and_complex_values():
    with pytest.raises(ValueError, match="equal shapes"):
        engine.complex_from_mag_phase(np.ones((2, 3)), np.zeros((3, 2)))
    with pytest.raises(ValueError, match="non-negative"):
        engine.complex_from_mag_phase(np.array([-1.0]), np.array([0.0]))
    with pytest.raises(TypeError, match="real-valued"):
        engine.complex_from_mag_phase(np.ones(2, dtype=complex), np.zeros(2))
    with pytest.raises(TypeError, match="real-valued"):
        engine.complex_channels_merge(np.ones((2, 3), dtype=complex), axis=0)


def test_integer_components_promote_to_complex_without_overflow():
    real = np.array([1000, 2000], dtype=np.int16)
    imaginary = np.array([-2000, 3000], dtype=np.int16)
    actual = engine.complex_channels_merge(np.stack([real, imaginary]), axis=0)
    np.testing.assert_array_equal(actual, real + 1j * imaginary)


def test_zero_magnitude_and_empty_arrays():
    actual = engine.complex_from_mag_phase(np.zeros(3, dtype=np.float32), np.array([0, 1, 2], dtype=np.float32))
    np.testing.assert_array_equal(actual, np.zeros(3, dtype=np.complex64))
    assert engine.phase(np.zeros((0, 2), dtype=np.complex64)).shape == (0, 2)
