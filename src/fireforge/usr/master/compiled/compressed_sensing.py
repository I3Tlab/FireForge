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
    import fireforge.nodelib.engine.reconstruction
    import fireforge.nodelib.engine.reconstruction
    import fireforge.nodelib.engine.reconstruction
    import fireforge.nodelib.engine.io
    node_1_kspace, node_1_reference_kspace, node_1_noise, node_1_phasecorr, node_1_navigator, node_1_sampling_mask, node_1_reference_mask, node_1_acquisition_headers, node_1_reference_headers, node_1_mrd_header = fireforge.nodelib.engine.io.reconstruction_inputs(pipeline_inputs)
    node_2_calibration_kspace, node_2_calibration_mask, node_2_source = fireforge.nodelib.engine.reconstruction.calibration_select(node_1_kspace, node_1_reference_kspace, node_1_sampling_mask, node_1_reference_mask)
    node_3_csm, node_3_eigenvalue_maps = fireforge.nodelib.engine.reconstruction.espirit_calibration(node_2_calibration_kspace, kernel_size=6, threshold=0.02, crop=0.25, num_maps=1)
    node_4_img, node_4_residual = fireforge.nodelib.engine.reconstruction.compressed_sensing(node_1_kspace, node_3_csm, node_1_sampling_mask, wavelet_weight=0.001, tv_weight=0.0, iterations=100, gpu=True)
    data = fireforge.nodelib.engine.io.pass_output(node_4_img)
    return format_images(data, streams['imaging'], mrdHeader)
