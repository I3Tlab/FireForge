from collections import OrderedDict

import numpy as np

SAM_SIZE = 1024
SAM_MEAN = (0.485, 0.456, 0.406)
SAM_STD = (0.229, 0.224, 0.225)


def as_volume(image):
    volume = np.asarray(image)
    if np.iscomplexobj(volume):
        volume = np.abs(volume)
    while volume.ndim > 3 and 1 in volume.shape:
        volume = np.squeeze(volume, axis=volume.shape.index(1))
    if volume.ndim != 3 or volume.size == 0:
        raise ValueError(f"FATE-SAM expects a [z, y, x] volume, got {volume.shape}")
    if not np.isfinite(volume).all():
        raise ValueError("FATE-SAM input contains NaN or infinite values")
    return volume.astype(np.float32)


def normalize_slice(image, low_pct=0.5, high_pct=99.5):
    low, high = np.percentile(image, (low_pct, high_pct))
    if high <= low:
        low, high = float(image.min()), float(image.max())
    if high <= low:
        return np.zeros_like(image, dtype=np.float32)
    return np.clip((image - low) / (high - low), 0.0, 1.0).astype(np.float32)


def to_frames(volume):
    # [z, y, x] -> SAM2 input frames [z, 3, 1024, 1024], float16 on CPU.
    import torch
    import torch.nn.functional as F

    mean = torch.tensor(SAM_MEAN)[:, None, None]
    std = torch.tensor(SAM_STD)[:, None, None]
    frames = []
    for image in volume:
        frame = torch.from_numpy(normalize_slice(image))[None, None]
        frame = F.interpolate(frame, size=(SAM_SIZE, SAM_SIZE), mode="bilinear",
                              align_corners=False, antialias=True)[0].repeat(3, 1, 1)
        frames.append(((frame - mean) / std).to(torch.float16))
    return torch.stack(frames)


def video_state(predictor, frames, height, width):
    # SAM2's video state, built from tensors instead of JPEG frames on disk.
    import torch

    state = {
        "images": frames,
        "num_frames": len(frames),
        "offload_video_to_cpu": True,
        "offload_state_to_cpu": True,
        "video_height": int(height),
        "video_width": int(width),
        "device": predictor.device,
        "storage_device": torch.device("cpu"),
        "point_inputs_per_obj": {},
        "mask_inputs_per_obj": {},
        "cached_features": {},
        "constants": {},
        "obj_id_to_idx": OrderedDict(),
        "obj_idx_to_id": OrderedDict(),
        "obj_ids": [],
        "output_dict": {"cond_frame_outputs": {}, "non_cond_frame_outputs": {}},
        "output_dict_per_obj": {},
        "temp_output_dict_per_obj": {},
        "consolidated_frame_inds": {"cond_frame_outputs": set(), "non_cond_frame_outputs": set()},
        "tracking_has_started": False,
        "frames_already_tracked": {},
    }
    predictor._get_image_feature(state, frame_idx=0, batch_size=1)
    return state


def extract_features(predictor, frames, height, width):
    # One feature pyramid (tuple of float16 arrays) per frame.
    import torch

    state = video_state(predictor, frames, height, width)
    features = []
    for index in range(state["num_frames"]):
        _, _, pyramid, _, _ = predictor._get_image_feature(state, index, batch_size=1)
        features.append(tuple(level.detach().to("cpu", torch.float16).numpy() for level in pyramid))
    state["cached_features"].clear()
    return features


def feature_distance(a, b):
    # Mean L1 distance over the pyramid levels.
    return float(np.mean([np.abs(x.astype(np.float32) - y.astype(np.float32)).sum(axis=-1).mean()
                          for x, y in zip(a, b)]))


def retrieve(query_features, model, top_k):
    # For each query slice: the top_k most similar support slices, in the
    # {index: {"image", "label", "score"}} form the FATE propagation expects.
    support = model.support
    results = []
    for query in query_features:
        scores = [(feature_distance(query, s), support.names[i], i)
                  for i, s in enumerate(model.support_features)]
        nearest = OrderedDict()
        for score, _, i in sorted(scores)[:top_k]:
            nearest[i] = {"image": support.images[i], "label": support.labels[i], "score": score}
        results.append(nearest)
    return results
