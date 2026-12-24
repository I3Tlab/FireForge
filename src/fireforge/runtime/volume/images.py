import ctypes
import logging

import ismrmrd
import numpy as np

from fireforge.runtime.volume.classification import spatial_index


def format_images(data, imaging_acquisitions, mrd_header):
    data = np.asarray(data)
    if np.iscomplexobj(data):
        data = np.abs(data)
    if not np.isfinite(data).all():
        raise ValueError("Reconstruction output contains NaN or infinite values")

    data = np.squeeze(data)
    if data.ndim == 2:
        data = data[np.newaxis, ...]
    if data.ndim != 3:
        raise ValueError(
            "Reconstruction runtime expects graph output [z, y, x] or [y, x], "
            f"got {data.shape}"
        )

    encoding = mrd_header.encoding[0]
    recon_y = int(encoding.reconSpace.matrixSize.y)
    recon_x = int(encoding.reconSpace.matrixSize.x)
    if recon_y > 0 and data.shape[-2] > recon_y:
        start = (data.shape[-2] - recon_y) // 2
        data = data[..., start : start + recon_y, :]
    if recon_x > 0 and data.shape[-1] > recon_x:
        start = (data.shape[-1] - recon_x) // 2
        data = data[..., start : start + recon_x]

    bits_stored = 12
    try:
        from fireforgeserver import mrdhelper

        configured_bits = mrdhelper.get_userParameterLong_value(
            mrd_header,
            "BitsStored",
        )
        if configured_bits is not None:
            bits_stored = int(configured_bits)
    except (ImportError, AttributeError, TypeError, ValueError):
        logging.warning("Could not read BitsStored; using 12 bits")

    max_value = 2**bits_stored - 1
    peak = float(np.max(data)) if data.size else 0.0
    if peak > 0:
        data = data * (max_value / peak)
    data = np.around(data).astype(np.int16)

    images = []
    for z, slice_data in enumerate(data):
        matching = [
            acquisition
            for acquisition in imaging_acquisitions
            if spatial_index(acquisition)[0] == z
        ]
        reference_acquisition = (
            matching[0] if matching else imaging_acquisitions[0]
        )
        image = ismrmrd.Image.from_array(
            slice_data,
            acquisition=reference_acquisition,
            transpose=False,
        )
        image.image_index = z + 1
        image.slice = z
        image.field_of_view = (
            ctypes.c_float(encoding.reconSpace.fieldOfView_mm.x),
            ctypes.c_float(encoding.reconSpace.fieldOfView_mm.y),
            ctypes.c_float(encoding.reconSpace.fieldOfView_mm.z),
        )

        meta = ismrmrd.Meta(
            {
                "DataRole": "Image",
                "ImageProcessingHistory": ["FIRE", "PYTHON"],
                "WindowCenter": str((max_value + 1) / 2),
                "WindowWidth": str(max_value + 1),
                "ImageRowDir": [
                    "{:.18f}".format(value)
                    for value in image.getHead().read_dir
                ],
                "ImageColumnDir": [
                    "{:.18f}".format(value)
                    for value in image.getHead().phase_dir
                ],
            }
        )
        image.attribute_string = meta.serialize()
        images.append(image)

    return images
