import numpy as np

from fireforge.nodelib.engine.bart_engine import restore_bart_array, run_bart


def _validate_threshold(threshold):
    value = float(threshold)
    if value < 0:
        raise ValueError("threshold must be non-negative")
    return value


def threshold(array, threshold=0.0, mode="soft"):
    """Apply BART soft or hard magnitude thresholding."""
    value = np.asarray(array)
    threshold = _validate_threshold(threshold)
    if not (
        np.issubdtype(value.dtype, np.floating)
        or np.issubdtype(value.dtype, np.complexfloating)
    ):
        raise TypeError("threshold input must be a real or complex floating-point array")
    if mode not in ("soft", "hard"):
        raise ValueError("mode must be 'soft' or 'hard'")
    command = f"threshold {'-H ' if mode == 'hard' else ''}{threshold}"
    output = run_bart(1, command, value.astype(np.complex64, copy=False))
    return restore_bart_array(output, value.shape, value.dtype)