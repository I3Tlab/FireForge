import math

import numpy as np
import pytest

from fireforge.nodelib.engine.reconstruction import ifft2c, sense_adjoint, sense_forward


pytestmark = pytest.mark.nodes


def rss(coil_images):
    return np.sqrt(np.sum(np.abs(coil_images) ** 2, axis=0))


def test_real_imag_and_conjugate_split_complex_values(run_node):
    value = np.array([[1 + 2j, -3 - 4j]], dtype=np.complex64)
    real, imag = run_node("real_part", value), run_node("imag_part", value)
    assert real.dtype == imag.dtype == np.float32
    np.testing.assert_array_equal(real, [[1, -3]])
    np.testing.assert_array_equal(imag, [[2, -4]])
    np.testing.assert_array_equal(run_node("complex_conjugate", value), [[1 - 2j, -3 + 4j]])


def test_real_input_has_zero_imaginary_part_and_is_its_own_conjugate(run_node):
    value = np.arange(6, dtype=np.float64).reshape(2, 3)
    np.testing.assert_array_equal(run_node("imag_part", value), 0)
    np.testing.assert_array_equal(run_node("complex_conjugate", value), value)


def test_real_part_returns_a_copy(run_node):
    value = np.ones(3, dtype=np.float32)
    run_node("real_part", value)[:] = 5
    np.testing.assert_array_equal(value, 1)


@pytest.mark.parametrize("name", ["real_part", "imag_part", "complex_conjugate"])
def test_complex_helpers_reject_non_numeric_input(run_node, name):
    with pytest.raises(TypeError):
        run_node(name, np.array(["a", "b"]))


@pytest.mark.parametrize("mask_shape", ["spatial", "in_plane"])
def test_sampling_mask_apply_zeroes_unsampled_locations(run_node, complex_array, mask_shape):
    kspace = complex_array((2, 3, 6, 8))
    mask = np.zeros((6, 8), dtype=bool)
    mask[::2] = True
    if mask_shape == "spatial":
        mask = np.stack([mask] * 3)
    result = run_node("sampling_mask_apply", kspace, mask)
    expected = np.broadcast_to(mask, kspace.shape[1:])[np.newaxis]
    np.testing.assert_array_equal(result[:, expected[0]], kspace[:, expected[0]])
    assert not result[:, ~expected[0]].any()


def test_sampling_mask_apply_rejects_mismatched_mask(run_node, complex_array):
    with pytest.raises(ValueError, match="must match"):
        run_node("sampling_mask_apply", complex_array((2, 6, 8)), np.ones((6, 7), dtype=bool))


def test_uniform_mask_samples_every_rth_line_from_centre_plus_acs(run_node, complex_array):
    mask = run_node("sampling_mask_generate", complex_array((2, 3, 32, 10)), acceleration=4, acs_lines=6)
    assert mask.dtype == np.bool_
    expected = np.zeros(32, dtype=bool)
    expected[16 % 4::4] = True
    expected[13:19] = True
    np.testing.assert_array_equal(mask, np.broadcast_to(expected[np.newaxis, :, np.newaxis], (3, 32, 10)))


def test_variable_density_mask_hits_line_budget_and_is_seeded(run_node, complex_array):
    kspace = complex_array((2, 64, 16))
    mask = run_node("sampling_mask_generate", kspace, acceleration=4, acs_lines=8, pattern="variable_density")
    assert mask.shape == (64, 16)
    lines = mask[:, 0]
    assert lines.sum() == math.ceil(64 / 4)
    assert lines[28:36].all()
    again = run_node("sampling_mask_generate", kspace, acceleration=4, acs_lines=8, pattern="variable_density")
    other = run_node("sampling_mask_generate", kspace, acceleration=4, acs_lines=8, pattern="variable_density", seed=1)
    np.testing.assert_array_equal(mask, again)
    assert not np.array_equal(mask, other)


def test_variable_density_mask_favours_the_centre(run_node, complex_array):
    kspace = complex_array((1, 256, 4))
    hits = np.zeros(256)
    for seed in range(20):
        hits += run_node("sampling_mask_generate", kspace, acceleration=4, acs_lines=0,
                         pattern="variable_density", seed=seed)[:, 0]
    assert hits[96:160].sum() > 2 * (hits[:32].sum() + hits[-32:].sum())


def test_acceleration_one_samples_everything(run_node, complex_array):
    assert run_node("sampling_mask_generate", complex_array((2, 12, 8)), acceleration=1, acs_lines=0).all()


@pytest.mark.parametrize("params, error", [
    ({"acceleration": 0}, "acceleration"),
    ({"acs_lines": 40}, "acs_lines"),
    ({"pattern": "poisson"}, "pattern"),
    ({"density_power": -1.0}, "density_power"),
])
def test_sampling_mask_generate_rejects_invalid_params(run_node, complex_array, params, error):
    with pytest.raises(ValueError, match=error):
        run_node("sampling_mask_generate", complex_array((2, 32, 8)), **params)


