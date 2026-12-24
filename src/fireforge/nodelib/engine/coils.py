import numpy as np

from fireforge.nodelib.engine.bart_engine import (
    as_bart_kspace,
    from_bart_kspace,
    run_bart,
)

def espirit(kspace, kernel_size=6, threshold=0.02, num_maps=1):
    """Estimate coil sensitivity maps using ESPIRiT (via BART)."""
    
    kspace = np.asarray(kspace)

    if int(kspace.shape[0]) == 1:
        return np.ones(kspace.shape, dtype=np.complex64)
    
    def espirit_2d(k2d: np.ndarray) -> np.ndarray:
        kspace_bart = np.transpose(k2d, (2, 1, 0))[:, :, np.newaxis, :]

        csm_bart = run_bart(
            1,
            f"ecalib -g -m {num_maps} -r {kernel_size} -c {threshold}",
            kspace_bart,
        )

        if csm_bart.ndim != 4:
            raise ValueError(f"Unexpected ESPIRiT output shape: {csm_bart.shape}")

        csm_bart = csm_bart[:, :, 0, :]
        csm = np.transpose(csm_bart, (2, 1, 0))
        return np.asarray(csm, dtype=np.complex64)

    if kspace.ndim == 3:
        return espirit_2d(kspace)

    if kspace.ndim == 4:
        n_coil, nz, ny, nx = kspace.shape
        csm = np.zeros((n_coil, nz, ny, nx), dtype=np.complex64)

        for s in range(nz):
            csm[:, s, :, :] = espirit_2d(kspace[:, s, :, :])

        return csm

    raise ValueError(f"Expected 3D or 4D k-space, got {kspace.ndim}D")


def walsh_sensitivity_estimate(
    calibration_kspace, calibration_size=24, block_size=20
):
    """Estimate sensitivity maps with BART ``walsh`` and ``ecaltwo``."""
    calibration_size = int(calibration_size)
    block_size = int(block_size)
    if calibration_size <= 0:
        raise ValueError("calibration_size must be positive")
    if block_size <= 0:
        raise ValueError("block_size must be positive")

    data = np.asarray(calibration_kspace)
    if data.ndim == 3:
        slices = [data]
        squeezed = True
    elif data.ndim == 4:
        slices = [data[:, z] for z in range(data.shape[1])]
        squeezed = False
    else:
        raise ValueError(
            "calibration_kspace must have shape [coil, ky, kx] or "
            f"[coil, z, ky, kx], got {data.shape}"
        )

    maps = []
    command = (
        f"walsh -r {calibration_size}:{calibration_size}:1 "
        f"-b {block_size}:{block_size}:1"
    )
    for slice_data in slices:
        bart_input, _ = as_bart_kspace(slice_data, "calibration_kspace")
        covariance_maps = run_bart(1, command, bart_input)
        ky, kx = slice_data.shape[-2:]
        bart_maps = run_bart(1, f"ecaltwo -m 1 {kx} {ky} 1", covariance_maps)
        maps.append(from_bart_kspace(bart_maps, True, "Walsh sensitivity output"))

    if squeezed:
        return maps[0]
    return np.stack(maps, axis=1)
def coil_combine(coil_img, csm):
    """Combine multi-coil images using coil sensitivity maps."""
    
    numerator = np.sum(coil_img * np.conj(csm), axis=0)
    denominator = np.sum(np.abs(csm) ** 2, axis=0)
    denominator[denominator == 0] = 1e-12
    return numerator / denominator


def coil_reduction(coil_img, n_coils=15):
    """Reduce the number of coils by keeping the highest-energy ones."""
    
    coil_energy = np.mean(np.abs(coil_img), axis=tuple(range(1, coil_img.ndim)))
    keep_idx = np.argsort(coil_energy)[::-1][:n_coils]
    keep_idx = np.sort(keep_idx)
    return coil_img[keep_idx, ...]


