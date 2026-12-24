from copy import deepcopy

from fireforge.runtime.sbs.classification import slice_key
from fireforge.runtime.volume.assembly import (
    assemble_pipeline_inputs as assemble_volume_inputs,
    embedded_calibration_lines,
)


def assemble_pipeline_inputs(streams, mrd_header):
    if int(mrd_header.encoding[0].encodedSpace.matrixSize.z) > 1:
        raise ValueError("SBS runtime requires a 2D encoding; use the 3D template for volumes")
    imaging = streams["imaging"]
    if not imaging:
        raise ValueError("SBS assembly requires imaging acquisitions")
    key = slice_key(imaging[0])
    if key[0] != 0:
        raise ValueError("SBS runtime supports encoding_space_ref=0 only")
    local = dict(streams)
    for name in ("imaging", "reference", "phasecorr", "navigator"):
        for acquisition in streams[name]:
            if slice_key(acquisition) != key or int(acquisition.idx.kspace_encode_step_2) != 0:
                raise ValueError("SBS assembly requires one 2D slice and measurement group")
    # Reuse Cartesian assembly (partial echoes, sampling masks, embedded ACS)
    # without allocating empty planes up to the physical slice index. Copies
    # keep the incoming acquisitions and their geometry intact.
    for name in ("imaging", "reference"):
        local[name] = deepcopy(streams[name])
        for acquisition in local[name]:
            acquisition.idx.slice = 0
    inputs = assemble_volume_inputs(local, mrd_header)
    merged = embedded_calibration_lines(imaging, streams["reference"], mrd_header)
    inputs["acquisition_headers"] = [a.getHead() for a in imaging + merged]
    inputs["reference_headers"] = [a.getHead() for a in streams["reference"]]
    return inputs