@pytest.mark.parametrize("shape, target", [((6, 8), (10, 12)), ((7, 9), (12, 16)), ((6, 9), (11, 9))])
def test_zero_pad_keeps_kspace_centre_and_crop_inverts_it(run_node, complex_array, shape, target):
    kspace = complex_array((2, 3) + shape)
    padded = run_node("kspace_zero_pad", kspace, size_y=target[0], size_x=target[1])
    assert padded.shape == (2, 3) + target
    np.testing.assert_array_equal(padded[..., target[0] // 2, target[1] // 2], kspace[..., shape[0] // 2, shape[1] // 2])
    np.testing.assert_allclose(np.linalg.norm(padded), np.linalg.norm(kspace), rtol=1e-6)
    cropped = run_node("kspace_center_crop", padded, size_y=shape[0], size_x=shape[1])
    np.testing.assert_array_equal(cropped, kspace)


def test_zero_padded_centre_sample_has_no_image_phase_ramp(run_node):
    kspace = np.zeros((1, 6, 8), dtype=np.complex64)
    kspace[0, 3, 4] = 1
    image = ifft2c(run_node("kspace_zero_pad", kspace, size_y=11, size_x=15))
    np.testing.assert_allclose(image.imag, 0, atol=1e-6)
    assert np.all(image.real > 0)


def test_zero_pad_and_crop_default_sizes(run_node, complex_array):
    kspace = complex_array((2, 32, 10))
    np.testing.assert_array_equal(run_node("kspace_zero_pad", kspace), kspace)
    assert run_node("kspace_center_crop", kspace).shape == (2, 24, 10)


def test_zero_pad_refuses_to_shrink_and_crop_refuses_to_grow(run_node, complex_array):
    kspace = complex_array((2, 6, 8))
    with pytest.raises(ValueError, match="kspace_center_crop"):
        run_node("kspace_zero_pad", kspace, size_y=4)
    with pytest.raises(ValueError, match="crop size"):
        run_node("kspace_center_crop", kspace, size_y=10)


def test_sensitivity_normalize_gives_unit_rss_and_keeps_zeros(run_node, complex_array):
    csm = complex_array((4, 2, 6, 8))
    csm[:, 0, 0, 0] = 0
    result = run_node("coil_sensitivity_normalize", csm)
    assert result.dtype == np.complex64
    norm = rss(result)
    assert norm[0, 0, 0] == 0
    norm[0, 0, 0] = 1
    np.testing.assert_allclose(norm, 1, rtol=1e-5)
    nonzero = norm > 0
    nonzero[0, 0, 0] = False
    np.testing.assert_allclose(result[1][nonzero] / result[0][nonzero], csm[1][nonzero] / csm[0][nonzero], rtol=1e-4)


def test_sensitivity_smooth_reduces_noise_and_keeps_support(run_node, phantom):
    rng = np.random.default_rng(5)
    noisy = phantom.csm + 0.05 * (rng.normal(size=phantom.csm.shape) + 1j * rng.normal(size=phantom.csm.shape))
    noisy = (noisy * phantom.support).astype(np.complex64)
    smooth = run_node("coil_sensitivity_smooth", noisy, sigma=1.5)
    support = phantom.support
    assert not smooth[:, ~support].any()
    np.testing.assert_allclose(rss(smooth)[support], 1, rtol=1e-5)
    error = lambda maps: np.linalg.norm((maps - phantom.csm)[:, support])
    assert error(smooth) < 0.7 * error(run_node("coil_sensitivity_normalize", noisy))


def test_sensitivity_smooth_with_zero_sigma_only_normalizes(run_node, complex_array):
    csm = complex_array((3, 6, 8))
    np.testing.assert_allclose(run_node("coil_sensitivity_smooth", csm, sigma=0.0),
                               run_node("coil_sensitivity_normalize", csm), rtol=1e-6)


def test_sensitivity_smooth_rejects_negative_sigma(run_node, complex_array):
    with pytest.raises(ValueError, match="sigma"):
        run_node("coil_sensitivity_smooth", complex_array((3, 6, 8)), sigma=-1.0)


def test_adaptive_combine_recovers_image_and_sensitivities(run_node, phantom):
    image, csm = run_node("adaptive_coil_combine", phantom.csm * phantom.image, block_size=3)
    assert image.shape == (32, 32)
    assert csm.shape == phantom.csm.shape
    assert image.dtype == csm.dtype == np.complex64
    support = phantom.support
    np.testing.assert_allclose(rss(csm)[support], 1, rtol=1e-5)
    assert np.abs(np.sum(np.conj(csm) * phantom.csm, axis=0))[support].min() > 0.99
    np.testing.assert_allclose(np.abs(image)[support], np.abs(phantom.image)[support], atol=0.01)


def test_adaptive_combine_default_block_and_slices(run_node, phantom):
    coils = np.stack([phantom.csm * phantom.image] * 2, axis=1)
    image, csm = run_node("adaptive_coil_combine", coils)
    assert image.shape == (2, 32, 32)
    assert csm.shape == (4, 2, 32, 32)
    np.testing.assert_allclose(image[0], image[1], atol=1e-5)
    assert np.abs(np.sum(np.conj(csm[:, 0]) * phantom.csm, axis=0))[phantom.support].min() > 0.95


def test_adaptive_combine_rejects_bad_shape(run_node, complex_array):
    with pytest.raises(ValueError, match="coil_img"):
        run_node("adaptive_coil_combine", complex_array((6, 8)))


def test_noise_covariance_estimate_recovers_mixing_covariance(run_node):
    rng = np.random.default_rng(9)
    mixing = rng.normal(size=(3, 3)) + 1j * rng.normal(size=(3, 3))
    samples = rng.normal(size=(3, 200000)) + 1j * rng.normal(size=(3, 200000))
    noise = (mixing @ samples).astype(np.complex64)
    covariance = run_node("noise_covariance_estimate", noise)
    assert covariance.dtype == np.complex64
    np.testing.assert_allclose(covariance, covariance.conj().T, atol=1e-5)
    expected = 2 * mixing @ mixing.conj().T
    np.testing.assert_allclose(covariance, expected, atol=0.02 * np.abs(expected).max())


def test_noise_covariance_estimate_rejects_short_noise(run_node, complex_array):
    with pytest.raises(ValueError, match="noise"):
        run_node("noise_covariance_estimate", complex_array((3, 1)))


def test_normal_operator_matches_adjoint_of_forward(run_node, phantom):
    mask = np.zeros((32, 32), dtype=bool)
    mask[::2] = True
    result = run_node("normal_operator", phantom.image, phantom.csm, mask)
    expected = sense_adjoint(sense_forward(phantom.image, phantom.csm, mask), phantom.csm, mask)
    np.testing.assert_allclose(result, expected, rtol=1e-6)


def test_normal_operator_is_self_adjoint(run_node, phantom, complex_array):
    mask = np.zeros((2, 32, 32), dtype=bool)
    mask[:, ::3] = True
    csm = np.stack([phantom.csm] * 2, axis=1)
    x, y = complex_array((2, 32, 32)), complex_array((2, 32, 32))
    left = np.vdot(run_node("normal_operator", x, csm, mask), y)
    right = np.vdot(x, run_node("normal_operator", y, csm, mask))
    np.testing.assert_allclose(left, right, rtol=1e-4)


def test_zero_filled_recon_equals_ifft2c_and_rss(run_node, complex_array):
    kspace = complex_array((4, 2, 6, 8))
    mask = np.zeros((2, 6, 8), dtype=bool)
    mask[:, ::2] = True
    image = run_node("zero_filled_recon", kspace, mask)
    np.testing.assert_allclose(image, rss(ifft2c(kspace * mask[np.newaxis])), rtol=1e-5)


def test_zero_filled_recon_rejects_mismatched_mask(run_node, complex_array):
    with pytest.raises(ValueError, match="sampling_mask"):
        run_node("zero_filled_recon", complex_array((2, 6, 8)), np.ones((6, 7)))


@pytest.mark.parametrize("shape", [(7, 9), (6, 8), (2, 7, 9)])
@pytest.mark.parametrize("dtype", [np.complex64, np.complex128])
def test_reconstruction_helpers_preserve_unitary_fft_amplitude(run_node, complex_array, shape, dtype):
    image = complex_array(shape, dtype)
    csm = run_node("coil_sensitivity_normalize", complex_array((3, *shape), dtype))
    # Independent NumPy reference catches legacy scaling in either helper.
    coils = csm * image
    kspace = np.fft.fftshift(
        np.fft.fft2(np.fft.ifftshift(coils, axes=(-2, -1)), axes=(-2, -1), norm="ortho"),
        axes=(-2, -1),
    ).astype(dtype)
    mask = np.ones(shape, dtype=bool)
    normal = run_node("normal_operator", image, csm, mask)
    baseline = run_node("zero_filled_recon", kspace, mask)
    assert normal.dtype == dtype
    assert baseline.dtype == np.empty((), dtype=dtype).real.dtype
    np.testing.assert_allclose(normal, image, rtol=3e-6, atol=7e-7)
    np.testing.assert_allclose(baseline, np.abs(image), rtol=3e-6, atol=7e-7)
