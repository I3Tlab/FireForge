import logging
import math
from collections import defaultdict

import ismrmrd
import numpy as np

from fireforge.runtime.image.meta import bits_stored, parse_meta


def check_supported(images):
    for field in ("average", "phase", "repetition", "set"):
        values = {int(getattr(image, field)) for image in images}
        if len(values) > 1:
            raise ValueError(f"Image template supports one {field} per series; got {sorted(values)}")
    if any(int(image.channels) > 1 for image in images):
        raise ValueError("Uncombined (multi-channel) images are not supported")


def slice_position(image):
    return float(np.dot(image.position, image.slice_dir))


def order_images(images):
    by_contrast = defaultdict(list)
    for image in images:
        by_contrast[int(image.contrast)].append(image)
    ordered = [sorted(by_contrast[c], key=slice_position) for c in sorted(by_contrast)]
    if len({len(group) for group in ordered}) > 1:
        raise ValueError("Contrasts have different numbers of images")
    return ordered


def stack_volume(ordered):
    # MRD image data is [cha, z, y, x]; with cha == 1, slices stack along z.
    volume = np.stack([np.concatenate([image.data[0] for image in group]) for group in ordered])
    return volume.astype(np.float32)


def phase_to_radians(volume, bits):
    # Siemens phase: [0, 2^BitsStored) maps to [-pi, pi).
    return volume * (2 * math.pi / 2 ** bits) - math.pi


def assemble_image_inputs(images, mrd_header):
    check_supported(images)
    ordered = order_images(images)
    flat = [image for group in ordered for image in group]
    meta = [parse_meta(image) for image in flat]

    volume = stack_volume(ordered)
    image_type = int(flat[0].image_type)
    if image_type == ismrmrd.IMTYPE_PHASE:
        volume = phase_to_radians(volume, bits_stored(meta[0]))

    logging.info("Image inputs: series %d, type %d, volume %s",
                 int(flat[0].image_series_index), image_type, volume.shape)
    return {
        "image": volume,
        "image_headers": [image.getHead() for image in flat],
        "image_meta": meta,
        "mrd_header": mrd_header,
    }
