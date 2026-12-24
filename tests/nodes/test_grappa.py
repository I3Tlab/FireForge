import numpy as np
import pytest

from fireforge.nodelib.engine import reconstruction as engine


pytestmark = pytest.mark.nodes


@pytest.fixture
def grappa_data(complex_array):
    data = complex_array((2, 2, 12, 12))
    mask = np.zeros(data.shape[1:], dtype=bool)
    mask[:, ::2] = True
    calibration_mask = np.zeros_like(mask)
    calibration_mask[:, 3:9, :] = True
    return data, data.copy(), mask, calibration_mask


def test_missing_pygrappa_has_clear_error(grappa_data, monkeypatch):
    monkeypatch.setattr(engine, "mdgrappa", None)
    with pytest.raises(RuntimeError, match="requires pygrappa"):
        engine.grappa_recon(*grappa_data)


@pytest.mark.skipif(engine.mdgrappa is None, reason="pygrappa is not installed")
@pytest.mark.parametrize("squeeze", [False, True])
def test_fully_sampled_grappa_is_identity(grappa_data, squeeze):
    data, calibration, mask, calibration_mask = grappa_data
    mask[:] = True
    if squeeze:
        data, calibration, mask, calibration_mask = data[:, 0], calibration[:, 0], mask[0], calibration_mask[0]
    actual = engine.grappa_recon(data, calibration, mask, calibration_mask)
    np.testing.assert_array_equal(actual, data)


@pytest.mark.skipif(engine.mdgrappa is None, reason="pygrappa is not installed")
def test_real_grappa_returns_finite_result_and_preserves_acquired_samples(grappa_data):
    data, calibration, mask, calibration_mask = grappa_data
    original = data.copy()
    actual = engine.grappa_recon(data, calibration, mask, calibration_mask,
                                 kernel_height=3, kernel_width=3, regularization=0.01)
    assert actual.shape == data.shape
    assert actual.dtype == data.dtype
    assert np.isfinite(actual).all()
    np.testing.assert_array_equal(actual[:, mask], data[:, mask])
    np.testing.assert_array_equal(data, original)


def test_grappa_uses_explicit_mask_even_for_acquired_zero_samples(grappa_data, monkeypatch):
    data, _, mask, _ = grappa_data
    data[:, 0, 2, 3] = 0
    calls = []

    def reconstruct(undersampled, **kwargs):
        calls.append((undersampled.copy(), kwargs))
        return np.full_like(undersampled, 7 + 2j)

    monkeypatch.setattr(engine, "mdgrappa", reconstruct)
    actual = engine.grappa_recon(*grappa_data, kernel_height=3, kernel_width=5, regularization=0.02)
    assert len(calls) == 2
    assert calls[0][0][0, 2, 3] != 0
    np.testing.assert_array_equal(calls[0][0][:, ~mask[0]], 0)
    assert calls[0][1]["calib"].shape == (2, 6, 12)
    assert calls[0][1]["kernel_size"] == (3, 5)
    assert calls[0][1]["coil_axis"] == 0
    assert calls[0][1]["lamda"] == 0.02
    np.testing.assert_array_equal(actual[:, mask], data[:, mask])
    np.testing.assert_array_equal(actual[:, ~mask], 7 + 2j)


@pytest.mark.parametrize("options, message", [
    ({"kernel_height": 0}, "kernel dimensions"), ({"kernel_width": -1}, "kernel dimensions"),
    ({"regularization": -0.1}, "regularization"),
])
def test_grappa_rejects_invalid_parameters(grappa_data, monkeypatch, options, message):
    monkeypatch.setattr(engine, "mdgrappa", lambda *args, **kwargs: pytest.fail("backend must not run"))
    with pytest.raises(ValueError, match=message):
        engine.grappa_recon(*grappa_data, **options)


def test_grappa_rejects_mismatched_shapes(grappa_data, monkeypatch):
    data, calibration, mask, calibration_mask = grappa_data
    monkeypatch.setattr(engine, "mdgrappa", lambda *args, **kwargs: pytest.fail("backend must not run"))
    with pytest.raises(ValueError, match="shapes must match"):
        engine.grappa_recon(data, calibration[..., :-1], mask, calibration_mask)
    with pytest.raises(ValueError, match="masks must match"):
        engine.grappa_recon(data, calibration, mask[..., :-1], calibration_mask)


@pytest.mark.parametrize("pattern, message", [("empty", "no calibration samples"), ("hole", "rectangular region")])
def test_grappa_rejects_invalid_calibration_regions(grappa_data, monkeypatch, pattern, message):
    data, calibration, mask, calibration_mask = grappa_data
    monkeypatch.setattr(engine, "mdgrappa", lambda *args, **kwargs: pytest.fail("backend must not run"))
    if pattern == "empty":
        calibration_mask[:] = False
    else:
        calibration_mask[:, 5, 5] = False
    with pytest.raises(ValueError, match=message):
        engine.grappa_recon(data, calibration, mask, calibration_mask)
