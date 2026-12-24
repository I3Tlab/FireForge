FIREFORGE = True
import logging
import os
import sys
from pathlib import Path
import numpy as np
from fireforge.nodelib.engine.debug import save_debug_value
from fireforge.runtime.volume.assembly import assemble_pipeline_inputs
from fireforge.runtime.volume.classification import classify_acquisitions
from fireforge.runtime.volume.images import format_images
from fireforge.runtime.volume.processing import debug_folder, log_pipeline_inputs, log_request, send_images
debugname = ''
module_name = Path(__file__).stem

def process(connection, config, mrdHeader):
    log_request(config, mrdHeader)
    streams = classify_acquisitions(connection)
    if not streams['imaging']:
        logging.warning('No imaging acquisitions received')
        return
    send_images(connection, process_group(streams, config, mrdHeader))

def process_group(streams, config, mrdHeader):
    pipeline_inputs = assemble_pipeline_inputs(streams, mrdHeader)
    log_pipeline_inputs(streams, pipeline_inputs)
    debugFolder = debug_folder(__file__, debugname)
    data = pipeline_inputs['kspace']
    import fireforge.nodelib.engine.io
    import fireforgekit.engines.fate_sam
    import fireforge.nodelib.engine.reconstruction
    import fireforge.nodelib.engine.multi_coil_processing
    import fireforgekit.engines.fate_sam
    import fireforgekit.engines.fate_sam
    import fireforgekit.engines.fate_sam
    import fireforge.nodelib.engine.img
    import fireforge.nodelib.engine.io
    acquisition_input_kspace, acquisition_input_reference_kspace, acquisition_input_noise, acquisition_input_phasecorr, acquisition_input_navigator, acquisition_input_sampling_mask, acquisition_input_reference_mask, acquisition_input_acquisition_headers, acquisition_input_reference_headers, acquisition_input_mrd_header = fireforge.nodelib.engine.io.reconstruction_inputs(pipeline_inputs)
    fate_model_model = fireforgekit.engines.fate_sam.load_model(gpu_index=0)
    image_reconstruction_coil_img = fireforge.nodelib.engine.reconstruction.ifft2c(acquisition_input_kspace)
    coil_combine_img = fireforge.nodelib.engine.multi_coil_processing.rss(image_reconstruction_coil_img)
    fate_orientation_img, fate_orientation_orientation = fireforgekit.engines.fate_sam.orient(coil_combine_img, fate_model_model, acquisition_input_mrd_header, acquisition_input_acquisition_headers, mode='auto')
    fate_segmentation_mask = fireforgekit.engines.fate_sam.segment(fate_orientation_img, fate_model_model, top_k=3, seeding='per_half', seed_spacing=8)
    fate_restore_mask = fireforgekit.engines.fate_sam.restore(fate_segmentation_mask, fate_orientation_orientation)
    mask_image_combine_img = fireforge.nodelib.engine.img.combine_mask_image(coil_combine_img, fate_restore_mask, mode='contour', alpha=1.0, background_dim=0.75, line_width=1, halo=True, labels='1,2', keep_largest='off')
    data = fireforge.nodelib.engine.io.pass_output(mask_image_combine_img)
    return format_images(data, streams['imaging'], mrdHeader)
