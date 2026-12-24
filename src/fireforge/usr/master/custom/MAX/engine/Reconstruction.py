from __future__ import annotations

import copy
import logging
import random
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import torch
from scipy import ndimage
from torch import nn
from torch.nn import functional as F

try:
    import tinycudann as tcnn
except ImportError:  # pragma: no cover - runtime availability depends on env
    tcnn = None


def _require_cuda(device, stage):
    if not str(device).startswith("cuda"):
        raise RuntimeError(f"MAX {stage} requires a CUDA device such as 'cuda:0'.")
    if not torch.cuda.is_available():
        raise RuntimeError(f"MAX {stage} requires CUDA, but CUDA is not available.")
    return torch.device(device)


@contextmanager
def _deterministic():
    """Prefer deterministic kernels while a stage runs, then restore the global settings."""
    cudnn = torch.backends.cudnn
    old_deterministic = cudnn.deterministic
    old_benchmark = cudnn.benchmark
    old_algorithms = torch.are_deterministic_algorithms_enabled()
    old_warn_only = torch.is_deterministic_algorithms_warn_only_enabled()

    cudnn.deterministic = True
    cudnn.benchmark = False
    torch.use_deterministic_algorithms(True, warn_only=True)
    try:
        yield
    finally:
        cudnn.deterministic = old_deterministic
        cudnn.benchmark = old_benchmark
        torch.use_deterministic_algorithms(old_algorithms, warn_only=old_warn_only)


def _seed_everything(seed):
    torch.manual_seed(seed)
    np.random.seed(seed)
    random.seed(seed)


def _to_xyzc(array):
    """Convert FireForge's [coil, z, y, x] order to the [x, y, z, coil] used in this file."""
    xyzc = np.asarray(array).transpose(3, 2, 1, 0)
    return np.ascontiguousarray(xyzc).astype(np.complex64, copy=False)


def _tissue_mask_tensor(tissue_mask, device):
    binary = (np.asarray(tissue_mask) > 0).astype(np.float32)
    return torch.from_numpy(binary).to(device)


def _acquired_mask(kspace_t):
    """[x, y, z, coil] mask of the samples acquired in each slice (k-space is zero-filled)."""
    return (kspace_t.abs().sum(dim=3, keepdim=True) > 0).expand_as(kspace_t)


def _normalize_kspace(kspace_t):
    """Scale k-space by the peak of its zero-filled root-sum-of-squares image."""
    rss = torch.sqrt((_ifft2c_torch(kspace_t).abs() ** 2).sum(dim=3))
    scale = rss.max().clamp_min(1e-8)
    return kspace_t / scale, scale


