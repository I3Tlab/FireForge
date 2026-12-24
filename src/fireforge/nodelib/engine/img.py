import logging

import numpy as np
from scipy.ndimage import binary_dilation, gaussian_filter
from scipy.ndimage import label as connected_components


_LABEL_LEVELS = np.asarray((1.0, 0.70, 0.85, 0.60, 0.925, 0.775), dtype=np.float32)


def _display_scale(img):
    """Robustly scale a real-valued image magnitude to [0, 1]."""

    magnitude = np.abs(np.asarray(img))
    low_val, high_val = np.percentile(magnitude, (5, 95))
    if high_val <= low_val:
        return np.ones(magnitude.shape, dtype=np.float32) if high_val > 0 else np.zeros(
            magnitude.shape, dtype=np.float32
        )
    return np.clip((magnitude - low_val) / (high_val - low_val), 0, 1).astype(
        np.float32, copy=False
    )


def _label_boundaries(labels):
    """Return foreground pixels that touch background or another label."""

    boundary = np.zeros(labels.shape, dtype=bool)
    # MRD images are displayed slice-by-slice, so a 3D volume should show an
    # in-plane contour rather than highlighting voxels solely because the
    # segmentation changes in the neighboring slice.
    axes = range(labels.ndim) if labels.ndim == 2 else range(1, labels.ndim)
    for axis in axes:
        size = labels.shape[axis]
        if size <= 1:
            continue

        lower = [slice(None)] * labels.ndim
        upper = [slice(None)] * labels.ndim
        lower[axis] = slice(0, -1)
        upper[axis] = slice(1, None)
        lower = tuple(lower)
        upper = tuple(upper)

        changed = labels[lower] != labels[upper]
        boundary[lower] |= changed & (labels[lower] > 0)
        boundary[upper] |= changed & (labels[upper] > 0)

        first = [slice(None)] * labels.ndim
        last = [slice(None)] * labels.ndim
        first[axis] = 0
        last[axis] = -1
        first = tuple(first)
        last = tuple(last)
        boundary[first] |= labels[first] > 0
        boundary[last] |= labels[last] > 0
    return boundary


def _outline(labels, line_width, halo):
    """Return in-plane (line, halo) masks for drawing label boundaries.

    The line is the label boundary grown inward-and-outward to ``line_width``
    pixels; the halo is a one-pixel ring around it, drawn black so the white
    line stays visible on bright tissue in a grayscale display.
    """
    line = _label_boundaries(labels)
    structure = np.ones((3, 3), dtype=bool)
    if labels.ndim == 3:
        structure = structure[np.newaxis]
    if line_width > 1:
        line = binary_dilation(line, structure=structure, iterations=line_width - 1)
    ring = binary_dilation(line, structure=structure) & ~line if halo else np.zeros_like(line)
    return line, ring


def _parse_labels(labels):
    """Parse a comma-separated list of class IDs; empty means all labels."""

    if labels is None or (isinstance(labels, str) and not labels.strip()):
        return None
    if isinstance(labels, str):
        labels = labels.replace(";", ",").split(",")
    try:
        return sorted({int(str(value).strip()) for value in labels if str(value).strip()})
    except ValueError as error:
        raise ValueError(f"labels must be comma-separated class IDs; received {labels!r}.") from error


def _keep_largest(labels, scope):
    """Keep the largest connected component of each class.

    ``scope`` is ``"volume"`` (components connected across slices) or
    ``"slice"`` (each slice on its own); ``"off"`` returns the labels unchanged.
    """
    if scope == "off":
        return labels
    if scope not in {"slice", "volume"}:
        raise ValueError(f"keep_largest must be 'off', 'slice' or 'volume'; received {scope!r}.")
    planes = [labels] if scope == "volume" or labels.ndim == 2 else list(labels)
    out = np.zeros_like(labels)
    outputs = [out] if scope == "volume" or labels.ndim == 2 else list(out)
    for plane, target in zip(planes, outputs):
        structure = np.ones((3,) * plane.ndim, dtype=bool)
        for class_id in np.unique(plane[plane > 0]):
            components, count = connected_components(plane == class_id, structure=structure)
            if count:
                sizes = np.bincount(components.ravel())
                sizes[0] = 0
                target[components == np.argmax(sizes)] = class_id
    return out


