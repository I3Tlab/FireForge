import numpy as np


def rss(coil_img):
    """Combine a slice or volume with RSS across the coil axis (axis 0)."""
    return np.linalg.norm(coil_img, axis=0)