class HashEncodingINR(nn.Module):
    """Mix two learned latent encodings and apply a spatially varying phase."""

    def __init__(self) -> None:
        super().__init__()
        if tcnn is None:
            raise RuntimeError("MAX reconstruction requires tinycudann.")
        grid = {
            "otype": "Grid",
            "type": "Hash",
            "n_levels": 16,
            "n_features_per_level": 2,
            "log2_hashmap_size": 19,
            "base_resolution": 16,
            "per_level_scale": 2.0,
            "interpolation": "Linear",
        }
        network = {
            "otype": "FullyFusedMLP",
            "activation": "ReLU",
            "output_activation": "None",
            "n_neurons": 64,
            "n_hidden_layers": 3,
        }
        self.shared_encoder = tcnn.Encoding(n_input_dims=3, encoding_config=grid)
        self.latent_encoder = tcnn.Encoding(n_input_dims=2, encoding_config=grid)
        self.latent_encoder2 = tcnn.Encoding(n_input_dims=2, encoding_config=grid)
        self.weight_net = tcnn.NetworkWithInputEncoding(
            n_input_dims=3,
            n_output_dims=2,
            encoding_config={"otype": "Frequency", "n_frequencies": 4},
            network_config=network,
        )
        self.mlp = tcnn.Network(
            n_input_dims=self.shared_encoder.n_output_dims + self.latent_encoder.n_output_dims,
            n_output_dims=2,
            network_config=network,
        )
        self.phase_net = tcnn.NetworkWithInputEncoding(
            n_input_dims=3,
            n_output_dims=2,
            encoding_config={"otype": "Frequency", "n_frequencies": 6},
            network_config=network,
        )

    def forward(self, coords_01: torch.Tensor, latent_01: torch.Tensor) -> torch.Tensor:
        encs = self.shared_encoder(coords_01.float())
        weights = torch.softmax(self.weight_net(coords_01.float()), dim=1)
        first = self.latent_encoder(latent_01[0])
        second = self.latent_encoder2(latent_01[1])
        mixed = first * weights[:, 0:1] + second * weights[:, 1:2]

        # tcnn may emit fp16; promote before forming complex tensors.
        channels = self.mlp(torch.cat([encs, mixed], dim=-1)).float()
        image = torch.complex(channels[:, :1], channels[:, 1:])
        phase_channels = self.phase_net(coords_01.float()).float()
        phase = torch.complex(phase_channels[:, :1], phase_channels[:, 1:])
        return image * (phase / torch.sqrt(phase.conj() * phase + 1e-8))

    def _load_prior_states(self, spatial, latent, freeze_loaded):
        # Both latent branches start from the same weights and stay independently trainable.
        self.shared_encoder.load_state_dict(spatial)
        self.latent_encoder.load_state_dict(latent)
        self.latent_encoder2.load_state_dict(latent)
        if freeze_loaded:
            self.shared_encoder.requires_grad_(False)

    def load_map_prior(self, prior_weight_dir: str | Path, *, freeze_loaded: bool = False) -> None:
        """Load encoder.pt and latent_encoder.pt written by the prior training."""
        directory = Path(prior_weight_dir)
        spatial = torch.load(directory / "encoder.pt", map_location="cpu", weights_only=True)
        latent = torch.load(directory / "latent_encoder.pt", map_location="cpu", weights_only=True)
        self._load_prior_states(spatial, latent, freeze_loaded)

    def load_map_prior_model(self, prior_model: nn.Module, *, freeze_loaded: bool = False) -> None:
        """Transfer a freshly trained prior without a filesystem round trip."""
        if not hasattr(prior_model, "encoder") or not hasattr(prior_model, "latent_encoder"):
            raise TypeError("prior_model must expose encoder and latent_encoder modules.")
        spatial = prior_model.encoder.state_dict()
        latent = prior_model.latent_encoder.state_dict()
        self._load_prior_states(spatial, latent, freeze_loaded)


# The FFT normalization, and the CG inner product taken over the whole slice batch, set the
# strength of the data consistency step; changing either changes the reconstruction.
def _fft2c_torch(x: torch.Tensor) -> torch.Tensor:
    x = torch.fft.ifftshift(x, dim=(0, 1))
    x = torch.fft.fftn(x, dim=(0, 1))
    return torch.fft.fftshift(x, dim=(0, 1))


def _ifft2c_torch(x: torch.Tensor) -> torch.Tensor:
    x = torch.fft.ifftshift(x, dim=(0, 1))
    x = torch.fft.ifftn(x, dim=(0, 1))
    return torch.fft.fftshift(x, dim=(0, 1))


def _A_forward(img: torch.Tensor, sens: torch.Tensor) -> torch.Tensor:
    """Image [x, y, z] to coil k-space [x, y, z, coil]."""
    return _fft2c_torch(img.unsqueeze(-1) * sens)


def _A_adjoint(kspace: torch.Tensor, sens: torch.Tensor) -> torch.Tensor:
    """Coil k-space [x, y, z, coil] to a coil-combined image [x, y, z]."""
    coil_img = _ifft2c_torch(kspace)
    return (coil_img * torch.conj(sens)).sum(dim=3)


def _complex_inner(x: torch.Tensor, y: torch.Tensor) -> torch.Tensor:
    return torch.sum(torch.conj(x) * y).real


def _cg_solve(
    apply_normal: Callable[[torch.Tensor], torch.Tensor],
    rhs: torch.Tensor,
    *,
    x_init: torch.Tensor | None = None,
    max_iter: int = 20,
    tol: float = 1e-10,
) -> torch.Tensor:
    x = torch.zeros_like(rhs) if x_init is None else x_init.clone()
    r = rhs - apply_normal(x)
    p = r.clone()
    rtr = _complex_inner(r, r)

    for _ in range(max_iter):
        if float(rtr.detach().item()) < float(tol):
            break
        ap = apply_normal(p)
        denom = _complex_inner(p, ap).clamp_min(1e-12)
        alpha = rtr / denom
        x = x + alpha * p
        r = r - alpha * ap
        rtr_new = _complex_inner(r, r)
        beta = rtr_new / (rtr + 1e-12)
        p = r + beta * p
        rtr = rtr_new
    return x


