from types import SimpleNamespace

import numpy as np
import pytest

from fireforge.nodelib.engine import reconstruction as engine


pytestmark = pytest.mark.nodes


FFT_PAIRS = [(engine.fft1c, engine.ifft1c, 1), (engine.fft2c, engine.ifft2c, 2),
             (engine.fft3c, engine.ifft3c, 3)]


def header(encoded_x, recon_x):
    return SimpleNamespace(encoding=[SimpleNamespace(
        encodedSpace=SimpleNamespace(matrixSize=SimpleNamespace(x=encoded_x)),
        reconSpace=SimpleNamespace(matrixSize=SimpleNamespace(x=recon_x)),
    )])


@pytest.mark.parametrize("forward, inverse, dimensions, dtype, shape", [
    (*FFT_PAIRS[0], np.float32, (2, 3, 5, 7)), (*FFT_PAIRS[0], np.complex128, (3, 2, 6, 8)),
    (*FFT_PAIRS[1], np.complex64, (2, 3, 5, 7)), (*FFT_PAIRS[1], np.float64, (3, 2, 6, 8)),
    (*FFT_PAIRS[2], np.complex128, (2, 3, 5, 7)), (*FFT_PAIRS[2], np.complex64, (3, 2, 6, 8)),
])
def test_centered_fft_inverse_energy_and_dtype(complex_array, forward, inverse, dimensions, dtype, shape):
    value = complex_array(shape)
    value = (value if np.issubdtype(dtype, np.complexfloating) else value.real).astype(dtype)
    original = value.copy()
    transformed = forward(value)
    expected_dtype = np.complex64 if dtype in (np.float32, np.complex64) else np.complex128
    assert transformed.dtype == expected_dtype
    axes = tuple(range(-dimensions, 0))
    reference = np.fft.fftshift(np.fft.fftn(np.fft.ifftshift(value, axes=axes),
                                          axes=axes, norm="ortho"), axes=axes)
    np.testing.assert_allclose(transformed, reference, rtol=2e-6, atol=4e-7)
    np.testing.assert_allclose(inverse(transformed), value, rtol=3e-6, atol=7e-7)
    np.testing.assert_allclose(np.sum(np.abs(transformed) ** 2), np.sum(np.abs(value) ** 2), rtol=3e-6)
    np.testing.assert_array_equal(value, original)


