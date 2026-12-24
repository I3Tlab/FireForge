from numbers import Integral, Real

import numpy as np

try:
    from pygrappa import mdgrappa
except ImportError:
    mdgrappa = None

from fireforge.nodelib.engine.bart_engine import (
    as_bart_kspace,
    as_bart_noise,
    from_bart_kspace,
    from_bart_matrix,
    run_bart,
)


def _centered_fft(array, axes, inverse=False):
    value = np.asarray(array)
    if value.ndim < len(axes):
        raise ValueError(f"input must have at least {len(axes)} dimensions, got {value.ndim}")
    transform = np.fft.ifftn if inverse else np.fft.fftn
    result = transform(np.fft.ifftshift(value, axes=axes), axes=axes, norm="ortho")
    result = np.fft.fftshift(result, axes=axes)
    dtype = (
        np.complex64
        if value.dtype in (np.dtype(np.float32), np.dtype(np.complex64))
        else np.complex128
    )

    return result.astype(dtype, copy=False)


def fft1c(array):
    """Centered, orthonormal one-dimensional forward FFT."""
    return _centered_fft(array, axes=(-1,))


def fft2c(array):
    """Centered, orthonormal two-dimensional forward FFT."""
    return _centered_fft(array, axes=(-2, -1))


def fft3c(array):
    """Centered, orthonormal three-dimensional forward FFT."""
    return _centered_fft(array, axes=(-3, -2, -1))


def ifft1c(array):
    """Centered, orthonormal one-dimensional inverse FFT."""
    return _centered_fft(array, axes=(-1,), inverse=True)


def ifft2c(array):
    """Centered, orthonormal two-dimensional inverse FFT."""
    return _centered_fft(array, axes=(-2, -1), inverse=True)


def ifft3c(array):
    """Centered, orthonormal three-dimensional inverse FFT."""
    return _centered_fft(array, axes=(-3, -2, -1), inverse=True)


def fft(img):
    """2D forward FFT."""
    
    return np.fft.fft2(img, axes=(-2, -1))

def _as_volume(array, name):
    value = np.asarray(array)
    if value.ndim == 3:
        return value[:, np.newaxis, ...], True
    if value.ndim == 4:
        return value, False
    raise ValueError(
        f"{name} must have shape [coil, ky, kx] or [coil, z, ky, kx], "
        f"got {value.shape}"
    )


def _as_spatial_volume(array, name):
    value = np.asarray(array)
    if value.ndim == 2:
        return value[np.newaxis, ...], True
    if value.ndim == 3:
        return value, False
    raise ValueError(f"{name} must have shape [ky, kx] or [z, ky, kx], got {value.shape}")


def sense_forward(img, csm, sampling_mask):
    """Apply the slice-wise Cartesian SENSE forward operator."""
    image, image_squeezed = _as_spatial_volume(img, "img")
    sensitivities, _ = _as_volume(csm, "csm")
    mask, _ = _as_spatial_volume(sampling_mask, "sampling_mask")

    if sensitivities.shape[1:] != image.shape:
        raise ValueError("csm spatial dimensions must match img")
    if mask.shape != image.shape:
        raise ValueError("sampling_mask dimensions must match img")

    coil_images = sensitivities * image[np.newaxis, ...]
    encoded = fft2c(coil_images) * mask.astype(bool, copy=False)[np.newaxis, ...]
    return encoded[:, 0] if image_squeezed else encoded


def sense_adjoint(kspace, csm, sampling_mask):
    """Apply the slice-wise Cartesian SENSE adjoint operator."""
    data, data_squeezed = _as_volume(kspace, "kspace")
    sensitivities, _ = _as_volume(csm, "csm")
    mask, _ = _as_spatial_volume(sampling_mask, "sampling_mask")

    if sensitivities.shape != data.shape:
        raise ValueError("csm dimensions must match kspace")
    if mask.shape != data.shape[1:]:
        raise ValueError("sampling_mask dimensions must match kspace spatial dimensions")

    masked = data * mask.astype(bool, copy=False)[np.newaxis, ...]
    image = np.sum(np.conj(sensitivities) * ifft2c(masked), axis=0)
    return image[0] if data_squeezed else image



