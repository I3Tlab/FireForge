FIREFORGE = True

import logging
import os
import sys
from pathlib import Path

import numpy as np


from fireforge.nodelib.engine.debug import save_debug_value
from fireforge.runtime.volume.assembly import assemble_pipeline_inputs
from fireforge.runtime.volume.classification import classify_acquisitions
from fireforge.runtime.volume.images3d import check_single_slab, format_images_3d
from fireforge.runtime.volume.processing import (
    debug_folder,
    log_pipeline_inputs,
    log_request,
    send_images,
)


debugname = DEBUG_NAME
module_name = Path(__file__).stem


def process(connection, config, mrdHeader):
    log_request(config, mrdHeader)
    streams = classify_acquisitions(connection)
    if not streams["imaging"]:
        logging.warning("No imaging acquisitions received")
        return

    send_images(connection, process_group(streams, config, mrdHeader))


def process_group(streams, config, mrdHeader):
    check_single_slab(streams["imaging"], mrdHeader)
    pipeline_inputs = assemble_pipeline_inputs(streams, mrdHeader)
    log_pipeline_inputs(streams, pipeline_inputs)

    debugFolder = debug_folder(__file__, debugname)

    data = pipeline_inputs["kspace"]

    INJECTION_MARKER

    return format_images_3d(data, streams["imaging"], mrdHeader)
