import logging

import numpy as np

from .features import as_volume


def slice_positions(acquisition_headers, count):
    # Position (mm) of each MRD slice index along the slice normal.
    first = {}
    for header in acquisition_headers:
        first.setdefault(int(header.idx.slice), header)
    if sorted(first) != list(range(count)):
        raise ValueError(f"Acquisition slice indices {sorted(first)} do not match {count} image slices")
    normal = np.asarray(first[0].slice_dir, dtype=np.float64)
    return np.array([np.asarray(first[z].position, dtype=np.float64) @ normal for z in range(count)])


def scan_prepare(img, mrd_header, acquisition_headers):
    # As the original raw-data segment_scan: MRD slice indices follow acquisition order
    # (interleaved on Siemens) but FATE-SAM propagates labels between neighbouring
    # slices, so sort slices by position; crop each slice to the recon matrix (drops
    # readout oversampling), as the image formatter does.
    volume = as_volume(img)
    nz, ny, nx = volume.shape
    order = np.argsort(slice_positions(acquisition_headers, nz), kind="stable")
    recon = mrd_header.encoding[0].reconSpace.matrixSize
    cy = min(ny, int(recon.y)) if int(recon.y) > 0 else ny
    cx = min(nx, int(recon.x)) if int(recon.x) > 0 else nx
    y0, x0 = (ny - cy) // 2, (nx - cx) // 2
    logging.info("FATE-SAM scan: %d slices sorted by position (order %s), crop [%d:%d, %d:%d] of %dx%d",
                 nz, order.tolist(), y0, y0 + cy, x0, x0 + cx, ny, nx)
    layout = {"order": order, "shape": (nz, ny, nx), "crop": (y0, cy, x0, cx)}
    return np.ascontiguousarray(volume[order, y0:y0 + cy, x0:x0 + cx]), layout


def scan_restore(mask, layout):
    # Back to the input's slice order and size, zero outside the crop.
    mask = np.asarray(mask)
    y0, cy, x0, cx = layout["crop"]
    output = np.zeros(layout["shape"], dtype=mask.dtype)
    output[layout["order"], y0:y0 + cy, x0:x0 + cx] = mask
    return output