def data_consistency(
    predicted_kspace,
    acquired_kspace,
    sampling_mask,
    mode="hard",
    weight=1.0,
):
    """Enforce hard or softly weighted agreement with acquired k-space."""
    predicted = np.asarray(predicted_kspace)
    acquired = np.asarray(acquired_kspace)
    if predicted.shape != acquired.shape:
        raise ValueError("predicted_kspace and acquired_kspace must have equal shapes")

    mask = np.asarray(sampling_mask, dtype=bool)
    try:
        mask = np.broadcast_to(mask, predicted.shape)
    except ValueError as error:
        raise ValueError(
            "sampling_mask must be broadcast-compatible with k-space"
        ) from error

    if mode == "hard":
        return np.where(mask, acquired, predicted)
    if mode != "soft":
        raise ValueError("mode must be 'hard' or 'soft'")
    if not 0.0 <= weight <= 1.0:
        raise ValueError("weight must be in [0, 1] for soft data consistency")
    return predicted + weight * mask * (acquired - predicted)


def whitening(kspace, noise, normalize=False):
    """Whiten multi-coil data and return BART's matrix and covariance."""
    data = np.asarray(kspace)
    if data.ndim not in (3, 4):
        raise ValueError(
            "kspace must have shape [coil, ky, kx] or [coil, z, ky, kx]"
        )
    samples = np.asarray(noise)
    if samples.ndim != 2 or samples.shape[1] < 2:
        raise ValueError("noise must have shape [coil, sample] with at least two samples")
    if data.shape[0] != samples.shape[0]:
        raise ValueError("kspace and noise coil counts differ")

    bart_data, squeezed = as_bart_kspace(data)
    bart_noise = as_bart_noise(samples)
    command = "whiten -n" if bool(normalize) else "whiten"
    result = run_bart(3, command, bart_data, bart_noise)
    if not isinstance(result, (tuple, list)) or len(result) != 3:
        raise ValueError("BART whiten did not return data, matrix, and covariance")
    return (
        from_bart_kspace(result[0], squeezed, "whitened k-space"),
        from_bart_matrix(result[1], "whitening matrix"),
        from_bart_matrix(result[2], "noise covariance"),
    )


def calibration_select(kspace, reference_kspace, sampling_mask, reference_mask):
    kspace_array = np.asarray(kspace)
    if reference_kspace is not None:
        calibration = np.asarray(reference_kspace)
        if calibration.shape != kspace_array.shape:
            raise ValueError("reference_kspace must use the full imaging k-space shape")
        if reference_mask is None:
            mask = np.any(np.abs(calibration) > 0, axis=0)
        else:
            mask = np.asarray(reference_mask, dtype=bool)
        source = "reference"
    else:
        mask = np.asarray(sampling_mask, dtype=bool)
        spatial_mask, squeezed = _as_spatial_volume(mask, "sampling_mask")
        line_mask = np.all(spatial_mask, axis=-1)
        calibration_mask = np.zeros_like(spatial_mask)
        for z, lines in enumerate(line_mask):
            center = lines.size // 2
            if not lines[center]:
                raise ValueError("the k-space center is not fully sampled")
            start = center
            stop = center + 1
            while start > 0 and lines[start - 1]:
                start -= 1
            while stop < lines.size and lines[stop]:
                stop += 1
            calibration_mask[z, start:stop, :] = True
        mask = calibration_mask[0] if squeezed else calibration_mask
        calibration = kspace_array * mask[np.newaxis, ...]
        source = "embedded"

    if not np.any(mask):
        raise ValueError("calibration data is empty")
    return calibration, np.asarray(mask, dtype=bool), source


def remove_ro_oversampling(kspace, mrd_header):
    array = np.asarray(kspace)
    try:
        encoded_x = int(mrd_header.encoding[0].encodedSpace.matrixSize.x)
        recon_x = int(mrd_header.encoding[0].reconSpace.matrixSize.x)
    except (AttributeError, IndexError, TypeError, ValueError) as error:
        raise ValueError("unable to read encoded/reconstruction readout sizes") from error
    if encoded_x != array.shape[-1]:
        raise ValueError(f"encoded readout {encoded_x} does not match array width {array.shape[-1]}")
    if recon_x <= 0 or recon_x > encoded_x:
        raise ValueError("reconstruction readout must be positive and no larger than encoded readout")
    if recon_x == encoded_x:
        return array.copy()

    readout_image = np.fft.fftshift(
        np.fft.ifft(np.fft.ifftshift(array, axes=-1), axis=-1, norm="ortho"),
        axes=-1,
    )
    start = (encoded_x - recon_x) // 2
    cropped = readout_image[..., start : start + recon_x]
    return np.fft.fftshift(
        np.fft.fft(np.fft.ifftshift(cropped, axes=-1), axis=-1, norm="ortho"),
        axes=-1,
    ).astype(array.dtype, copy=False)


