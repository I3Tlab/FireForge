import logging

import ismrmrd


def slice_key(acquisition):
    """Keep slices and measurement counters separate, including user counters."""
    return (
        int(acquisition.encoding_space_ref),
        *(int(getattr(acquisition.idx, name)) for name in
          ("slice", "average", "contrast", "phase", "repetition", "set")),
        tuple(acquisition.idx.user),
    )


def empty_streams():
    return {name: [] for name in
            ("imaging", "reference", "noise", "phasecorr", "navigator")}


def classify_slices(connection):
    """Yield a group's streams as soon as its last imaging line arrives.

    Reference and auxiliary lines must precede that group's last imaging line.
    They are matched by all measurement counters; no calibration from another
    repetition or contrast is silently substituted. Noise received so far is
    shared across groups. Unfinished slices are flushed at end of stream with
    a warning. Interleaved slices are buffered independently.
    """
    pending = {}
    noise = []
    for item in connection:
        if item is None:
            break
        if not isinstance(item, ismrmrd.Acquisition):
            logging.info("Ignoring unsupported input type %s", type(item).__name__)
            continue
        if item.is_flag_set(ismrmrd.ACQ_IS_DUMMYSCAN_DATA):
            continue
        if item.is_flag_set(ismrmrd.ACQ_IS_REVERSE) and not item.is_flag_set(ismrmrd.ACQ_IS_PHASECORR_DATA):
            raise ValueError("Reversed readouts (EPI) are not supported")
        if item.is_flag_set(ismrmrd.ACQ_IS_NOISE_MEASUREMENT):
            noise.append(item)
            continue
        if int(item.encoding_space_ref) != 0:
            raise ValueError("SBS runtime supports encoding_space_ref=0 only")
        if int(item.idx.kspace_encode_step_2) != 0:
            raise ValueError("SBS runtime supports 2D slices, not 3D partitions")

        key = slice_key(item)
        streams = pending.setdefault(key, empty_streams())
        imaging = False
        if item.is_flag_set(ismrmrd.ACQ_IS_PHASECORR_DATA):
            streams["phasecorr"].append(item)
        elif item.is_flag_set(ismrmrd.ACQ_IS_NAVIGATION_DATA):
            streams["navigator"].append(item)
        elif item.is_flag_set(ismrmrd.ACQ_IS_PARALLEL_CALIBRATION_AND_IMAGING):
            streams["reference"].append(item)
            streams["imaging"].append(item)
            imaging = True
        elif item.is_flag_set(ismrmrd.ACQ_IS_PARALLEL_CALIBRATION):
            streams["reference"].append(item)
        else:
            streams["imaging"].append(item)
            imaging = True

        if imaging and item.is_flag_set(ismrmrd.ACQ_LAST_IN_SLICE):
            del pending[key]
            streams["noise"] = list(noise)
            yield streams

    for key, streams in pending.items():
        if streams["imaging"]:
            logging.warning("Flushing SBS group %s without ACQ_LAST_IN_SLICE", key)
            streams["noise"] = list(noise)
            yield streams
        else:
            logging.warning("Ignoring SBS group %s with no imaging acquisitions", key)
