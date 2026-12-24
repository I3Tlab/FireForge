import logging
from pathlib import Path

from fireforge import constants


def debug_folder(module_path, debug_name):
    root = Path(constants.DEBUG_DIR).resolve()
    if Path(debug_name).is_absolute():
        raise ValueError('Expected a relative debug capture path.')
    path = (root / debug_name).resolve()
    if not path.is_relative_to(root):
        raise ValueError('Debug capture path escapes the capture root.')
    path.mkdir(parents=True, exist_ok=True)
    return str(path)


def log_request(config, mrd_header):
    logging.info("Config:\n%s", config)
    logging.info("MRD Header:\n%s", mrd_header)


def log_pipeline_inputs(streams, pipeline_inputs):
    reference = pipeline_inputs["reference_kspace"]
    noise = pipeline_inputs["noise"]
    logging.info(
        "Exposed reconstruction inputs: kspace=%s, reference=%s, noise=%s, "
        "phasecorr=%d, navigator=%d",
        pipeline_inputs["kspace"].shape,
        None if reference is None else reference.shape,
        None if noise is None else noise.shape,
        len(streams["phasecorr"]),
        len(streams["navigator"]),
    )


def send_images(connection, images):
    for image in images:
        logging.debug("Sending image to client:\n%s", image)
        connection.send_image(image)