def _crop_readout_aligned(array, encoded_x, recon_x, name):
    if array is None:
        return None
    value = np.asarray(array)
    if value.shape[-1] != encoded_x:
        raise ValueError(name + ' width does not match encoded readout')
    start = (encoded_x - recon_x) // 2
    return value[..., start:start + recon_x].copy()


def remove_ro_oversampling_inputs(
    kspace, reference_kspace, sampling_mask, reference_mask, mrd_header,
):
    '''Transform the spatially aligned outputs of input_recon together.'''
    cropped_kspace = remove_ro_oversampling(kspace, mrd_header)
    encoded_x = np.asarray(kspace).shape[-1]
    recon_x = cropped_kspace.shape[-1]
    reference = None if reference_kspace is None else remove_ro_oversampling(
        reference_kspace, mrd_header
    )
    return (
        cropped_kspace,
        reference,
        _crop_readout_aligned(sampling_mask, encoded_x, recon_x, 'sampling_mask'),
        _crop_readout_aligned(reference_mask, encoded_x, recon_x, 'reference_mask'),
    )


def coil_compress_svd(kspace, calibration_kspace, n_coils=0):
    """Compute and apply an SVD coil transform with BART cc/ccapply."""
    data = np.asarray(kspace)
    calibration = np.asarray(calibration_kspace)
    if data.ndim not in (3, 4) or calibration.ndim != data.ndim:
        raise ValueError("kspace and calibration_kspace must both be 3D or 4D")
    if data.shape[0] != calibration.shape[0]:
        raise ValueError("imaging and calibration coil counts differ")
    if data.shape[1:] != calibration.shape[1:]:
        raise ValueError("imaging and calibration spatial dimensions differ")
    if not np.any(np.abs(calibration)):
        raise ValueError("calibration_kspace contains no samples")
    keep = int(n_coils)
    if keep < 0 or keep > data.shape[0]:
        raise ValueError("n_coils must be between 0 and the input coil count")
    if keep == 0:
        keep = data.shape[0]

    bart_data, data_squeezed = as_bart_kspace(data)
    bart_calibration, calibration_squeezed = as_bart_kspace(
        calibration, "calibration_kspace"
    )
    matrix = run_bart(1, "cc -S -M -A", bart_calibration)
    command = f"ccapply -S -p {keep}"
    compressed_data = run_bart(1, command, bart_data, matrix)
    compressed_calibration = run_bart(1, command, bart_calibration, matrix)
    matrix_array = from_bart_matrix(matrix, "coil compression matrix")
    return (
        from_bart_kspace(compressed_data, data_squeezed, "compressed k-space"),
        from_bart_kspace(
            compressed_calibration,
            calibration_squeezed,
            "compressed calibration k-space",
        ),
        matrix_array[:, :keep],
    )


def _grappa_calibration_patch(calibration, calibration_mask, slice_index):
    """Extract and validate the fully sampled rectangular calibration region."""
    coordinates = np.argwhere(calibration_mask)
    if coordinates.size == 0:
        raise ValueError(f"slice {slice_index} has no calibration samples")

    (y_start, x_start), (y_stop, x_stop) = (
        coordinates.min(axis=0), coordinates.max(axis=0) + 1
    )
    patch_mask = calibration_mask[y_start:y_stop, x_start:x_stop]
    if not np.all(patch_mask):
        raise ValueError(
            f"slice {slice_index} calibration samples must form one fully "
            "sampled rectangular region"
        )
    return calibration[:, y_start:y_stop, x_start:x_stop]