def _complex_to_2ch(x: torch.Tensor) -> torch.Tensor:
    """Complex [x, y, z] to the CNN's [z, real/imag, x, y]."""
    channels = torch.stack([x.real, x.imag], dim=0)
    return channels.permute(3, 0, 1, 2).contiguous().float()


def _twoch_to_complex(x: torch.Tensor) -> torch.Tensor:
    """Inverse of _complex_to_2ch."""
    image = torch.complex(x[:, 0], x[:, 1])
    return image.permute(1, 2, 0).contiguous()


class ResBlock2D(nn.Module):
    def __init__(self, channels: int = 64) -> None:
        super().__init__()
        self.conv1 = nn.Conv2d(channels, channels, kernel_size=3, padding=1, bias=False)
        self.conv2 = nn.Conv2d(channels, channels, kernel_size=3, padding=1, bias=False)
        self.act = nn.ReLU(inplace=True)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = self.act(self.conv1(x))
        h = self.conv2(h)
        return self.act(x + h)


def MixL1L2Loss(
    yhat: torch.Tensor,
    y: torch.Tensor,
    eps: float = 1e-6,
    scalar: float = 0.5,
) -> torch.Tensor:
    """Weighted sum of the relative L2 and relative L1 errors."""
    l2 = torch.norm(yhat - y) / (torch.norm(y) + eps)
    l1 = torch.norm(yhat - y, p=1) / (torch.norm(y, p=1) + eps)
    return scalar * l2 + scalar * l1


def _build_coords(nx: int, ny: int, nz: int, device: torch.device) -> torch.Tensor:
    x = torch.linspace(0.0, 1.0, nx, device=device)
    y = torch.linspace(0.0, 1.0, ny, device=device)
    z = torch.linspace(0.0, 1.0, nz, device=device)
    x, y, z = torch.meshgrid(x, y, z, indexing="ij")
    return torch.stack([x, y, z], dim=-1).reshape(-1, 3)


def _tv_loss_2d(x: torch.Tensor) -> torch.Tensor:
    dx = torch.abs(x[1:, :, :] - x[:-1, :, :]).mean()
    dy = torch.abs(x[:, 1:, :] - x[:, :-1, :]).mean()
    return dx + dy


# Self-supervised k-space splitting.
# All masks are [x, y, z, coil] and identical across coils; each slice is split separately.
ACS_BLOCK = (4, 4)          # centre of k-space, always kept for data consistency


