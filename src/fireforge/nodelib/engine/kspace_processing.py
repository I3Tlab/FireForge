import numpy as np


def acs_extract(kspace, acs_lines=24):
    """Extract up to acs_lines phase-encode lines around centered k-space DC."""
    if acs_lines <= 0:
        raise ValueError("acs_lines must be positive")
    pe_dim = kspace.shape[-2]
    acs_lines = min(acs_lines, pe_dim)
    start = pe_dim // 2 - acs_lines // 2
    return kspace[..., start : start + acs_lines, :]


def hanning_filter(kspace, filter_width):
    """Apply a Hanning window along the readout and phase-encode axes."""
    
    ro_dim = kspace.shape[-1]
    pe_dim = kspace.shape[-2]

    ro_window = np.hanning(int(ro_dim * filter_width))
    pe_window = np.hanning(int(pe_dim * filter_width))

    # Pad windows to full size and center them
    ro_full = np.ones(ro_dim)
    pe_full = np.ones(pe_dim)

    ro_start = (ro_dim - len(ro_window)) // 2
    pe_start = (pe_dim - len(pe_window)) // 2

    ro_full[ro_start : ro_start + len(ro_window)] = ro_window
    pe_full[pe_start : pe_start + len(pe_window)] = pe_window

    window = np.outer(pe_full, ro_full)
    return kspace * window


def kspace_mask(kspace, accel=4, acs=24):
    """Apply an acceleration mask to k-space, keeping a central ACS region."""
    
    mask = np.zeros(kspace.shape[-2], dtype=bool)
    mask[::accel] = True
    
    center = kspace.shape[-2] // 2
    acsStart = center - acs // 2
    
    mask[acsStart: acsStart+acs] = True
    
    mask_shape = (1, ) * (kspace.ndim - 2) + (len(mask), 1)
    
    return kspace * mask.reshape(mask_shape)


def remove_ro_oversampling(kspace, target_size=256):
    """Remove readout oversampling by cropping the center of k-space."""
    
    offset = int((kspace.shape[-1] - target_size) / 2)
    return kspace[..., offset: offset+target_size]


def zero_fill(kspace, pad_x=10, pad_y=10):
    """Add pad_x/readout and pad_y/phase samples while keeping DC centered."""
    if kspace.ndim < 2:
        raise ValueError("kspace must have at least two dimensions")
    if pad_x < 0 or pad_y < 0:
        raise ValueError("pad_x and pad_y must be non-negative")

    ny, nx = kspace.shape[-2:]
    # Align the old and new FFT centers, including odd-sized inputs/padding.
    before_y = (ny + pad_y) // 2 - ny // 2
    before_x = (nx + pad_x) // 2 - nx // 2
    pad_width = [(0, 0)] * (kspace.ndim - 2) + [
        (before_y, pad_y - before_y),
        (before_x, pad_x - before_x),
    ]
    return np.pad(kspace, pad_width, mode="constant")


def sampling_mask_apply(kspace, sampling_mask):
    """Zero k-space samples outside a [z, ky, kx] or [ky, kx] sampling mask."""
    data = np.asarray(kspace)
    mask = np.asarray(sampling_mask).astype(bool, copy=False)
    if data.ndim < 3 or mask.shape not in (data.shape[1:], data.shape[-2:]):
        raise ValueError(
            f"sampling_mask shape {mask.shape} must match the k-space spatial shape "
            f"{data.shape[1:]} or its last two axes {data.shape[-2:]}"
        )
    return data * mask[np.newaxis, ...]


def sampling_mask_generate(kspace, acceleration=4, acs_lines=24, pattern="uniform",
                           density_power=2.0, seed=0):
    """Generate a phase-encode (ky) undersampling mask matching the k-space spatial shape.

    Every readout (kx) sample of a selected ky line is sampled, the central acs_lines
    are always sampled, and the same ky pattern is used for every slice. "uniform"
    takes every acceleration-th line counted from the k-space centre; "variable_density"
    draws ceil(ny / acceleration) lines in total with probability (1 - |ky| / ky_max) ** density_power.
    """
    data = np.asarray(kspace)
    if data.ndim < 3:
        raise ValueError("kspace must have shape [coil, ky, kx] or [coil, z, ky, kx]")
    acceleration = int(acceleration)
    acs_lines = int(acs_lines)
    ny = data.shape[-2]
    if acceleration < 1:
        raise ValueError("acceleration must be at least 1")
    if not 0 <= acs_lines <= ny:
        raise ValueError(f"acs_lines must be between 0 and {ny}")
    if float(density_power) < 0:
        raise ValueError("density_power must be non-negative")

    center = ny // 2
    lines = np.zeros(ny, dtype=bool)
    lines[center - acs_lines // 2:center - acs_lines // 2 + acs_lines] = True
    if pattern == "uniform":
        lines[(np.arange(ny) - center) % acceleration == 0] = True
    elif pattern == "variable_density":
        remaining = int(np.ceil(ny / acceleration)) - int(lines.sum())
        candidates = np.flatnonzero(~lines)
        if remaining > 0 and candidates.size:
            distance = np.abs(candidates - center) / max(center, 1)
            weights = np.clip(1.0 - distance, 1e-6, None) ** float(density_power)
            rng = np.random.default_rng(int(seed))
            chosen = rng.choice(candidates, size=min(remaining, candidates.size),
                                replace=False, p=weights / weights.sum())
            lines[chosen] = True
    else:
        raise ValueError("pattern must be 'uniform' or 'variable_density'")

    spatial = data.shape[1:]
    return np.broadcast_to(lines[:, np.newaxis], spatial).copy()


def kspace_zero_pad(kspace, size_y=0, size_x=0):
    """Zero-pad the last two axes to (size_y, size_x), keeping the k-space centre at n // 2.

    A size of 0 keeps that axis unchanged.
    """
    data = np.asarray(kspace)
    if data.ndim < 2:
        raise ValueError("kspace must have at least two dimensions")
    pad_width = [(0, 0)] * (data.ndim - 2)
    for axis, size in ((-2, int(size_y)), (-1, int(size_x))):
        current = data.shape[axis]
        target = current if size == 0 else size
        if target < current:
            raise ValueError(
                f"target size {target} is smaller than the current size {current}; "
                "use kspace_center_crop instead"
            )
        before = target // 2 - current // 2
        pad_width.append((before, target - current - before))
    return np.pad(data, pad_width, mode="constant")


def kspace_center_crop(kspace, size_y=24, size_x=0):
    """Crop the central (size_y, size_x) region of the last two axes.

    The k-space centre stays at n // 2, so this is the exact inverse of kspace_zero_pad.
    A size of 0 keeps that axis unchanged.
    """
    data = np.asarray(kspace)
    if data.ndim < 2:
        raise ValueError("kspace must have at least two dimensions")
    index = [slice(None)] * (data.ndim - 2)
    for axis, size in ((-2, int(size_y)), (-1, int(size_x))):
        current = data.shape[axis]
        target = current if size == 0 else size
        if not 0 < target <= current:
            raise ValueError(f"crop size {target} must be between 1 and {current}")
        start = current // 2 - target // 2
        index.append(slice(start, start + target))
    return data[tuple(index)].copy()
