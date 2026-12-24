import logging

import numpy as np

from .features import as_volume, extract_features, retrieve, to_frames, video_state
from .model import inference


def seed_with_support(predictor, state, nearest):
    # Append the retrieved support slices as extra frames and prompt SAM2 with their labels.
    import torch

    first = state["num_frames"]
    state["images"] = torch.cat((state["images"], torch.stack([n["image"] for n in nearest.values()])))
    state["num_frames"] += len(nearest)
    predictor.reset_state(state)
    for offset, item in enumerate(nearest.values()):
        for label in [value for value in np.unique(item["label"]) if value > 0]:
            predictor.add_new_mask(inference_state=state, frame_idx=first + offset,
                                   obj_id=int(label), mask=item["label"] == label)


def propagate(predictor, state, retrieved, start, reverse):
    masks = {}
    for frame, object_ids, logits in predictor.propagate_in_video_fate(
            state, retrieved, start_frame_idx=start, reverse=reverse):
        masks[int(frame)] = {int(obj): (logits[i] > 0).cpu().numpy().squeeze()
                             for i, obj in enumerate(object_ids)}
    return masks


def merge(masks, shape):
    label_map = np.zeros(shape, dtype=np.int16)
    for z in range(shape[0]):
        for label in sorted(masks[z]):
            label_map[z][masks[z][label]] = label
    return label_map


SEEDING = ("centre", "per_half", "every_n")


def seed_slices(retrieved, count, seeding="centre", seed_spacing=8):
    # centre:   the middle slice only (original FATE-SAM).
    # per_half: the slice closest to the support set in each half of the stack, so a
    #           seed at the intercondylar notch cannot leave one compartment unlabelled.
    # every_n:  every seed_spacing slices, centred in the stack.
    centre = count // 2
    if seeding == "centre" or count < 2:
        return [centre]
    if seeding == "per_half":
        best = np.array([min(item["score"] for item in r.values()) for r in retrieved])
        return [int(np.argmin(best[:centre])), centre + int(np.argmin(best[centre:]))]
    if seeding == "every_n":
        step = max(1, int(seed_spacing))
        first = centre % step
        return list(range(first, count, step)) or [centre]
    raise ValueError(f"seeding must be one of {SEEDING}, got {seeding!r}")


def propagate_from(predictor, frames, shape, retrieved, seed):
    # Seed one slice with its nearest support examples, then let SAM2 propagate the
    # labels to both ends of the stack (FATE-SAM).
    state = video_state(predictor, frames, *shape[1:])
    seed_with_support(predictor, state, retrieved[seed])
    masks = propagate(predictor, state, retrieved, seed, reverse=True)
    if seed + 1 < shape[0]:
        masks.update(propagate(predictor, state, retrieved, seed + 1, reverse=False))
    return merge(masks, shape)


def segment(img, model, top_k=3, seeding="centre", seed_spacing=8):
    # With several seeds, each seed propagates over the whole stack and every slice
    # takes the result of its nearest seed.
    volume = as_volume(img)
    predictor = model.predictor
    with inference(model.gpu_index):
        frames = to_frames(volume)
        retrieved = retrieve(extract_features(predictor, frames, *volume.shape[1:]), model, int(top_k))
        seeds = seed_slices(retrieved, len(volume), seeding, seed_spacing)
        logging.info("FATE-SAM segment: %s with %d support slices, top_k=%d, seeding %s at slices %s",
                     volume.shape, len(model.support.labels), top_k, seeding, seeds)
        results = [propagate_from(predictor, frames, volume.shape, retrieved, s) for s in seeds]
    if len(results) == 1:
        return results[0]
    nearest = np.argmin(np.abs(np.arange(len(volume))[:, None] - np.array(seeds)[None]), axis=1)
    return np.stack([results[k][z] for z, k in enumerate(nearest)])
