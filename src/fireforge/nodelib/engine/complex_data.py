import numpy as np


def _numeric_array(value, name):
    array = np.asarray(value)
    if not np.issubdtype(array.dtype, np.number):
        raise TypeError(f"{name} must be a numeric array")
    return array


def _real_array(value, name):
    array = _numeric_array(value, name)
    if np.issubdtype(array.dtype, np.complexfloating):
        raise TypeError(f"{name} must be a real-valued array")
    return array


def _complex_array(value, name):
    array = _numeric_array(value, name)
    if array.dtype not in (np.dtype(np.complex64), np.dtype(np.complex128)):
        raise TypeError(f"{name} must have dtype complex64 or complex128")
    return array


def _axis_value(axis):
    if isinstance(axis, (bool, np.bool_)) or not isinstance(axis, (int, np.integer)):
        raise TypeError("axis must be an integer")
    return int(axis)


def _real_dtype(*arrays):
    promoted = np.result_type(*(array.dtype for array in arrays), np.float32)
    return np.dtype(np.float32 if promoted.itemsize <= 4 else np.float64)


def phase(array):
    """Return the phase of a complex array in radians in the range [-pi, pi]."""
    value = _complex_array(array, "array")
    dtype = np.float32 if value.dtype == np.dtype(np.complex64) else np.float64
    return np.angle(value).astype(dtype, copy=False)


def complex_from_mag_phase(magnitude, phase):
    """Construct a complex array from equally shaped magnitude and phase arrays."""
    magnitude_array = _real_array(magnitude, "magnitude")
    phase_array = _real_array(phase, "phase")
    if magnitude_array.shape != phase_array.shape:
        raise ValueError("magnitude and phase must have equal shapes")
    if np.any(magnitude_array < 0):
        raise ValueError("magnitude must be non-negative")

    real_dtype = _real_dtype(magnitude_array, phase_array)
    complex_dtype = np.complex64 if real_dtype == np.dtype(np.float32) else np.complex128
    magnitude_array = magnitude_array.astype(real_dtype, copy=False)
    phase_array = phase_array.astype(real_dtype, copy=False)
    result = magnitude_array * (
        np.cos(phase_array) + np.array(1j, dtype=complex_dtype) * np.sin(phase_array)
    )
    return result.astype(complex_dtype, copy=False)


def complex_channels_split(array, axis=-1):
    """Stack the real and imaginary components along a new size-two axis."""
    value = _complex_array(array, "array")
    axis = _axis_value(axis)
    try:
        return np.stack((value.real, value.imag), axis=axis)
    except np.exceptions.AxisError as error:
        raise ValueError(
            f"axis {axis} is invalid for an array with {value.ndim} dimensions"
        ) from error


def complex_channels_merge(channels, axis=-1):
    """Merge a size-two [real, imaginary] axis into a complex array."""
    value = _real_array(channels, "channels")
    axis = _axis_value(axis)
    try:
        moved = np.moveaxis(value, axis, 0)
    except np.exceptions.AxisError as error:
        raise ValueError(
            f"axis {axis} is invalid for an array with {value.ndim} dimensions"
        ) from error
    if moved.shape[0] != 2:
        raise ValueError(
            f"channels axis must have length 2 for [real, imaginary], got {moved.shape[0]}"
        )

    real_dtype = _real_dtype(value)
    complex_dtype = np.complex64 if real_dtype == np.dtype(np.float32) else np.complex128
    real = moved[0].astype(real_dtype, copy=False)
    imaginary = moved[1].astype(real_dtype, copy=False)
    return (real + np.array(1j, dtype=complex_dtype) * imaginary).astype(
        complex_dtype, copy=False
    )


def real_part(array):
    """Return the real component of a numeric array."""
    value = _numeric_array(array, "array")
    return np.real(value).copy()


def imag_part(array):
    """Return the imaginary component of a numeric array (zeros for real input)."""
    value = _numeric_array(array, "array")
    return np.imag(value).copy()


def complex_conjugate(array):
    """Return the complex conjugate of a numeric array."""
    value = _numeric_array(array, "array")
    return np.conj(value)