def _shuffled_outside_acs(slice_mask: torch.Tensor, rng: np.random.Generator) -> torch.Tensor:
    """Return the sampled [x, y] positions outside the ACS block, in random order."""
    nx, ny = slice_mask.shape
    half_x, half_y = ACS_BLOCK[0] // 2, ACS_BLOCK[1] // 2
    outside = slice_mask.clone()
    outside[max(0, nx // 2 - half_x):nx // 2 + half_x,
            max(0, ny // 2 - half_y):ny // 2 + half_y] = False

    positions = torch.nonzero(outside, as_tuple=False)
    order = torch.from_numpy(rng.permutation(len(positions))).to(positions.device)
    return positions[order]


def _hold_out_validation(
    mask_t: torch.Tensor,
    *,
    val_ratio: float,
    rng: np.random.Generator,
) -> torch.Tensor:
    """Pick the samples used only to decide when to stop training."""
    val_mask = torch.zeros_like(mask_t, dtype=torch.bool)
    for z in range(mask_t.shape[2]):
        slice_mask = mask_t[:, :, z, 0] > 0
        if not slice_mask.any():
            continue
        positions = _shuffled_outside_acs(slice_mask, rng)
        if len(positions) < 3:
            continue            # too few to spare any
        n_val = round(val_ratio * len(positions))
        n_val = min(max(n_val, 1), len(positions) - 2)      # leave one for the loss and one for DC
        chosen = positions[:n_val]
        val_mask[chosen[:, 0], chosen[:, 1], z] = True
    return val_mask


def _split_dc_and_loss(
    mask_t: torch.Tensor,
    val_mask: torch.Tensor,
    *,
    train_loss_ratio: float,
    rng: np.random.Generator,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Split the samples not held out into data-consistency and training-loss samples."""
    dc_mask = (mask_t > 0) & ~val_mask
    loss_mask = torch.zeros_like(dc_mask)
    for z in range(mask_t.shape[2]):
        slice_mask = dc_mask[:, :, z, 0]
        if not slice_mask.any():
            continue
        positions = _shuffled_outside_acs(slice_mask, rng)
        if len(positions) < 2:
            continue            # keep a lone sample for data consistency
        n_loss = round(train_loss_ratio * len(positions))
        n_loss = min(max(n_loss, 1), len(positions) - 1)
        chosen = positions[:n_loss]
        loss_mask[chosen[:, 0], chosen[:, 1], z] = True
    return dc_mask & ~loss_mask, loss_mask


def _latent_to_voxel_latent(
    latent_param: torch.Tensor,
    nx: int,
    ny: int,
    nz: int,
) -> torch.Tensor:
    """Interpolate the latent grids to every voxel: [latent, voxel, channel]."""
    n_latent, _, _, _, n_ch = latent_param.shape
    latent = latent_param.permute(0, 4, 1, 2, 3)
    latent_up = F.interpolate(latent, size=(nx, ny, nz), mode="trilinear", align_corners=False)
    return latent_up.permute(0, 2, 3, 4, 1).reshape(n_latent, nx * ny * nz, n_ch)


def estimate_tissue_mask(
    kspace_np: np.ndarray,
    *,
    threshold_frac: float = 0.08,
    closing_iters: int = 2,
    fill_holes: bool = True,
    keep_largest_component: bool = True,
    min_component_frac: float = 0.01,
    dilate_iters: int = 0,
) -> np.ndarray:
    """Threshold each slice's root-sum-of-squares image and clean up the result.

    ``dilate_iters`` grows the final mask by that many pixels, so a higher
    ``threshold_frac`` can reject background without trimming the skin edge.
    """
    kspace_array = np.asarray(kspace_np)
    if kspace_array.ndim != 4:
        raise ValueError("kspace_np must have [coil, z, y, x] shape")
    kspace_4d = kspace_array.transpose(3, 2, 1, 0)

    images = np.fft.ifftshift(kspace_4d, axes=(0, 1))
    images = np.fft.ifft2(images, axes=(0, 1))
    images = np.fft.fftshift(images, axes=(0, 1))
    mag = np.sqrt(np.sum(np.abs(images) ** 2, axis=-1))

    nx, ny, nz = mag.shape
    mask = np.zeros((nx, ny, nz), dtype=bool)

    for z in range(nz):
        slice_mag = mag[:, :, z]
        max_val = slice_mag.max()
        if max_val <= 0:
            continue

        slice_mask = slice_mag > (threshold_frac * max_val)

        if fill_holes:
            slice_mask = ndimage.binary_fill_holes(slice_mask)

        if closing_iters > 0:
            slice_mask = ndimage.binary_closing(slice_mask, iterations=closing_iters)

        if keep_largest_component:
            labeled, n_components = ndimage.label(slice_mask)
            if n_components > 0:
                labels = np.arange(1, n_components + 1)
                sizes = ndimage.sum(slice_mask, labeled, index=labels)
                min_size = min_component_frac * slice_mag.size
                slice_mask = np.isin(labeled, labels[sizes >= min_size])

        if dilate_iters > 0:
            slice_mask = ndimage.binary_dilation(slice_mask, iterations=int(dilate_iters))

        mask[:, :, z] = slice_mask

    return mask.astype(np.float32)


@dataclass
class INRFitState:
    """Shared tensors and model passed between the three INR graph steps."""

    kspace_t: torch.Tensor
    sens_t: torch.Tensor
    tissue_mask_t: torch.Tensor
    mask_t: torch.Tensor
    scale: torch.Tensor
    coords: torch.Tensor
    latent_inp: nn.Parameter
    model: nn.Module
    completed_steps: int = 0


def prepare_inr_fit(
    kspace_np,
    csm_np,
    tissue_mask,
    *,
    use_prior=True,
    prior_dir=None,
    prior_model=None,
    seed=3598,
    device="cuda:0",
):
    """Normalize measured data, build coordinates, and transfer the prior."""
    device_obj = _require_cuda(device, "INR training")
    if tcnn is None:
        raise RuntimeError("MAX INR training requires tinycudann.")
    _seed_everything(int(seed))
    torch.cuda.set_device(device_obj)       # tinycudann allocates on the current device

    kspace_t = torch.from_numpy(_to_xyzc(kspace_np)).to(device_obj)
    sens_t = torch.from_numpy(_to_xyzc(csm_np)).to(device_obj)
    tissue_mask_t = _tissue_mask_tensor(tissue_mask, device_obj)
    if sens_t.shape != kspace_t.shape:
        raise ValueError(
            f"csm {tuple(sens_t.shape)} and kspace {tuple(kspace_t.shape)} must match"
        )
    if tissue_mask_t.shape != kspace_t.shape[:3]:
        raise ValueError(
            f"tissue_mask must be [x, y, z] = {tuple(kspace_t.shape[:3])}, "
            f"got {tuple(tissue_mask_t.shape)}"
        )

    mask_t = _acquired_mask(kspace_t)
    kspace_t, scale = _normalize_kspace(kspace_t)
    nx, ny, nz, _ = kspace_t.shape
    coords = _build_coords(nx, ny, nz, device=device_obj)

    # Two latent fields vary along x and are shared across y and slices.
    latent = torch.randn((2, nx, 1, 1, 2), dtype=torch.float32, device=device_obj)
    latent_inp = nn.Parameter(latent)

    model = HashEncodingINR().to(device_obj)
    if use_prior and prior_model is not None:
        model.load_map_prior_model(prior_model, freeze_loaded=True)
    elif use_prior and prior_dir is not None:
        model.load_map_prior(prior_dir, freeze_loaded=True)

    return INRFitState(
        kspace_t=kspace_t,
        sens_t=sens_t,
        tissue_mask_t=tissue_mask_t,
        mask_t=mask_t,
        scale=scale,
        coords=coords,
        latent_inp=latent_inp,
        model=model,
    )


def _predict_inr(state):
    nx, ny, nz, _ = state.kspace_t.shape
    voxel_latent = _latent_to_voxel_latent(state.latent_inp, nx, ny, nz)
    image = state.model(state.coords, voxel_latent).reshape(nx, ny, nz)
    return image * state.tissue_mask_t


def optimize_inr_fit(state, *, steps=500, lr=5e-3, latent_lr=1e-4, lambda_tv=0.0):
    """Fit the INR and latent codes to the acquired k-space samples."""
    steps = int(steps)
    logging.info(
        "Stage 1 INR training started: steps=%d, lr=%g, latent_lr=%g, lambda_tv=%g",
        steps, lr, latent_lr, lambda_tv,
    )
    optimizer = torch.optim.Adam([
        {"params": state.model.parameters(), "lr": lr},
        {"params": [state.latent_inp], "lr": latent_lr},
    ])
    scheduler = torch.optim.lr_scheduler.StepLR(optimizer, step_size=max(1, steps // 2), gamma=0.1)
    log_interval = max(1, steps // 10)
    measured = torch.view_as_real(state.kspace_t[state.mask_t]).float()

    with _deterministic():
        for step in range(1, steps + 1):
            optimizer.zero_grad(set_to_none=True)
            image = _predict_inr(state)
            predicted = _A_forward(image, state.sens_t)[state.mask_t]
            dc_loss = F.l1_loss(torch.view_as_real(predicted).float(), measured)
            tv_loss = _tv_loss_2d(image.real) + _tv_loss_2d(image.imag)
            loss = dc_loss + float(lambda_tv) * tv_loss
            loss.backward()
            optimizer.step()
            scheduler.step()

            if step == 1 or step % log_interval == 0 or step == steps:
                logging.info(
                    "Stage 1 INR training step %d/%d: loss=%.6e, dc_loss=%.6e, tv_loss=%.6e",
                    step, steps, loss.item(), dc_loss.item(), tv_loss.item(),
                )

    state.completed_steps = steps
    return state


def evaluate_inr_fit(state):
    """Evaluate the fitted INR and restore the original intensity and axes."""
    with torch.no_grad():
        x_inr = _predict_inr(state) * state.scale
    logging.info("Stage 1 INR training completed after %d steps", state.completed_steps)
    x_inr = x_inr.cpu().numpy().transpose(2, 1, 0)
    return x_inr, state.model, state.latent_inp, float(state.scale.item())


class GuidedDenoiser(nn.Module):
    """Residual CNN on the real image, the imaginary image and the reference image."""

    def __init__(self, feat_ch=64, n_blocks=15, residual_scale=1.0):
        super().__init__()
        self.residual_scale = float(residual_scale)
        self.head = nn.Conv2d(3, feat_ch, 3, padding=1, bias=False)
        self.blocks = nn.Sequential(*[ResBlock2D(feat_ch) for _ in range(n_blocks)])
        self.tail = nn.Conv2d(feat_ch, 2, 3, padding=1, bias=False)
        nn.init.zeros_(self.tail.weight)        # start as the identity

    def forward(self, x_2ch, guide):
        # Image and reference are normalized per slice.
        norm = torch.sqrt(torch.mean(x_2ch * x_2ch, dim=(1, 2, 3), keepdim=True) + 1e-8)
        guide = guide / (torch.amax(guide, dim=(1, 2, 3), keepdim=True) + 1e-8)

        features = self.head(torch.cat([x_2ch / norm, guide], dim=1))
        features = self.blocks(features)
        return x_2ch + self.residual_scale * self.tail(features) * norm


class MoDLDataConsistency(nn.Module):
    """Conjugate-gradient data consistency reused at every MoDL unroll."""

    def __init__(self, max_iter: int = 10, tol: float = 1e-10) -> None:
        super().__init__()
        self.max_iter = int(max_iter)
        self.tol = float(tol)

    def forward(self, x_cnn, sens_t, mask_t, atb, lam):
        def normal_op(v):
            return _A_adjoint(_A_forward(v, sens_t) * mask_t, sens_t) + lam * v

        return _cg_solve(normal_op, atb + lam * x_cnn, max_iter=self.max_iter, tol=self.tol)


def build_modl_cnn(*, device="cuda:0", feat_ch=64, n_blocks=15, residual_scale=1.0):
    """Construct the shared reference-guided CNN with configurable capacity/gain."""
    if int(feat_ch) < 1 or int(n_blocks) < 0:
        raise ValueError("feat_ch must be positive and n_blocks must be nonnegative")
    if not np.isfinite(residual_scale) or float(residual_scale) < 0:
        raise ValueError("residual_scale must be finite and nonnegative")
    return GuidedDenoiser(int(feat_ch), int(n_blocks), residual_scale).to(device)


def build_modl_data_consistency(*, max_iter=10, tol=1e-10):
    return MoDLDataConsistency(max_iter=max_iter, tol=tol)


class INRInitMoDLCGNet(nn.Module):
    """Alternate the shared reference-guided CNN and CG data consistency."""

    def __init__(self, denoiser, n_unrolls, dc_lambda_init=0.05, data_consistency=None):
        super().__init__()
        self.denoiser = denoiser
        self.n_unrolls = int(n_unrolls)
        self.data_consistency = data_consistency or MoDLDataConsistency()
        self.dc_lambda = nn.Parameter(torch.tensor([float(dc_lambda_init)]))

    def forward(self, x_init, sens_t, kspace_meas, mask_t, tissue_mask_t, guide):
        x = x_init
        atb = _A_adjoint(kspace_meas * mask_t, sens_t)
        lam = self.dc_lambda[0]
        guide = guide.permute(2, 0, 1).unsqueeze(1).float()

        for _ in range(self.n_unrolls):
            x_cnn = self.denoiser(_complex_to_2ch(x), guide)
            x_cnn = _twoch_to_complex(x_cnn) * tissue_mask_t
            x = self.data_consistency(x_cnn, sens_t, mask_t, atb, lam) * tissue_mask_t
        return x


VAL_RATIO = 0.05            # acquired samples held out for validation
TRAIN_LOSS_RATIO = 0.4      # share of the rest used for the loss; the others feed data consistency
SPLIT_SEED = 0
LOG_EVERY = 25


@dataclass
class MoDLData:
    """Normalized inputs of the second stage, all with [x, y, z] as leading axes."""

    kspace_t: torch.Tensor
    sens_t: torch.Tensor
    mask_t: torch.Tensor
    tissue_mask_t: torch.Tensor
    guide: torch.Tensor
    x_init: torch.Tensor
    scale: torch.Tensor

    @property
    def n_slices(self):
        return self.x_init.shape[2]


def _prepare_modl_data(kspace_np, csm_np, tissue_mask, x_inr_np, reference_image, device):
    tissue_mask_t = _tissue_mask_tensor(tissue_mask, device)
    reference = np.abs(np.asarray(reference_image)).astype(np.float32)
    if reference.shape != tuple(tissue_mask_t.shape):
        raise ValueError(
            f"reference image {reference.shape} and tissue mask {tuple(tissue_mask_t.shape)} "
            "must use the same [x, y, z] grid"
        )
    guide = torch.from_numpy(reference).to(device) * tissue_mask_t

    kspace_t = torch.from_numpy(_to_xyzc(kspace_np)).to(device)
    mask_t = _acquired_mask(kspace_t)
    kspace_t, scale = _normalize_kspace(kspace_t)

    x_init = np.asarray(x_inr_np).transpose(2, 1, 0)
    x_init = np.ascontiguousarray(x_init).astype(np.complex64)

    return MoDLData(
        kspace_t=kspace_t,
        sens_t=torch.from_numpy(_to_xyzc(csm_np)).to(device),
        mask_t=mask_t,
        tissue_mask_t=tissue_mask_t,
        guide=guide,
        x_init=torch.from_numpy(x_init).to(device) / scale,
        scale=scale,
    )


def _build_modl_net(denoiser, data_consistency, *, n_unrolls, dc_lambda_init, seed, device):
    # Seed before drawing the CNN weights, and again so that training does not depend on
    # how many random numbers the CNN used.
    _seed_everything(seed)
    if denoiser is None:
        denoiser = build_modl_cnn(device=device)
    elif not isinstance(denoiser, nn.Module):
        denoiser = denoiser()
    _seed_everything(seed)
    return INRInitMoDLCGNet(denoiser, n_unrolls, dc_lambda_init, data_consistency).to(device)


def _reconstruct_slices(net, data, slices, dc_mask):
    return net(
        data.x_init[:, :, slices],
        data.sens_t[:, :, slices],
        data.kspace_t[:, :, slices],
        dc_mask[:, :, slices],
        data.tissue_mask_t[:, :, slices],
        data.guide[:, :, slices],
    )


def _kspace_loss(image, data, slices, loss_mask):
    """Compare an image with the measured k-space at the samples in loss_mask."""
    selected = loss_mask[:, :, slices]
    predicted = _A_forward(image, data.sens_t[:, :, slices])[selected]
    measured = data.kspace_t[:, :, slices][selected]
    return MixL1L2Loss(
        torch.view_as_real(predicted).float(),
        torch.view_as_real(measured).float(),
    )


def _train_epoch(net, optimizer, data, dc_mask, loss_mask, batch_size):
    order = torch.randperm(data.n_slices, device=data.x_init.device)
    losses = []
    for batch in order.split(batch_size):
        slices = torch.sort(batch).values
        optimizer.zero_grad(set_to_none=True)
        image = _reconstruct_slices(net, data, slices, dc_mask)
        loss = _kspace_loss(image, data, slices, loss_mask)
        loss.backward()
        optimizer.step()
        losses.append(loss.item())
    return float(np.mean(losses))


@torch.no_grad()
def _validation_loss(net, data, dc_mask, val_mask, batch_size):
    losses = []
    for slices in torch.arange(data.n_slices, device=data.x_init.device).split(batch_size):
        image = _reconstruct_slices(net, data, slices, dc_mask)
        losses.append(_kspace_loss(image, data, slices, val_mask).item())
    return float(np.mean(losses))


def _train_modl_net(net, data, *, steps, lr, patience, batch_size):
    """Train until the validation loss stops improving, then restore the best weights."""
    optimizer = torch.optim.Adam(net.parameters(), lr=lr)

    # The validation samples are fixed; the others are split again every epoch.
    split_rng = np.random.default_rng(SPLIT_SEED)
    val_seed = split_rng.integers(0, 2**31 - 1)
    epoch_seeds = split_rng.integers(0, 2**31 - 1, size=steps)
    val_mask = _hold_out_validation(
        data.mask_t,
        val_ratio=VAL_RATIO,
        rng=np.random.default_rng(val_seed),
    )

    best_state = copy.deepcopy(net.state_dict())
    best_loss = float("inf")
    best_epoch = 0
    epoch = 0

    for epoch in range(1, steps + 1):
        dc_mask, loss_mask = _split_dc_and_loss(
            data.mask_t,
            val_mask,
            train_loss_ratio=TRAIN_LOSS_RATIO,
            rng=np.random.default_rng(epoch_seeds[epoch - 1]),
        )
        train_loss = _train_epoch(net, optimizer, data, dc_mask, loss_mask, batch_size)
        val_loss = _validation_loss(net, data, dc_mask, val_mask, batch_size)
        if not np.isfinite(val_loss):
            raise FloatingPointError(f"Stage 2 MoDL validation loss is not finite at epoch {epoch}")

        if val_loss < best_loss:
            best_state = copy.deepcopy(net.state_dict())
            best_loss = val_loss
            best_epoch = epoch
        bad_epochs = epoch - best_epoch

        if epoch == 1 or epoch % LOG_EVERY == 0 or epoch == steps:
            logging.info(
                "Stage 2 MoDL epoch %d/%d: train_loss=%.6e, val_loss=%.6e, "
                "best_val_loss=%.6e (epoch %d), bad_epochs=%d/%d",
                epoch, steps, train_loss, val_loss, best_loss, best_epoch, bad_epochs, patience,
            )
        if bad_epochs >= patience:
            logging.info(
                "Stage 2 MoDL early stopping at epoch %d/%d after %d epochs without "
                "validation improvement",
                epoch, steps, bad_epochs,
            )
            break

    net.load_state_dict(best_state)
    logging.info(
        "Stage 2 MoDL training completed after %d epoch(s); best epoch %d, "
        "best validation loss=%.6e",
        epoch, best_epoch, best_loss,
    )


@torch.no_grad()
def _reconstruct_volume(net, data, batch_size):
    """Apply the network with all acquired samples used for data consistency."""
    images = []
    for slices in torch.arange(data.n_slices, device=data.x_init.device).split(batch_size):
        images.append(_reconstruct_slices(net, data, slices, data.mask_t))
    return torch.cat(images, dim=2)


def train_modl_stage2(
    kspace_np,
    csm_np,
    tissue_mask,
    x_inr_np,
    reference_image,
    *,
    modl_steps=2000,
    modl_lr=2e-4,
    n_unrolls=8,
    dc_lambda_init=0.05,
    modl_patience=25,
    slice_batch_size=10,
    seed=3598,
    device="cuda:0",
    denoiser: nn.Module | Callable[[], nn.Module] | None = None,
    data_consistency: nn.Module | None = None,
):
    """Refine the INR image with the reference-guided MoDL network.

    Returns the image and its difference from the INR image, both [z, y, x].
    """
    device_obj = _require_cuda(device, "MoDL training")
    batch_size = max(1, int(slice_batch_size))
    logging.info(
        "Stage 2 MoDL training started: steps=%d, lr=%g, unrolls=%d, patience=%d, "
        "slice_batch=%d, device=%s",
        modl_steps, modl_lr, n_unrolls, modl_patience, batch_size, device,
    )

    data = _prepare_modl_data(
        kspace_np, csm_np, tissue_mask, x_inr_np, reference_image, device_obj,
    )
    net = _build_modl_net(
        denoiser,
        data_consistency,
        n_unrolls=n_unrolls,
        dc_lambda_init=dc_lambda_init,
        seed=int(seed),
        device=device_obj,
    )
    with _deterministic():
        _train_modl_net(
            net,
            data,
            steps=int(modl_steps),
            lr=modl_lr,
            patience=int(modl_patience),
            batch_size=batch_size,
        )
        image = _reconstruct_volume(net, data, batch_size)

    recon_img = (image * data.scale).cpu().numpy().transpose(2, 1, 0)
    dx = ((image - data.x_init) * data.scale).cpu().numpy().transpose(2, 1, 0)
    return recon_img, dx
