from __future__ import annotations

from pathlib import Path

import h5py
import numpy as np
from scipy.io import loadmat

from .apply_augmentations import DEFAULT_REPLAY_JSON, generate_augmentation_bank
from .Prior_embedding import INR_prior_embedding


ACCOUNT_DIR = Path(__file__).resolve().parents[3]
DEFAULT_REFERENCE_PATH = ACCOUNT_DIR / "data" / "MAX" / "Mprage2Flair.mat"


def _validate_reference_image(reference_image, *, name="reference image"):
    reference = np.asarray(reference_image)
    if reference.ndim != 3:
        raise ValueError(f"{name} must be a 3-D [x, y, z] volume; received {reference.shape}.")
    if reference.size == 0:
        raise ValueError(f"{name} is empty.")
    if np.iscomplexobj(reference):
        reference = np.abs(reference)
    reference = np.asarray(reference, dtype=np.float32)
    if not np.isfinite(reference).all():
        raise ValueError(f"{name} contains NaN or infinite values.")
    return reference


def prepare_reference(reference_image, tissue_mask):
    """Check that the reference image and the tissue mask are usable and share a grid."""
    reference = _validate_reference_image(reference_image)
    mask = np.asarray(tissue_mask)
    if mask.shape != reference.shape:
        raise ValueError(
            "reference image and tissue mask must use the same [x, y, z] grid; "
            f"received {reference.shape} and {mask.shape}."
        )
    if not np.isfinite(mask).all():
        raise ValueError("tissue mask contains NaN or infinite values.")
    if not np.any(mask > 0):
        raise ValueError("tissue mask is empty.")
    return reference, mask


def _read_mat(path: Path):
    try:
        return loadmat(str(path))
    except NotImplementedError:
        pass        # MATLAB v7.3 files are HDF5, which scipy does not read

    try:
        with h5py.File(path, "r") as file:
            # MATLAB stores arrays in the opposite axis order.
            return {key: value[()].T for key, value in file.items() if isinstance(value, h5py.Dataset)}
    except OSError as error:
        raise ValueError(f"Could not read MAT file '{path}': {error}") from error


def _load_mat_value(path: Path, key: str):
    payload = _read_mat(path)
    if key not in payload:
        keys = sorted(name for name in payload if not str(name).startswith("__"))
        raise KeyError(f"Key '{key}' not found in '{path}'. Available keys: {keys}")
    return np.asarray(payload[key])


def load_mprage_reference(path="", key="Mprage2Flair", axis_order="xyz"):
    """Load the reference image (e.g. MPRAGE) already registered to the scan's voxel grid.

    An empty path uses ``data/MAX/Mprage2Flair.mat`` in the account folder that holds
    this node (``src/fireforge/usr/<uid>``). Other paths must be absolute .mat files.
    """
    source = DEFAULT_REFERENCE_PATH if not str(path).strip() else Path(path)
    if not source.is_absolute():
        raise ValueError(f"mprage_reference path must be absolute; received '{path}'.")
    if source.suffix.lower() != ".mat":
        raise ValueError(f"mprage_reference only supports .mat files; received '{source.suffix}'.")
    if not source.is_file():
        raise FileNotFoundError(f"MPRAGE MAT file not found: {source}")
    if not str(key).strip():
        raise ValueError("mprage_reference requires a non-empty MAT key.")
    if axis_order not in {"xyz", "zyx"}:
        raise ValueError("axis_order must be either 'xyz' or 'zyx'.")

    value = _load_mat_value(source, key)
    reference = _validate_reference_image(value, name=f"MAT key '{key}'")
    if axis_order == "zyx":
        reference = np.transpose(reference, (2, 1, 0))
    return np.ascontiguousarray(reference, dtype=np.float32)


def train_prior_from_bank(
    augmented_images,
    tissue_mask,
    *,
    steps=500,
    lr=1e-3,
    latent_lr=5e-5,
    device="cuda:0",
    output_dir=None,
    seed=0,
):
    """Train the transferable MAX prior; returns the model and its loss history."""
    return INR_prior_embedding(
        augmented_images,
        tissue_mask,
        output_dir,
        steps=steps,
        lr=lr,
        lr_latent=latent_lr,
        log_every=max(1, steps // 10),
        seed=seed,
        device=device,
    )
