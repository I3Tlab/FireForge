from __future__ import annotations

import json
from pathlib import Path

import numpy as np


MAX_ENGINE_DIR = Path(__file__).resolve().parent
DEFAULT_REPLAY_JSON = MAX_ENGINE_DIR / "augmentations" / "selected_replayable_augmentations.json"
EPS = 1e-8


def _load_recipes(path: Path) -> tuple[list[dict], tuple[float, float] | None]:
    """Return the recorded augmentations and the intensity range they were clipped to."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"Replay JSON at {path} must contain a JSON object.")
    if "selected_augmentations" not in payload:
        raise KeyError(f"'selected_augmentations' missing from replay JSON at {path}.")

    clip_range = payload.get("clip_range")
    if clip_range is not None:
        clip_range = (float(clip_range[0]), float(clip_range[1]))
    return payload["selected_augmentations"], clip_range


def _normalize01(image: np.ndarray) -> np.ndarray:
    low = float(np.min(image))
    high = float(np.max(image))
    if high <= low + EPS:
        return np.zeros_like(image, dtype=np.float32)
    return ((image - low) / (high - low)).astype(np.float32)


def _normalize01_in_mask(image: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Zero the background and scale the foreground to [0, 1]."""
    out = np.zeros_like(image, dtype=np.float32)
    if np.any(mask):
        values = image[mask]
        values = np.where(np.isfinite(values), values, 0.0).astype(np.float32)
        out[mask] = _normalize01(values)
    return out


def _invert(image: np.ndarray) -> np.ndarray:
    """Invert the contrast, keeping the original intensity range."""
    low = float(np.min(image))
    high = float(np.max(image))
    return (low + (1.0 - _normalize01(image)) * (high - low)).astype(np.float32)


def _polynomial(x: np.ndarray, coeffs: np.ndarray) -> np.ndarray:
    result = coeffs[0]
    power = x
    for coeff in coeffs[1:]:
        result = result + coeff * power
        power = power * x
    return result


def _apply_operation(
    image: np.ndarray,
    params: dict[str, object],
    clip_range: tuple[float, float] | None,
) -> np.ndarray:
    """Apply one recorded intensity transform."""
    name = str(params.get("op", params.get("mode", ""))).strip().lower()

    if name == "invert":
        return _invert(image)

    if name == "affine":
        result = float(params["scale"]) * image + float(params["offset"])
        if clip_range is not None:
            result = np.clip(result, *clip_range)
        return result.astype(np.float32)

    # The remaining transforms act on intensities in [0, 1].
    x = _normalize01(image)

    if name == "gamma":
        result = np.power(x, float(params["gamma"]))
    elif name == "log":
        alpha = float(params["alpha"])
        result = np.log1p(alpha * x) / np.log1p(alpha)
    elif name == "sigmoid":
        gain = float(params["gain"])
        center = float(params["center"])
        result = _normalize01((1.0 / (1.0 + np.exp(-gain * (x - center)))).astype(np.float32))
    elif name == "piecewise":
        xk = np.asarray(params["xk"], dtype=np.float32)
        yk = np.asarray(params["yk"], dtype=np.float32)
        if xk.ndim != 1 or xk.shape != yk.shape:
            raise ValueError("Piecewise xk and yk must be 1-D arrays of equal length.")
        result = np.interp(x.reshape(-1), xk, yk).reshape(x.shape)
    elif name == "taylor":
        result = _polynomial(x, np.asarray(params["coeffs"], dtype=np.float32))
    elif name == "taylor_centered":
        result = _polynomial(x - np.float32(0.5), np.asarray(params["coeffs"], dtype=np.float32))
    else:
        raise ValueError(f"Unsupported augmentation: {name!r}")
    return result.astype(np.float32)


def apply_recorded_chain(
    image: np.ndarray,
    *,
    chain_params: list[dict[str, object]],
    tissue_mask: np.ndarray,
    clip_range: tuple[float, float] | None,
) -> np.ndarray:
    result = np.abs(np.asarray(image)).astype(np.float32)
    for params in chain_params:
        result = _apply_operation(result, params, clip_range)
    return _normalize01_in_mask(result, np.asarray(tissue_mask) > 0.5)


def generate_augmentation_bank(
    target_image,
    tissue_mask,
    replay_json=DEFAULT_REPLAY_JSON,
    max_augmentations=None,
):
    """Apply the recorded augmentations; returns [augmentation, x, y, z]."""
    target = np.asarray(target_image)
    mask = np.asarray(tissue_mask) > 0.5
    if target.ndim != 3 or target.shape != mask.shape:
        raise ValueError("target_image and tissue_mask must have matching 3D shapes")
    mask = mask & (target != 0)

    recipes, clip_range = _load_recipes(Path(replay_json))
    if max_augmentations is not None:
        if max_augmentations <= 0:
            raise ValueError("max_augmentations must be positive")
        recipes = recipes[:max_augmentations]
    if not recipes:
        raise ValueError("augmentation recipe is empty")

    images = []
    for recipe in recipes:
        images.append(apply_recorded_chain(
            target,
            chain_params=recipe["params"],
            tissue_mask=mask,
            clip_range=clip_range,
        ))
    return np.stack(images)
