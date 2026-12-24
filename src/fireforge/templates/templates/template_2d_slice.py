FIREFORGE = True

import logging
import os
import sys
from pathlib import Path

import numpy as np

from fireforge.nodelib.engine.debug import save_debug_value
from fireforge.runtime.sbs.assembly import assemble_pipeline_inputs
from fireforge.runtime.sbs.classification import classify_slices
from fireforge.runtime.sbs.images import format_images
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
    image_index = 0
    for streams in classify_slices(connection):
        images = process_group(streams, config, mrdHeader)
        for image in images:
            image_index += 1
            image.image_index = image_index
        send_images(connection, images)
    if image_index == 0:
        logging.warning("No imaging acquisitions received")


def process_group(streams, config, mrdHeader):
    pipeline_inputs = assemble_pipeline_inputs(streams, mrdHeader)
    log_pipeline_inputs(streams, pipeline_inputs)

    debugFolder = debug_folder(__file__, debugname)
    data = pipeline_inputs["kspace"]

    INJECTION_MARKER

    return format_images(data, streams["imaging"], mrdHeader)
