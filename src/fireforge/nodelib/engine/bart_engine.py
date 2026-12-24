from __future__ import annotations

import numpy as np

try:
    from bart import bart
except ImportError:
    bart = None


def run_bart(nargout, command, *inputs, **kwargs):
    """Run the BART Python wrapper with a consistent dependency/error boundary."""
    if bart is None:
        raise RuntimeError(
            "BART is required for this node. Build BART with Python support, "
            "set BART_TOOLBOX_PATH, and add BART's python directory to PYTHONPATH."
        )

    try:
        return bart(nargout, command, *inputs, **kwargs)
    except Exception as error:
        raise RuntimeError(f"BART command failed: bart {command}") from error


def as_bart_kspace(array, name="kspace"):
    """Convert [coil, ky, kx] or [coil, z, ky, kx] to BART layout."""
    value = np.asarray(array)
    if value.ndim == 3:
        return np.transpose(value, (2, 1, 0))[:, :, np.newaxis, :].astype(
            np.complex64, copy=False
        ), True
    if value.ndim == 4:
        return np.transpose(value, (3, 2, 1, 0)).astype(np.complex64, copy=False), False
    raise ValueError(
        f"{name} must have shape [coil, ky, kx] or [coil, z, ky, kx], "
        f"got {value.shape}"
    )


def from_bart_kspace(array, squeezed, name="BART k-space output"):
    """Convert a BART spatial/coil array back to FireForge layout."""
    value = _trim_trailing_singletons(array, minimum_dimensions=4)
    if value.ndim != 4:
        raise ValueError(f"unexpected {name} shape {np.asarray(array).shape}")
    result = np.transpose(value, (3, 2, 1, 0))
    if squeezed:
        if result.shape[1] != 1:
            raise ValueError(f"unexpected {name} z dimension {result.shape[1]}")
        result = result[:, 0]
    return np.asarray(result, dtype=np.complex64)


def as_bart_noise(array):
    """Convert [coil, sample] noise to BART [sample, 1, 1, coil]."""
    value = np.asarray(array)
    if value.ndim != 2 or value.shape[1] < 2:
        raise ValueError("noise must have shape [coil, sample] with at least two samples")
    return np.transpose(value, (1, 0))[:, np.newaxis, np.newaxis, :].astype(
        np.complex64, copy=False
    )


def from_bart_matrix(array, name):
    """Convert a BART COIL_DIM/MAPS_DIM matrix to a two-dimensional array."""
    value = _trim_trailing_singletons(array, minimum_dimensions=5)
    if value.ndim != 5 or any(size != 1 for size in value.shape[:3]):
        raise ValueError(f"unexpected BART {name} shape {np.asarray(array).shape}")
    return np.asarray(value[0, 0, 0, :, :], dtype=np.complex64)


def restore_bart_array(array, shape, dtype):
    """Restore arbitrary threshold output shape and real/complex value kind."""
    value = np.asarray(array)
    if value.size != int(np.prod(shape, dtype=np.int64)):
        raise ValueError(
            f"unexpected BART threshold output shape {value.shape}; expected {shape}"
        )
    value = value.reshape(shape)
    original_dtype = np.dtype(dtype)
    if np.issubdtype(original_dtype, np.floating):
        return value.real.astype(original_dtype, copy=False)
    if np.issubdtype(original_dtype, np.complexfloating):
        return value.astype(original_dtype, copy=False)
    return value


def _trim_trailing_singletons(array, minimum_dimensions):
    value = np.asarray(array)
    while value.ndim > minimum_dimensions and value.shape[-1] == 1:
        value = value[..., 0]
    return value