def grappa_recon(kspace, calibration_kspace, sampling_mask, calibration_mask,
                 kernel_height=5, kernel_width=5, regularization=0.01):
    """Reconstruct Cartesian k-space with :func:`pygrappa.mdgrappa`."""
    if mdgrappa is None:
        raise RuntimeError("GRAPPA reconstruction requires pygrappa")

    data, squeezed = _as_volume(kspace, "kspace")
    calibration, _ = _as_volume(calibration_kspace, "calibration_kspace")
    mask, _ = _as_spatial_volume(sampling_mask, "sampling_mask")
    cal_mask, _ = _as_spatial_volume(calibration_mask, "calibration_mask")
    if data.shape != calibration.shape:
        raise ValueError("kspace and calibration_kspace shapes must match")
    if mask.shape != data.shape[1:] or cal_mask.shape != data.shape[1:]:
        raise ValueError("sampling and calibration masks must match k-space")
    if kernel_height <= 0 or kernel_width <= 0:
        raise ValueError("kernel dimensions must be positive")
    if regularization < 0:
        raise ValueError("regularization must be non-negative")

    output = np.empty_like(data)
    for z in range(data.shape[1]):
        slice_data = data[:, z]
        slice_mask = mask[z]
        if np.all(slice_mask):
            output[:, z] = slice_data
            continue

        undersampled = np.where(slice_mask[np.newaxis, ...], slice_data, 0).copy()

        # mdgrappa infers the sampling pattern from coil zero. Preserve the
        # explicit FireForge mask even when a genuinely acquired sample is zero.
        zero_markers = slice_mask & (np.abs(undersampled[0]) == 0)
        if np.any(zero_markers):
            real_dtype = np.empty((), dtype=undersampled.dtype).real.dtype
            undersampled[0, zero_markers] = np.finfo(real_dtype).tiny

        calib = _grappa_calibration_patch(calibration[:, z], cal_mask[z], z)
        reconstructed = mdgrappa(
            undersampled,
            calib=calib,
            kernel_size=(int(kernel_height), int(kernel_width)),
            coil_axis=0,
            lamda=float(regularization),
            ret_weights=False,
        )
        reconstructed = np.asarray(reconstructed, dtype=data.dtype)
        reconstructed[:, slice_mask] = slice_data[:, slice_mask]
        output[:, z] = reconstructed

    return output[:, 0] if squeezed else output


def _to_bart_2d(kspace):
    # FireForge [coil, ky, kx] -> BART [kx, ky, 1, coil]
    return np.transpose(kspace, (2, 1, 0))[:, :, np.newaxis, :]


def _from_bart_csm_2d(csm):
    value = np.asarray(csm)
    if value.ndim < 4:
        raise ValueError(f"unexpected BART sensitivity shape {value.shape}")
    value = value[:, :, 0, ...]
    if value.ndim == 3:
        return np.transpose(value, (2, 1, 0))
    maps = np.transpose(value, (2, 3, 1, 0))
    return maps[:, 0] if maps.shape[1] == 1 else maps


def _from_bart_eigenvalues_2d(eigenvalues):
    value = np.squeeze(np.asarray(eigenvalues))
    if value.ndim == 2:
        return np.transpose(value, (1, 0))
    if value.ndim == 3:
        return np.transpose(value, (2, 1, 0))
    raise ValueError(f"unexpected BART eigenvalue shape {np.asarray(eigenvalues).shape}")


def espirit_calibration(
    calibration_kspace,
    kernel_size=6,
    threshold=0.02,
    crop=0.8,
    num_maps=1,
):
    volume, squeezed = _as_volume(calibration_kspace, "calibration_kspace")
    maps = []
    eigenvalues = []
    command = (
        f"ecalib -g -m {int(num_maps)} -k {int(kernel_size)} "
        f"-t {float(threshold)} -c {float(crop)}"
    )
    for z in range(volume.shape[1]):
        result = run_bart(2, command, _to_bart_2d(volume[:, z]))
        if not isinstance(result, (tuple, list)) or len(result) != 2:
            raise ValueError("BART ecalib did not return sensitivity and eigenvalue outputs")
        maps.append(_from_bart_csm_2d(result[0]))
        eigenvalues.append(_from_bart_eigenvalues_2d(result[1]))
    csm = np.stack(maps, axis=1)
    eig = np.stack(eigenvalues, axis=0)
    return (csm[:, 0], eig[0]) if squeezed else (csm, eig)