def combine_mask_image(img, mask, mode="contour", alpha=0.55, background_dim=0.75,
                       line_width=1, halo=False, labels="", keep_largest="off"):
    """Combine an image and categorical mask into a scalar display volume.

    ``masked`` retains the original magnitude inside foreground labels.
    ``overlay`` blends foreground labels with deterministic grayscale levels.
    ``contour`` blends only label boundaries with white. The latter two modes
    return float32 values in [0, 1], suitable for FireForge's image formatter.
    ``line_width`` (pixels) and ``halo`` (a black ring around each line) keep
    boundaries visible on displays without colour; ``overlay`` also draws the
    boundaries when ``line_width`` > 0. ``labels`` (comma-separated class IDs,
    e.g. ``"2,4"``) restricts the display to those classes; empty shows all. ``keep_largest``
    (``"off"``, ``"slice"`` or ``"volume"``) drops all but the largest connected
    component of each displayed class, removing isolated islands.
    """

    image = np.asarray(img)
    labels_array = np.asarray(mask)
    if image.ndim not in (2, 3):
        raise ValueError(
            f"Mask/image combination expects [y, x] or [z, y, x], got {image.shape}."
        )
    if labels_array.shape != image.shape:
        raise ValueError(
            f"Image and mask shapes must match, got {image.shape} and {labels_array.shape}."
        )
    if not np.all(np.isfinite(image)):
        raise ValueError("Image contains NaN or infinite values.")
    if np.iscomplexobj(labels_array) or not np.all(np.isfinite(labels_array)):
        raise ValueError("Mask must contain finite, real-valued class IDs.")

    rounded_labels = np.rint(labels_array)
    if not np.allclose(labels_array, rounded_labels, rtol=0, atol=1e-6):
        raise ValueError("Mask contains non-integer class IDs.")
    if np.any(rounded_labels < 0):
        raise ValueError("Mask contains negative class IDs.")
    keep = _parse_labels(labels)
    labels = rounded_labels.astype(np.int64, copy=False)
    if keep is not None:
        labels = np.where(np.isin(labels, keep), labels, 0)
    labels = _keep_largest(labels, keep_largest)

    if mode not in {"overlay", "contour", "masked"}:
        raise ValueError(f"Unknown mask/image combination mode: {mode!r}.")
    alpha = float(alpha)
    background_dim = float(background_dim)
    if not np.isfinite(alpha) or not 0 <= alpha <= 1:
        raise ValueError(f"alpha must be between 0 and 1; received {alpha}.")
    if not np.isfinite(background_dim) or not 0 <= background_dim <= 1:
        raise ValueError(
            "background_dim must be between 0 and 1; "
            f"received {background_dim}."
        )

    line_width = int(line_width)
    if line_width < 0:
        raise ValueError(f"line_width must be non-negative; received {line_width}.")

    magnitude = np.abs(image)
    foreground = labels > 0
    if mode == "masked":
        return np.where(foreground, magnitude, 0)
    if not np.any(foreground):
        logging.warning("Mask is empty; the display shows the image without segmentation.")

    base = _display_scale(magnitude)
    combined = base * background_dim
    if mode == "overlay":
        label_levels = _LABEL_LEVELS[(labels[foreground] - 1) % len(_LABEL_LEVELS)]
        combined[foreground] = (
            (1 - alpha) * combined[foreground] + alpha * label_levels
        )
        if line_width == 0:
            return combined.astype(np.float32, copy=False)
        line, ring = _outline(labels, line_width, halo)
        combined[ring] = 0
        combined[line] = 1
        return combined.astype(np.float32, copy=False)

    line, ring = _outline(labels, max(1, line_width), halo)
    combined[ring] = (1 - alpha) * combined[ring]
    combined[line] = (1 - alpha) * combined[line] + alpha
    return combined.astype(np.float32, copy=False)


def auto_scale(img, low_pct=1, high_pct=99):
    """Scale image intensities to [0, 1] using percentile clipping."""
    if not 0 <= low_pct < high_pct <= 100:
        raise ValueError("percentiles must satisfy 0 <= low_pct < high_pct <= 100")
    image = np.asarray(img)
    image = image.astype(np.result_type(image.dtype, np.float32), copy=False)
    magnitude = np.abs(image)
    low_val, high_val = np.percentile(magnitude, (low_pct, high_pct))
    if high_val == low_val:
        return np.zeros_like(magnitude)
    return np.clip((magnitude - low_val) / (high_val - low_val), 0, 1)


def crop(img, width=512, height=512):
    """Center-crop the last two axes, limited to the available image size."""
    if img.ndim < 2:
        raise ValueError("img must have at least two dimensions")
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive")
    height = min(height, img.shape[-2])
    width = min(width, img.shape[-1])
    y0 = (img.shape[-2] - height) // 2
    x0 = (img.shape[-1] - width) // 2
    return img[..., y0 : y0 + height, x0 : x0 + width]


def gaussian_blur(img, sigma=0.5):
    """Apply a Gaussian blur to the magnitude of an image."""
    
    return gaussian_filter(np.abs(img), sigma=sigma)


def invert_contrast(img):
    """Invert the contrast of an image (max - img)."""
    
    return img.max() - img


def minmax_norm(img):
    """Normalize intensities to [0, 1], returning zeros for constant images."""
    image = np.asarray(img)
    # Promote before subtraction to avoid overflow in integer image types.
    image = image.astype(np.result_type(image.dtype, np.float32), copy=False)
    low_val, high_val = np.min(image), np.max(image)
    if high_val == low_val:
        return np.zeros_like(image)
    return (image - low_val) / (high_val - low_val)


def threshold(img, mode="above", cutoff=0.01):
    """Threshold an image, zeroing values above or below a cutoff."""
    
    if mode == "below":
        return np.where(np.abs(img) < cutoff, 0, img)
    return np.where(np.abs(img) > cutoff, 0, img)


def window_level(img, auto=True, center=0.5, width=1.0):
    """Apply window/level intensity scaling."""
    
    if auto:
        lo_val = np.percentile(np.abs(img), 5)
        hi_val = np.percentile(np.abs(img), 95)
    else:
        lo_val = center - width / 2
        hi_val = center + width / 2
    return np.clip((np.abs(img) - lo_val) / (hi_val - lo_val + 1e-12), 0, 1)
