import numpy as np

from fireforge.runtime.sbs.classification import slice_key
from fireforge.runtime.volume.images import format_images as format_volume_images


def format_images(data, imaging_acquisitions, mrd_header):
    data = np.asarray(data)
    if data.ndim < 2 or any(size != 1 for size in data.shape[:-2]):
        raise ValueError(f"SBS runtime expects one image [y, x] or [1, y, x], got {data.shape}")
    if not imaging_acquisitions:
        raise ValueError("SBS image formatting requires imaging acquisitions")
    reference = imaging_acquisitions[0]
    if any(slice_key(a) != slice_key(reference) for a in imaging_acquisitions):
        raise ValueError("SBS image formatting requires one slice and measurement group")
    images = format_volume_images(data, imaging_acquisitions, mrd_header)
    images[0].slice = int(reference.idx.slice)
    return images