def compressed_sensing(
    kspace, csm, sampling_mask, wavelet_weight=0.001, tv_weight=0.0,
    iterations=100, gpu=False,
):
    """Reconstruct Cartesian slices using BART PICS with wavelet/TV penalties.

    Inputs use [coil, ky, kx] or [coil, slice, ky, kx], with one sensitivity
    map set and a binary spatial sampling mask. The slice axis is a batch
    axis, not a Fourier-encoded partition or a regularization dimension.
    Weights apply after BART's automatic per-slice data scaling; -S restores
    image amplitude. Returns complex64 images and acquired-data L2 residuals.
    """
    for name, weight in (("wavelet_weight", wavelet_weight), ("tv_weight", tv_weight)):
        if (
            isinstance(weight, (bool, np.bool_))
            or not isinstance(weight, Real)
            or not np.isfinite(weight)
            or weight < 0
        ):
            raise ValueError(f"{name} must be a finite non-negative number")
    if wavelet_weight == 0 and tv_weight == 0:
        raise ValueError("compressed_sensing requires at least one positive penalty weight")
    if (
        isinstance(iterations, (bool, np.bool_))
        or not isinstance(iterations, Integral)
        or iterations <= 0
    ):
        raise ValueError("iterations must be a positive integer")
    if not isinstance(gpu, (bool, np.bool_)):
        raise ValueError("gpu must be a boolean")

    data, squeezed = _as_volume(kspace, "kspace")
    sensitivities, _ = _as_volume(csm, "csm (one sensitivity map set)")
    mask, _ = _as_spatial_volume(sampling_mask, "sampling_mask")
    if data.shape != sensitivities.shape:
        raise ValueError("kspace and csm shapes must match; use one sensitivity map set")
    if mask.shape != data.shape[1:]:
        raise ValueError("sampling_mask must match k-space spatial dimensions")
    if any(size == 0 for size in data.shape):
        raise ValueError("kspace dimensions must be nonempty")
    for name, value in (("kspace", data), ("csm", sensitivities)):
        if not np.issubdtype(value.dtype, np.number) or not np.all(np.isfinite(value)):
            raise ValueError(f"{name} must contain finite numeric values")
    if not np.all((mask == 0) | (mask == 1)):
        raise ValueError("sampling_mask must contain only binary values (0 or 1)")
    mask = mask.astype(bool, copy=False)
    for z in range(data.shape[1]):
        if not np.any(mask[z]):
            raise ValueError(f"sampling_mask has no acquired samples in slice {z}")

    command = f"pics -S -m -i {int(iterations)}"
    # BART dimensions 0 and 1 are the two in-plane axes; never regularize coils
    # or the slice batch axis. ADMM supports either or both penalties.
    if wavelet_weight > 0:
        command += f" -R W:3:0:{float(wavelet_weight)}"
    if tv_weight > 0:
        command += f" -R T:3:0:{float(tv_weight)}"
    if gpu:
        command += " -g"

    images = []
    residuals = []
    for z in range(data.shape[1]):
        acquired = np.where(mask[z][np.newaxis, ...], data[:, z], 0)
        if not np.any(acquired):
            images.append(np.zeros(data.shape[-2:], dtype=np.complex64))
            residuals.append(0.0)
            continue

        try:
            result = run_bart(
                1, command,
                _to_bart_2d(acquired).astype(np.complex64),
                _to_bart_2d(sensitivities[:, z]).astype(np.complex64),
                p=_to_bart_2d(mask[z][np.newaxis, ...].astype(np.complex64)),
            )
            if result is None:
                raise RuntimeError("BART returned no reconstructed image")
            result = np.asarray(result)
            expected = data.shape[-2:][::-1]
            if result.shape[:2] != expected or any(size != 1 for size in result.shape[2:]):
                raise ValueError(f"unexpected BART image shape {result.shape}; expected {expected}")
            if not np.all(np.isfinite(result)):
                raise ValueError("BART returned non-finite image values")
            image = result.reshape(expected).T.astype(np.complex64, copy=False)
        except Exception as error:
            raise RuntimeError(f"CompressedSense failed for slice {z}: {error}") from error
        images.append(image)

        # Match BART's unitary encoding when computing acquired-data residuals.
        predicted = np.fft.fftshift(
            np.fft.fft2(
                np.fft.ifftshift(sensitivities[:, z] * image[np.newaxis, ...], axes=(-2, -1)),
                axes=(-2, -1), norm="ortho",
            ),
            axes=(-2, -1),
        )
        residuals.append(float(np.linalg.norm((predicted - data[:, z])[:, mask[z]])))

    image_volume = np.stack(images, axis=0)
    residual_array = np.asarray(residuals, dtype=np.float32)
    return (image_volume[0], residual_array[0]) if squeezed else (image_volume, residual_array)


