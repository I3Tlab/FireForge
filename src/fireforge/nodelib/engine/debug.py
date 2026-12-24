import logging
import os

import numpy as np


def save_debug_value(data, debug_folder, variable_name):
    if not hasattr(data, "shape"):
        logging.debug("Skipping non-array debug output %s", variable_name)
        return data

    try:
        value = data.detach().cpu().numpy() if hasattr(data, "detach") else data
        np.save(os.path.join(debug_folder, f"{variable_name}.npy"), value)
    except Exception as error:
        logging.warning("Could not capture debug output %s: %s", variable_name, error)
    return data