@pytest.mark.parametrize("forward, inverse, dimensions", FFT_PAIRS)
def test_centered_fft_impulse_is_constant(forward, inverse, dimensions):
    shape = (5, 7, 9)[-dimensions:]
    value = np.zeros(shape, dtype=np.complex64)
    value[tuple(size // 2 for size in shape)] = 1
    np.testing.assert_allclose(forward(value), 1 / np.sqrt(np.prod(shape)), rtol=1e-6, atol=1e-7)


@pytest.mark.parametrize("function, shape", [(engine.fft1c, ()), (engine.ifft1c, ()),
                                               (engine.fft2c, (5,)), (engine.ifft2c, (5,)),
                                               (engine.fft3c, (5, 7)), (engine.ifft3c, (5, 7))])
def test_centered_ffts_reject_insufficient_dimensions(function, shape):
    with pytest.raises(ValueError, match="at least"):
        function(np.ones(shape, dtype=np.complex64))


@pytest.mark.parametrize("shape", [(7, 9), (2, 6, 8)])
@pytest.mark.parametrize("dtype", [np.complex64, np.complex128])
def test_sense_forward_adjoint_inner_product_identity(complex_array, rng, shape, dtype):
    image = complex_array(shape, dtype)
    sensitivities = complex_array((3, *shape), dtype)
    kspace = complex_array((3, *shape), dtype)
    mask = rng.random(shape) > 0.4
    forward = engine.sense_forward(image, sensitivities, mask)
    adjoint = engine.sense_adjoint(kspace, sensitivities, mask)
    np.testing.assert_allclose(np.vdot(forward, kspace), np.vdot(image, adjoint), rtol=4e-6, atol=5e-6)
    assert forward.shape == kspace.shape
    assert adjoint.shape == image.shape
    np.testing.assert_array_equal(forward[:, ~mask], 0)


@pytest.mark.parametrize("shape", [(7, 9), (2, 6, 8)])
def test_normalized_sensitivities_give_identity_with_full_sampling(complex_array, shape):
    image = complex_array(shape)
    sensitivities = complex_array((3, *shape))
    sensitivities /= np.sqrt(np.sum(np.abs(sensitivities) ** 2, axis=0))
    mask = np.ones(shape, dtype=bool)
    recovered = engine.sense_adjoint(engine.sense_forward(image, sensitivities, mask), sensitivities, mask)
    np.testing.assert_allclose(recovered, image, rtol=3e-6, atol=7e-7)


@pytest.mark.parametrize("function", [engine.sense_forward, engine.sense_adjoint])
def test_sense_operators_reject_spatial_mismatches(function):
    data = np.ones((5, 7)) if function is engine.sense_forward else np.ones((2, 5, 7))
    with pytest.raises(ValueError, match="csm"):
        function(data, np.ones((2, 6, 7)), np.ones((5, 7)))
    with pytest.raises(ValueError, match="sampling_mask"):
        function(data, np.ones((2, 5, 7)), np.ones((6, 7)))


@pytest.mark.parametrize("mode, weight", [("hard", 1), ("soft", 0), ("soft", 0.25), ("soft", 1)])
def test_data_consistency_preserves_unacquired_and_matches_acquired_data(complex_array, mode, weight):
    predicted, acquired = complex_array((2, 3, 5, 7)), complex_array((2, 3, 5, 7))
    original = predicted.copy()
    mask = np.zeros((3, 5, 7), dtype=bool)
    mask[:, ::2] = True
    result = engine.data_consistency(predicted, acquired, mask, mode=mode, weight=weight)
    np.testing.assert_array_equal(result[:, ~mask], predicted[:, ~mask])
    expected = acquired[:, mask] if mode == "hard" else (
        predicted[:, mask] * (1 - weight) + acquired[:, mask] * weight)
    np.testing.assert_allclose(result[:, mask], expected, rtol=3e-6, atol=5e-7)
    np.testing.assert_array_equal(predicted, original)


@pytest.mark.parametrize("options", [{"mode": "invalid"}, {"mode": "soft", "weight": -1},
                                          {"mode": "soft", "weight": 1.1}, {"mode": "soft", "weight": np.nan}])
def test_data_consistency_rejects_invalid_options(options):
    with pytest.raises(ValueError):
        engine.data_consistency(np.ones((2, 5, 7)), np.ones((2, 5, 7)), np.ones((5, 7)), **options)


def test_data_consistency_rejects_shape_and_mask_mismatches():
    with pytest.raises(ValueError, match="equal shapes"):
        engine.data_consistency(np.ones((2, 5, 7)), np.ones((2, 7, 5)), np.ones((5, 7)))
    with pytest.raises(ValueError, match="broadcast-compatible"):
        engine.data_consistency(np.ones((2, 5, 7)), np.ones((2, 5, 7)), np.ones((6, 7)))


@pytest.mark.parametrize("volume", [False, True])
def test_calibration_selection_extracts_contiguous_center_region(volume):
    shape = (2, 3, 9, 7) if volume else (2, 9, 7)
    data = np.ones(shape, dtype=np.complex64)
    mask = np.zeros(shape[1:], dtype=bool)
    mask[..., 2:7, :] = True
    mask[..., 0, :] = True
    calibration, selected_mask, source = engine.calibration_select(data, None, mask, None)
    expected_mask = mask.copy()
    expected_mask[..., 0, :] = False
    assert source == "embedded"
    np.testing.assert_array_equal(selected_mask, expected_mask)
    np.testing.assert_array_equal(calibration, data * expected_mask)


@pytest.mark.parametrize("explicit_mask", [False, True])
def test_calibration_selection_prefers_reference_data(explicit_mask):
    data = np.ones((2, 1, 7, 9), dtype=np.complex64)
    reference = data.copy()
    reference[..., :2, :] = 0
    mask = np.any(np.abs(reference) > 0, axis=0)
    calibration, selected_mask, source = engine.calibration_select(
        data, reference, np.zeros_like(mask), mask if explicit_mask else None)
    assert source == "reference"
    np.testing.assert_array_equal(calibration, reference)
    np.testing.assert_array_equal(selected_mask, mask)


def test_calibration_selection_rejects_unsampled_center_empty_reference_and_mismatch():
    value = np.ones((2, 5, 7), dtype=np.complex64)
    with pytest.raises(ValueError, match="center is not fully sampled"):
        engine.calibration_select(value, None, np.zeros((5, 7), dtype=bool), None)
    with pytest.raises(ValueError, match="empty"):
        engine.calibration_select(value, np.zeros_like(value), None, None)
    with pytest.raises(ValueError, match="full imaging k-space shape"):
        engine.calibration_select(value, np.ones((2, 3, 7)), None, None)


@pytest.mark.parametrize("encoded_x, recon_x", [(8, 4), (9, 5), (8, 5), (9, 4), (8, 8)])
def test_remove_readout_oversampling_in_image_domain(complex_array, encoded_x, recon_x):
    value = complex_array((2, 3, 5, encoded_x))
    result = engine.remove_ro_oversampling(value, header(encoded_x, recon_x))
    readout = np.fft.fftshift(np.fft.ifft(np.fft.ifftshift(value, axes=-1), axis=-1, norm="ortho"), axes=-1)
    start = (encoded_x - recon_x) // 2
    expected = np.fft.fftshift(np.fft.fft(np.fft.ifftshift(readout[..., start:start + recon_x], axes=-1),
                                        axis=-1, norm="ortho"), axes=-1)
    assert result.dtype == value.dtype
    np.testing.assert_allclose(result, expected, rtol=2e-6, atol=5e-7)
    assert not np.shares_memory(value, result)


@pytest.mark.parametrize("mrd_header", [None, SimpleNamespace(encoding=[]), header(9, 4), header(8, 0), header(8, 10)])
def test_remove_readout_oversampling_rejects_invalid_header(mrd_header):
    with pytest.raises(ValueError):
        engine.remove_ro_oversampling(np.ones((2, 5, 8), dtype=np.complex64), mrd_header)


@pytest.mark.parametrize("has_reference", [False, True])
def test_readout_oversampling_keeps_reference_and_masks_aligned(complex_array, has_reference):
    data = complex_array((2, 1, 5, 8))
    mask = np.arange(40).reshape(1, 5, 8) % 3 == 0
    reference = data.copy() if has_reference else None
    reference_mask = mask.copy() if has_reference else None
    result = engine.remove_ro_oversampling_inputs(data, reference, mask, reference_mask, header(8, 4))
    assert result[0].shape == (2, 1, 5, 4)
    np.testing.assert_array_equal(result[2], mask[..., 2:6])
    if has_reference:
        np.testing.assert_array_equal(result[0], result[1])
        np.testing.assert_array_equal(result[2], result[3])
    else:
        assert result[1] is None
        assert result[3] is None


def test_readout_oversampling_rejects_misaligned_mask():
    with pytest.raises(ValueError, match="sampling_mask width"):
        engine.remove_ro_oversampling_inputs(np.ones((2, 5, 8), dtype=np.complex64), None,
                                             np.ones((5, 7)), None, header(8, 4))
