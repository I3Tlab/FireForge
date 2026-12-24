import logging

import numpy as np

from .features import as_volume, extract_features, retrieve, to_frames
from .model import inference
from .scan import scan_prepare, scan_restore

# The 8 in-plane orientations: optionally mirror columns, then rotate by turns x 90 deg.
ORIENTATIONS = [(turns, mirror) for turns in range(4) for mirror in (False, True)]
AS_DISPLAYED = (0, False)


def apply(volume, orientation):
    turns, mirror = orientation
    volume = volume[:, :, ::-1] if mirror else volume
    return np.ascontiguousarray(np.rot90(volume, turns, axes=(1, 2)))


def undo(volume, orientation):
    turns, mirror = orientation
    volume = np.rot90(volume, -turns, axes=(1, 2))
    return np.ascontiguousarray(volume[:, :, ::-1] if mirror else volume)


def best_orientation(volume, model, slices=5):
    # Retrieval compares spatial feature maps, so the orientation in which the middle
    # slices are closest to their nearest support slice is the one the support set uses.
    centre, half = len(volume) // 2, slices // 2
    sample = volume[max(0, centre - half):centre + half + 1]
    scores = {}
    with inference(model.gpu_index):
        for orientation in ORIENTATIONS:
            turned = apply(sample, orientation)
            features = extract_features(model.predictor, to_frames(turned), *turned.shape[1:])
            nearest = retrieve(features, model, top_k=1)
            scores[orientation] = float(np.mean([next(iter(n.values()))["score"] for n in nearest]))
    return min(scores, key=scores.get), scores


def orient(img, model, mrd_header=None, acquisition_headers=None, mode="auto"):
    # With the scan headers, slices are also sorted by position and cropped to the recon matrix.
    volume, layout = as_volume(img), None
    if mrd_header is not None and acquisition_headers is not None:
        volume, layout = scan_prepare(volume, mrd_header, acquisition_headers)
    if mode == "as_is":
        return volume, (AS_DISPLAYED, layout)
    if mode != "auto":
        raise ValueError(f"orientation mode must be 'auto' or 'as_is', got {mode!r}")
    orientation, scores = best_orientation(volume, model)
    logging.info("FATE-SAM orientation: rotate %d x 90 deg%s (score %.2f; as displayed %.2f)",
                 orientation[0], " after mirroring" if orientation[1] else "",
                 scores[orientation], scores[AS_DISPLAYED])
    return apply(volume, orientation), (orientation, layout)


def restore(mask, orientation):
    orientation, layout = orientation
    mask = undo(np.asarray(mask), orientation)
    return mask if layout is None else scan_restore(mask, layout)
