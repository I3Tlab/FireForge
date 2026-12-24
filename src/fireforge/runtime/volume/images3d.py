import ctypes
import logging

import ismrmrd
import numpy as np


def check_single_slab(imaging_acquisitions, mrd_header):
    """3D assembly maps partitions to the slice axis, so only one slab is supported."""
    
    slabs = {int(acquisition.idx.slice) for acquisition in imaging_acquisitions}
    if len(slabs) > 1:
        raise ValueError(f"3D template supports a single slab; received slabs {sorted(slabs)}")
    if int(mrd_header.encoding[0].encodedSpace.matrixSize.z) <= 1:
        logging.warning("Encoded partitions <= 1: this looks like 2D data; use the 2D template")


def _center_crop(data, axis, size):
    if size <= 0 or data.shape[axis] <= size:
        return data
    start = (data.shape[axis] - size) // 2
    index = [slice(None)] * data.ndim
    index[axis] = slice(start, start + size)
    return data[tuple(index)]


def format_images_3d(data, imaging_acquisitions, mrd_header):
    """Convert a [z, y, x] 3D volume into one MRD image per partition.

    Crops readout, phase and partition oversampling to the recon matrix and
    gives each partition its own position along slice_dir (all 3D acquisitions
    carry the slab-centre position) and a partition-thick field of view.
    """
    
    data = np.asarray(data)
    if np.iscomplexobj(data):
        data = np.abs(data)
    if not np.isfinite(data).all():
        raise ValueError("Reconstruction output contains NaN or infinite values")
    data = np.squeeze(data)
    if data.ndim != 3:
        raise ValueError(f"3D template expects graph output [z, y, x], got {data.shape}")

    encoding = mrd_header.encoding[0]
    recon = encoding.reconSpace
    for axis, size in ((0, int(recon.matrixSize.z)), (1, int(recon.matrixSize.y)), (2, int(recon.matrixSize.x))):
        data = _center_crop(data, axis, size)

    bits_stored = 12
    try:
        from fireforgeserver import mrdhelper

        configured_bits = mrdhelper.get_userParameterLong_value(mrd_header, "BitsStored")
        if configured_bits is not None:
            bits_stored = int(configured_bits)
    except (ImportError, AttributeError, TypeError, ValueError):
        logging.warning("Could not read BitsStored; using 12 bits")

    max_value = 2**bits_stored - 1
    peak = float(np.max(data)) if data.size else 0.0
    if peak > 0:
        data = data * (max_value / peak)
    data = np.around(data).astype(np.int16)

    nz = data.shape[0]
    thickness = float(recon.fieldOfView_mm.z) / nz
    reference = imaging_acquisitions[0]
    centre = np.asarray(reference.position, dtype=np.float64)
    slice_dir = np.asarray(reference.slice_dir, dtype=np.float64)
    logging.info("3D output: %d partitions of %.3f mm, slab centre %s", nz, thickness, centre.round(2).tolist())

    images = []
    for z, partition in enumerate(data):
        image = ismrmrd.Image.from_array(partition, acquisition=reference, transpose=False)
        # Partition index runs against slice_dir (verified on Prisma MPRAGE vs 2D data);
        # the slab centre sits at index nz // 2, as for a centred FFT.
        offset = -(z - nz // 2) * thickness
        image.position = tuple(ctypes.c_float(value) for value in centre + offset * slice_dir)
        image.image_index = z + 1
        image.slice = z
        image.field_of_view = (
            ctypes.c_float(recon.fieldOfView_mm.x),
            ctypes.c_float(recon.fieldOfView_mm.y),
            ctypes.c_float(thickness),
        )
        meta = ismrmrd.Meta(
            {
                "DataRole": "Image",
                "ImageProcessingHistory": ["FIRE", "PYTHON"],
                "WindowCenter": str((max_value + 1) / 2),
                "WindowWidth": str(max_value + 1),
                "ImageRowDir": ["{:.18f}".format(value) for value in image.getHead().read_dir],
                "ImageColumnDir": ["{:.18f}".format(value) for value in image.getHead().phase_dir],
            }
        )
        image.attribute_string = meta.serialize()
        images.append(image)

    return images