def coil_sensitivity_normalize(csm):
    """Scale sensitivity maps to unit root-sum-of-squares over coils; zero where all coils are zero."""
    maps = np.asarray(csm)
    norm = np.sqrt(np.sum(np.abs(maps) ** 2, axis=0, keepdims=True))
    safe = np.where(norm > 0, norm, 1)
    return np.where(norm > 0, maps / safe, 0).astype(maps.dtype, copy=False)


def coil_sensitivity_smooth(csm, sigma=1.0):
    """Gaussian-smooth each coil map in-plane, renormalize, and keep the original map support."""
    from scipy.ndimage import gaussian_filter

    maps = np.asarray(csm)
    sigma = float(sigma)
    if sigma < 0:
        raise ValueError("sigma must be non-negative")
    if maps.ndim < 3:
        raise ValueError("csm must have shape [coil, ky, kx] or [coil, z, ky, kx]")
    support = np.sum(np.abs(maps) ** 2, axis=0, keepdims=True) > 0
    if sigma > 0:
        sigmas = (0,) * (maps.ndim - 2) + (sigma, sigma)
        maps = (gaussian_filter(maps.real, sigmas) + 1j * gaussian_filter(maps.imag, sigmas)).astype(maps.dtype)
    return np.where(support, coil_sensitivity_normalize(maps), 0).astype(maps.dtype, copy=False)


def adaptive_coil_combine(coil_img, block_size=7, iterations=8):
    """Walsh adaptive coil combination; returns the combined image and unit-norm sensitivity maps.

    For each pixel the dominant eigenvector of the coil correlation matrix over a
    block_size x block_size neighbourhood is the sensitivity estimate, found by power
    iteration seeded with the pixel's own coil vector. Slices are processed one at a
    time, so peak memory is about ky * kx * coil**2 * 8 bytes. Phases are referenced
    to the coil with the most energy, so the combined image keeps that coil's phase.
    """
    from scipy.ndimage import uniform_filter

    data = np.asarray(coil_img)
    if data.ndim not in (3, 4):
        raise ValueError("coil_img must have shape [coil, ky, kx] or [coil, z, ky, kx]")
    block_size = int(block_size)
    iterations = int(iterations)
    if block_size < 1:
        raise ValueError("block_size must be positive")
    if iterations < 1:
        raise ValueError("iterations must be positive")

    squeezed = data.ndim == 3
    volume = data[:, np.newaxis] if squeezed else data
    n_coils = volume.shape[0]
    reference = int(np.argmax(np.sum(np.abs(volume) ** 2, axis=(1, 2, 3))))
    dtype = np.complex64 if data.dtype in (np.dtype(np.complex64), np.dtype(np.float32)) else np.complex128
    maps = np.empty(volume.shape, dtype=dtype)

    for z in range(volume.shape[1]):
        coils_z = volume[:, z].astype(np.complex64, copy=False)
        correlation = np.empty(coils_z.shape[1:] + (n_coils, n_coils), dtype=np.complex64)
        for i in range(n_coils):
            for j in range(i, n_coils):
                product = coils_z[i] * np.conj(coils_z[j])
                value = uniform_filter(product.real, block_size) + 1j * uniform_filter(product.imag, block_size)
                correlation[..., i, j] = value
                correlation[..., j, i] = np.conj(value)

        vector = np.moveaxis(coils_z, 0, -1)[..., np.newaxis]
        for _ in range(iterations):
            vector = correlation @ vector
            vector /= np.maximum(np.linalg.norm(vector, axis=-2, keepdims=True), np.finfo(np.float32).tiny)
        slice_maps = np.moveaxis(vector[..., 0], -1, 0)
        phase = slice_maps[reference] / np.maximum(np.abs(slice_maps[reference]), np.finfo(np.float32).tiny)
        maps[:, z] = slice_maps * np.conj(phase)[np.newaxis, ...]

    image = np.sum(np.conj(maps) * volume, axis=0).astype(dtype, copy=False)
    return (image[0], maps[:, 0]) if squeezed else (image, maps)
