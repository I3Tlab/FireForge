import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from .features import normalize_slice
from .model import CHECKPOINT, SUPPORT, load_model
from .orientation import orient, restore
from .segment import segment
from .support import load_nifti


def save_mask_nifti(mask, query_path, output_path):
    import nibabel as nib

    reference = nib.load(str(query_path))
    header = reference.header.copy()
    header.set_data_dtype(np.int16)
    nib.save(nib.Nifti1Image(np.transpose(mask, (1, 2, 0)), reference.affine, header), str(output_path))


def save_montage(query, mask, output_path):
    import matplotlib.pyplot as plt

    depth = len(query)
    slices = sorted({depth // 4, depth // 2, min(depth - 1, 3 * depth // 4)})
    colors = plt.get_cmap("tab20").copy()
    colors.set_under(alpha=0.0)
    top = max(1, int(mask.max(initial=0)))
    figure, axes = plt.subplots(len(slices), 3, figsize=(12, 4 * len(slices)), squeeze=False)
    for row, z in enumerate(slices):
        background = normalize_slice(query[z])
        axes[row, 0].imshow(background, cmap="gray")
        axes[row, 0].set_title(f"Query z={z}")
        axes[row, 1].imshow(mask[z], cmap=colors, vmin=0.5, vmax=top)
        axes[row, 1].set_title("Predicted labels")
        axes[row, 2].imshow(background, cmap="gray")
        axes[row, 2].imshow(mask[z], cmap=colors, vmin=0.5, vmax=top, alpha=0.55)
        axes[row, 2].set_title("Overlay")
        for axis in axes[row]:
            axis.axis("off")
    figure.tight_layout()
    figure.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close(figure)


def run_validation(query_path, output_dir, top_k=3, gpu_index=0, orientation="as_is"):
    query_path, output_dir = Path(query_path).resolve(), Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    query = load_nifti(query_path)

    started = perf_counter()
    model = load_model(gpu_index)
    loaded = perf_counter()
    turned, turn = orient(query, model, mode=orientation)
    mask = restore(segment(turned, model, top_k), turn)
    finished = perf_counter()

    np.save(output_dir / "fate_sam_mask.npy", mask)
    save_mask_nifti(mask, query_path, output_dir / "fate_sam_mask.nii.gz")
    save_montage(query, mask, output_dir / "fate_sam_montage.png")
    report = {
        "query": str(query_path),
        "support_root": str(SUPPORT),
        "checkpoint": str(CHECKPOINT),
        "shape_zyx": list(query.shape),
        "labels": [int(value) for value in np.unique(mask)],
        "top_k": top_k,
        "gpu_index": gpu_index,
        "orientation": list(turn[0]),
        "model_load_seconds": loaded - started,
        "segment_seconds": finished - loaded,
    }
    (output_dir / "fate_sam_report.json").write_text(json.dumps(report, indent=2))
    return report


def main():
    parser = argparse.ArgumentParser(description="Run FATE-SAM on a NIfTI volume and save a visual check.")
    parser.add_argument("--query", required=True, help="query NIfTI volume")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--gpu-index", type=int, default=0)
    parser.add_argument("--orientation", choices=["as_is", "auto"], default="as_is")
    args = parser.parse_args()
    print(json.dumps(run_validation(args.query, args.output_dir, args.top_k, args.gpu_index,
                                    args.orientation), indent=2))


if __name__ == "__main__":
    main()
