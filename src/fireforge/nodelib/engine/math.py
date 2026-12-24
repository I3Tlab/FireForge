import numpy as np


def magnitude(img):
    return np.abs(img)


def to_complex64(img):
    return np.asarray(img, dtype=np.complex64)


def to_complex128(img):
    return np.asarray(img, dtype=np.complex128)
