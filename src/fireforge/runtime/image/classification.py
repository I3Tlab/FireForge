import logging
from collections import defaultdict

import ismrmrd


def classify_images(connection):
    groups = defaultdict(list)
    skipped = 0
    for item in connection:
        if item is None:
            break
        if isinstance(item, ismrmrd.Image):
            groups[(int(item.image_series_index), int(item.image_type))].append(item)
        else:
            skipped += 1
    if skipped:
        logging.warning("Image template ignores non-image data: skipped %d items", skipped)
    return dict(groups)