def sense_recon(kspace, csm, sampling_mask, regularization=0.0, iterations=30, gpu=False):
    data, squeezed = _as_volume(kspace, "kspace")
    sensitivities, _ = _as_volume(csm, "csm")
    mask, _ = _as_spatial_volume(sampling_mask, "sampling_mask")
    if data.shape != sensitivities.shape:
        raise ValueError("kspace and csm shapes must match")
    if mask.shape != data.shape[1:]:
        raise ValueError("sampling_mask must match k-space spatial dimensions")
    if iterations <= 0 or regularization < 0:
        raise ValueError("iterations must be positive and regularization non-negative")

    images = []
    residuals = []
    command = f"pics -S -i {int(iterations)}"
    # In BART, -r only sets the lambda value; it does not enable a penalty.
    # Explicitly select L2 regularization whenever the caller requests a
    # positive lambda. Without -l2 the accelerated reconstruction is the
    # unregularized least-squares solution and can amplify noise severely.
    if regularization > 0:
        command += f" -l2 -r {float(regularization)}"
    if gpu:
        command += " -g"
    for z in range(data.shape[1]):
        bart_kspace = _to_bart_2d(data[:, z] * mask[z][np.newaxis, ...])
        bart_csm = _to_bart_2d(sensitivities[:, z])
        bart_pattern = _to_bart_2d(mask[z][np.newaxis, ...].astype(np.complex64))
        result = np.asarray(run_bart(1, command, bart_kspace, bart_csm, p=bart_pattern))
        image = np.squeeze(result)
        if image.shape != data.shape[-2:][::-1]:
            image = np.reshape(image, data.shape[-2:][::-1])
        image = np.transpose(image)
        images.append(image)

        predicted = np.fft.fftshift(
            np.fft.fft2(
                np.fft.ifftshift(
                    sensitivities[:, z] * image[np.newaxis, ...], axes=(-2, -1)
                ),
                axes=(-2, -1),
                norm="ortho",
            ),
            axes=(-2, -1),
        )
        residuals.append(float(np.linalg.norm((predicted - data[:, z]) * mask[z])))

    image_volume = np.stack(images, axis=0)
    residual_array = np.asarray(residuals, dtype=np.float32)
    return (image_volume[0], residual_array[0]) if squeezed else (image_volume, residual_array)


def noise_covariance_estimate(noise):
    """Estimate the [coil, coil] receiver noise covariance from [coil, sample] noise as N N^H / samples."""
    samples = np.asarray(noise)
    if samples.ndim != 2 or samples.shape[1] < 2:
        raise ValueError("noise must have shape [coil, sample] with at least two samples")
    covariance = samples @ np.conj(samples.T) / samples.shape[1]
    dtype = np.complex64 if samples.dtype in (np.dtype(np.complex64), np.dtype(np.float32)) else np.complex128
    return covariance.astype(dtype, copy=False)


def normal_operator(img, csm, sampling_mask):
    """Apply E^H E with the existing sense_forward and sense_adjoint operators.

    The centered FFTs are orthonormal, so full sampling and unit-norm
    sensitivity maps give the identity operator.
    """
    return sense_adjoint(sense_forward(img, csm, sampling_mask), csm, sampling_mask)


def zero_filled_recon(kspace, sampling_mask):
    """Baseline reconstruction: zero unsampled k-space, slice-wise ifft2c, then RSS over coils."""
    data, squeezed = _as_volume(kspace, "kspace")
    mask, _ = _as_spatial_volume(sampling_mask, "sampling_mask")
    if mask.shape != data.shape[1:]:
        raise ValueError("sampling_mask must match k-space spatial dimensions")
    coil_images = ifft2c(data * mask.astype(bool, copy=False)[np.newaxis, ...])
    image = np.sqrt(np.sum(np.abs(coil_images) ** 2, axis=0))
    return image[0] if squeezed else image
