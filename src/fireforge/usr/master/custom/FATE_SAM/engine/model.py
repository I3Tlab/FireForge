import logging
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import RLock

from .features import SAM_SIZE, extract_features
from .support import SupportSet, load_support, support_stamp

ROOT = Path(__file__).resolve().parents[1]
CHECKPOINT = ROOT / "models" / "sam2_hiera_large.pt"
SUPPORT = ROOT / "support"

# One GPU model is shared by all requests, so inference runs one at a time.
_LOCK = RLock()
_CACHE = {}


@dataclass(frozen=True)
class FateSamModel:
    predictor: object
    support: SupportSet
    support_features: list
    gpu_index: int


def _torch_device(gpu_index):
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("FATE-SAM needs CUDA, but torch.cuda.is_available() is false")
    if gpu_index >= torch.cuda.device_count():
        raise RuntimeError(f"gpu_index {gpu_index} unavailable; {torch.cuda.device_count()} GPU(s)")
    if torch.cuda.get_device_properties(gpu_index).major >= 8:
        torch.backends.cuda.matmul.allow_tf32 = True
        torch.backends.cudnn.allow_tf32 = True
    return torch.device(f"cuda:{gpu_index}")


@contextmanager
def inference(gpu_index):
    import torch

    bf16 = torch.cuda.get_device_properties(gpu_index).major >= 8
    with _LOCK, torch.inference_mode(), torch.autocast("cuda", torch.bfloat16, enabled=bf16):
        yield


def build_predictor(gpu_index):
    from fireforgekit.engines.fate_sam.vendor.sam2.build_sam import build_sam2_video_predictor_fate

    if not CHECKPOINT.is_file():
        raise FileNotFoundError(f"FATE-SAM checkpoint missing: put sam2_hiera_large.pt in {CHECKPOINT.parent}")
    return build_sam2_video_predictor_fate("sam2_hiera_l.yaml", str(CHECKPOINT),
                                           device=_torch_device(gpu_index), mode="eval")


def load_model(gpu_index=0):
    # Cached: rebuilt only when the GPU, checkpoint or support files change.
    gpu_index = int(gpu_index)
    stamp = CHECKPOINT.stat().st_mtime_ns if CHECKPOINT.is_file() else None
    key = (gpu_index, stamp, support_stamp(SUPPORT))
    with _LOCK:
        if _CACHE.get("key") != key:
            _CACHE.clear()
            predictor = build_predictor(gpu_index)
            support = load_support(SUPPORT)
            with inference(gpu_index):
                features = extract_features(predictor, support.images, SAM_SIZE, SAM_SIZE)
            logging.info("FATE-SAM model loaded: %d support slices from %s", len(support.labels), SUPPORT)
            _CACHE.update(key=key, model=FateSamModel(predictor, support, features, gpu_index))
        return _CACHE["model"]
