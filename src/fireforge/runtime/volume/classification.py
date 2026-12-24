import logging

import ismrmrd


def has_flag(acquisition, flag):
    return acquisition.is_flag_set(flag)


def spatial_index(acquisition):
    z = int(acquisition.idx.slice)
    if z == 0 and int(acquisition.idx.kspace_encode_step_2) > 0:
        z = int(acquisition.idx.kspace_encode_step_2)
    return z, int(acquisition.idx.kspace_encode_step_1)


def classify_acquisitions(connection):
    streams = {
        "imaging": [],
        "reference": [],
        "noise": [],
        "phasecorr": [],
        "navigator": [],
    }

    for item in connection:
        if item is None:
            break
        if not isinstance(item, ismrmrd.Acquisition):
            logging.info("Ignoring unsupported input type %s", type(item).__name__)
            continue
        if has_flag(item, ismrmrd.ACQ_IS_DUMMYSCAN_DATA):
            continue
        if has_flag(item, ismrmrd.ACQ_IS_REVERSE) and not has_flag(item, ismrmrd.ACQ_IS_PHASECORR_DATA):
            raise ValueError("Reversed readouts (EPI) are not supported")

        if has_flag(item, ismrmrd.ACQ_IS_NOISE_MEASUREMENT):
            streams["noise"].append(item)
        elif has_flag(item, ismrmrd.ACQ_IS_PHASECORR_DATA):
            streams["phasecorr"].append(item)
        elif has_flag(item, ismrmrd.ACQ_IS_NAVIGATION_DATA):
            streams["navigator"].append(item)
        elif has_flag(item, ismrmrd.ACQ_IS_PARALLEL_CALIBRATION_AND_IMAGING):
            streams["reference"].append(item)
            streams["imaging"].append(item)
        elif has_flag(item, ismrmrd.ACQ_IS_PARALLEL_CALIBRATION):
            streams["reference"].append(item)
        else:
            streams["imaging"].append(item)

    return streams
