import numpy as np
import pytest

pytestmark = [pytest.mark.bart, pytest.mark.usefixtures("bart")]

def coherence(maps, reference, support):
    return np.abs(np.sum(np.conj(maps) * reference, axis=0))[support]


def undersampled(shape, acs=8):
    mask = np.zeros(shape, dtype=bool)
    mask[::2] = True
    mask[shape[0] // 2 - acs // 2:shape[0] // 2 + acs // 2] = True
    return mask


def test_soft_threshold_shrinks_real_values_and_keeps_dtype(run_node):
    value = np.array([[3, -0.5], [1.5, -2]], dtype=np.float32)
    result = run_node("threshold", value, threshold=1.0)
    assert result.dtype == np.float32
    np.testing.assert_allclose(result, [[2, 0], [0.5, -1]], atol=1e-6)


def test_hard_threshold_keeps_values_above_threshold(run_node):
    value = np.array([[3, -0.5], [1.5, -2]], dtype=np.float32)
    np.testing.assert_allclose(run_node("threshold", value, threshold=1.0, mode="hard"), [[3, 0], [1.5, -2]])


def test_soft_threshold_shrinks_complex_magnitude_and_keeps_phase(run_node):
    value = np.array([3 + 4j, 0.3j], dtype=np.complex64)
    np.testing.assert_allclose(run_node("threshold", value, threshold=1.0), [2.4 + 3.2j, 0], atol=1e-6)


def test_default_threshold_is_identity_for_any_shape(run_node, complex_array):
    value = complex_array((2, 3, 4)).real.astype(np.float64)
    result = run_node("threshold", value)
    assert result.dtype == np.float64
    np.testing.assert_allclose(result, value, rtol=1e-6)


@pytest.mark.parametrize("value, error", [(np.ones(3), ValueError), (np.ones(3, dtype=int), TypeError)])
def test_threshold_rejects_negative_threshold_and_integer_input(run_node, value, error):
    with pytest.raises(error):
        run_node("threshold", value, threshold=-1.0 if error is ValueError else 1.0)


@pytest.fixture
def correlated_noise():
    rng = np.random.default_rng(3)
    mixing = rng.normal(size=(4, 4)) + 1j * rng.normal(size=(4, 4))
    samples = rng.normal(size=(4, 4000)) + 1j * rng.normal(size=(4, 4000))
    return (mixing @ samples).astype(np.complex64)


def test_whitening_decorrelates_noise_to_unit_covariance(run_node, correlated_noise):
    whitened, matrix, covariance = run_node("whitening", correlated_noise[:, np.newaxis], correlated_noise)
    assert whitened.shape == (4, 1, 4000)
    assert matrix.shape == covariance.shape == (4, 4)
    samples = whitened[:, 0]
    np.testing.assert_allclose(samples @ samples.conj().T / samples.shape[1], np.eye(4), atol=1e-3)
    np.testing.assert_allclose(matrix.T @ correlated_noise, samples, atol=1e-3)
    empirical = correlated_noise @ correlated_noise.conj().T / correlated_noise.shape[1]
    np.testing.assert_allclose(covariance, empirical, atol=1e-3 * np.abs(empirical).max())


def test_whitening_keeps_slice_axis_for_volumes(run_node, correlated_noise, complex_array):
    kspace = complex_array((4, 3, 6, 8))
    whitened, matrix, _ = run_node("whitening", kspace, correlated_noise)
    np.testing.assert_allclose(whitened, np.einsum("ic,czyx->izyx", matrix.T, kspace), atol=1e-3)


def test_whitening_rejects_mismatched_coils(run_node, correlated_noise, complex_array):
    with pytest.raises(ValueError, match="coil counts differ"):
        run_node("whitening", complex_array((3, 6, 8)), correlated_noise)


def test_coil_compression_keeps_requested_virtual_coils(run_node, complex_array):
    kspace = complex_array((4, 16, 16))
    compressed, calibration, matrix = run_node("coil_compress_svd", kspace, kspace, n_coils=2)
    assert compressed.shape == calibration.shape == (2, 16, 16)
    assert matrix.shape == (4, 2)
    np.testing.assert_allclose(compressed, np.einsum("vc,cyx->vyx", matrix.conj().T, kspace), atol=1e-4)
    energy = np.sum(np.abs(compressed) ** 2, axis=(1, 2))
    assert energy[0] >= energy[1]


def test_coil_compression_with_all_coils_is_unitary(run_node, complex_array):
    kspace = complex_array((4, 2, 8, 8))
    compressed, calibration, matrix = run_node("coil_compress_svd", kspace, kspace)
    assert compressed.shape == calibration.shape == kspace.shape
    np.testing.assert_allclose(matrix.conj().T @ matrix, np.eye(4), atol=1e-5)
    np.testing.assert_allclose(np.linalg.norm(compressed), np.linalg.norm(kspace), rtol=1e-5)


def test_coil_compression_rejects_too_many_coils(run_node, complex_array):
    kspace = complex_array((4, 8, 8))
    with pytest.raises(ValueError, match="n_coils"):
        run_node("coil_compress_svd", kspace, kspace, n_coils=5)


def test_espirit_calibration_recovers_sensitivities(run_node, phantom):
    csm, eigenvalues = run_node("espirit_calibration", phantom.kspace)
    assert csm.shape == phantom.kspace.shape
    assert eigenvalues.shape == phantom.image.shape
    assert coherence(csm, phantom.csm, phantom.support).min() > 0.99


def test_espirit_calibration_treats_slices_as_batch(run_node, phantom):
    csm, eigenvalues = run_node("espirit_calibration", np.stack([phantom.kspace] * 2, axis=1))
    assert csm.shape == (4, 2, 32, 32)
    assert eigenvalues.shape == (2, 32, 32)
    np.testing.assert_allclose(csm[:, 0], csm[:, 1], atol=1e-5)


def test_walsh_estimate_is_normalized_and_matches_sensitivities(run_node, phantom):
    csm = run_node("walsh_sensitivity_estimate", phantom.kspace, calibration_size=16, block_size=8)
    assert csm.shape == phantom.kspace.shape
    assert csm.dtype == np.complex64
    np.testing.assert_allclose(np.sum(np.abs(csm) ** 2, axis=0)[phantom.support], 1, atol=1e-4)
    assert coherence(csm, phantom.csm, phantom.support).min() > 0.9


def test_walsh_estimate_stacks_slices(run_node, phantom):
    csm = run_node("walsh_sensitivity_estimate", np.stack([phantom.kspace] * 2, axis=1),
              calibration_size=16, block_size=8)
    assert csm.shape == (4, 2, 32, 32)


def test_sense_reconstructs_fully_sampled_phantom(run_node, phantom):
    image, residual = run_node("sense", phantom.kspace, phantom.csm, np.ones((32, 32)))
    np.testing.assert_allclose(image, phantom.image, atol=1e-4)
    assert residual < 1e-4


def test_sense_unfolds_twofold_undersampling_per_slice(run_node, phantom):
    mask = undersampled((32, 32))
    kspace = np.stack([phantom.kspace] * 2, axis=1)
    csm = np.stack([phantom.csm] * 2, axis=1)
    image, residual = run_node("sense", kspace, csm, np.stack([mask] * 2))
    assert residual.shape == (2,)
    np.testing.assert_allclose(image, np.stack([phantom.image] * 2), atol=1e-3)


def test_compressed_sensing_reconstructs_fully_sampled_phantom(run_node, phantom):
    image, residual = run_node("compressed_sensing", phantom.kspace, phantom.csm, np.ones((32, 32)),
                          wavelet_weight=1e-4, iterations=30)
    assert image.dtype == np.complex64
    assert residual.dtype == np.float32
    np.testing.assert_allclose(image, phantom.image, atol=1e-2)


def test_compressed_sensing_with_tv_recovers_undersampled_slices(run_node, phantom):
    mask = undersampled((32, 32))
    image, residual = run_node("compressed_sensing", np.stack([phantom.kspace] * 2, axis=1),
                          np.stack([phantom.csm] * 2, axis=1), np.stack([mask] * 2),
                          wavelet_weight=0.0, tv_weight=1e-3, iterations=30)
    assert image.shape == (2, 32, 32)
    assert residual.shape == (2,)
    error = np.linalg.norm(image - phantom.image, axis=(1, 2)) / np.linalg.norm(phantom.image)
    assert np.all(error < 0.1)


def test_compressed_sensing_requires_a_penalty(run_node, phantom):
    with pytest.raises(ValueError, match="at least one positive penalty"):
        run_node("compressed_sensing", phantom.kspace, phantom.csm, np.ones((32, 32)), wavelet_weight=0.0)


def test_noise_covariance_estimate_matches_bart_whitening(run_node, correlated_noise):
    _, _, covariance = run_node("whitening", correlated_noise[:, np.newaxis], correlated_noise)
    estimate = run_node("noise_covariance_estimate", correlated_noise)
    np.testing.assert_allclose(estimate, covariance, atol=1e-3 * np.abs(covariance).max())
