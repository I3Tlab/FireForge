import base64
import re

import ismrmrd


def bits_stored(meta, default=12):
    # Siemens puts BitsStored in the IceMiniHead, not in the MRD header.
    try:
        minihead = base64.b64decode(meta["IceMiniHead"]).decode("utf-8")
        return int(re.search(r'<ParamLong\."BitsStored">\{\s*(\d+)', minihead).group(1))
    except (KeyError, TypeError, ValueError, AttributeError):
        return default


def parse_meta(image):
    return ismrmrd.Meta.deserialize(image.attribute_string)


def copy_meta(meta):
    return ismrmrd.Meta.deserialize(meta.serialize())


def output_meta(meta, max_value):
    meta = copy_meta(meta)
    meta["DataRole"] = "Image"
    meta["ImageProcessingHistory"] = ["FIRE", "PYTHON"]
    meta["SequenceDescriptionAdditional"] = "FIRE"
    meta["WindowCenter"] = str((max_value + 1) / 2)
    meta["WindowWidth"] = str(max_value + 1)
    meta["Keep_image_geometry"] = 1
    return meta
