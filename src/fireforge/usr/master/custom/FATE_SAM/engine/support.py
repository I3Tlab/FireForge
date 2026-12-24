from dataclasses import dataclass

import numpy as np

from .features import as_volume, to_frames


@dataclass(frozen=True)
class SupportSet:
    images: object                   # SAM frames [n, 3, 1024, 1024], one per labelled slice
    labels: tuple[np.ndarray, ...]   # int16 label map per slice
    names: tuple[str, ...]           # "<case>:<slice>"


def _case_name(path, suffix):
    name = path.name.removesuffix(".gz").removesuffix(".nii")
    return name.removesuffix(suffix)


def support_pairs(root):
    images = {_case_name(p, "_img"): p for p in sorted((root / "SupportImages").glob("*.nii*"))}
    labels = {_case_name(p, "_label"): p for p in sorted((root / "SupportLabels").glob("*.nii*"))}
    if images.keys() != labels.keys():
        raise ValueError(f"Support images and labels do not pair up: images {sorted(images)}, "
                         f"labels {sorted(labels)}")
    if not images:
        raise ValueError(f"No support cases in {root}/SupportImages")
    return [(name, images[name], labels[name]) for name in sorted(images)]


def support_stamp(root):
    # Changes whenever a support file is added, removed or replaced.
    return tuple((str(path), path.stat().st_size, path.stat().st_mtime_ns)
                 for _, image, label in support_pairs(root) for path in (image, label))


def slice_axis(zooms):
    # The slice axis has clearly the largest spacing; otherwise assume axis 1 (SKI10 layout).
    spacing = [float(value) for value in zooms]
    axis = int(np.argmax(spacing))
    others = [value for index, value in enumerate(spacing) if index != axis]
    return axis if spacing[axis] > 1.5 * max(others) else 1


def load_nifti(path, label=False):
    import nibabel as nib

    image = nib.load(str(path))
    array = np.asanyarray(image.dataobj)
    if array.ndim != 3:
        raise ValueError(f"{path} must be 3D, got {array.shape}")
    axis = slice_axis(image.header.get_zooms()[:3])
    array = np.transpose(array, (axis, (axis + 1) % 3, (axis + 2) % 3))
    if label:
        return np.rint(array).astype(np.int16)
    return as_volume(array)


def load_support(root):
    import torch

    frames, labels, names = [], [], []
    for name, image_path, label_path in support_pairs(root):
        image, label = load_nifti(image_path), load_nifti(label_path, label=True)
        if image.shape != label.shape:
            raise ValueError(f"Support case {name}: image {image.shape} vs label {label.shape}")
        # Only slices with labels can act as examples.
        labelled = [z for z in range(len(label)) if label[z].any()]
        frames.append(to_frames(image[labelled]))
        labels += [label[z] for z in labelled]
        names += [f"{name}:{z}" for z in labelled]
    if not labels:
        raise ValueError(f"Support set {root} has no labelled slices")
    return SupportSet(torch.cat(frames), tuple(labels), tuple(names))
