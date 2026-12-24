from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from torch.optim import lr_scheduler

try:
    import tinycudann as tcnn
except ImportError:  # pragma: no cover - runtime availability depends on env
    tcnn = None


class HashEncodingINR_PreTraining(torch.nn.Module):
    """Hash-encoding INR for pre-training to embed the prior"""

    def __init__(self, latent_dim: int = 2) -> None:
        super().__init__()
        if tcnn is None:
            raise RuntimeError("MAX prior training requires tinycudann.")
        self.latent_dim = latent_dim

        encoding_config = {
            "otype": "Grid",
            "type": "Hash",
            "n_levels": 16,
            "n_features_per_level": 2,
            "log2_hashmap_size": 19,
            "base_resolution": 16,
            "per_level_scale": 2.0,
            "interpolation": "Linear",
        }
        network_config = {
            "otype": "FullyFusedMLP",
            "activation": "ReLU",
            "output_activation": "None",
            "n_neurons": 64,
            "n_hidden_layers": 3,
        }

        self.encoder = tcnn.Encoding(n_input_dims=3, encoding_config=encoding_config)
        self.latent_encoder = tcnn.Encoding(
            n_input_dims=latent_dim,
            encoding_config=encoding_config,
        )
        self.mlp = tcnn.Network(
            n_input_dims=self.encoder.n_output_dims + self.latent_encoder.n_output_dims,
            n_output_dims=1,
            network_config=network_config,
        )

    def forward(
        self,
        coords_01: torch.Tensor,
        latent_01: torch.Tensor | None = None,
    ) -> torch.Tensor:
        if latent_01 is None:
            latent_01 = torch.zeros(
                (coords_01.shape[0], self.latent_dim),
                dtype=coords_01.dtype,
                device=coords_01.device,
            )
        if latent_01.ndim != 2 or latent_01.shape[1] != self.latent_dim:
            raise ValueError(f"latent_01 must have shape (N, {self.latent_dim}).")
        if latent_01.shape[0] != coords_01.shape[0]:
            raise ValueError("latent_01 batch size must match coords_01 batch size.")

        enc_coord = self.encoder(coords_01.float())
        enc_latent = self.latent_encoder(latent_01.float())
        encodings = torch.cat([enc_coord, enc_latent], dim=-1)
        # tcnn may emit fp16; promote to fp32.
        return self.mlp(encodings).float()


def _normalize01_torch(x: torch.Tensor, eps: float = 1e-8) -> torch.Tensor:
    xmin = torch.amin(x)
    xmax = torch.amax(x)
    return (x - xmin) / torch.clamp(xmax - xmin, min=eps)


def _build_coords(nx: int, ny: int, nz: int, device: torch.device) -> torch.Tensor:
    x = torch.linspace(0.0, 1.0, nx, device=device)
    y = torch.linspace(0.0, 1.0, ny, device=device)
    z = torch.linspace(0.0, 1.0, nz, device=device)
    x, y, z = torch.meshgrid(x, y, z, indexing="ij")
    return torch.stack([x, y, z], dim=-1).reshape(-1, 3)


def _check_settings(*, steps, lr, lr_latent, device):
    if tcnn is None:
        raise RuntimeError("MAX prior training requires tinycudann.")
    if not str(device).startswith("cuda"):
        raise RuntimeError("MAX prior training requires a CUDA device such as 'cuda:0'.")
    if not torch.cuda.is_available():
        raise RuntimeError("MAX prior training requires CUDA, but CUDA is not available.")
    if steps <= 0:
        raise ValueError("steps must be > 0.")
    if lr <= 0 or lr_latent <= 0:
        raise ValueError("Learning rates must be > 0.")


def _check_images(augmented_images, foreground_mask):
    images = np.asarray(augmented_images)
    if images.ndim != 4 or len(images) == 0:
        raise ValueError("augmented_images must have shape (N, nx, ny, nz) with N > 0.")
    if np.iscomplexobj(images):
        images = np.abs(images)
    images = images.astype(np.float32)
    if not np.isfinite(images).all():
        raise ValueError("augmented_images contains NaN or infinite values.")

    mask = np.asarray(foreground_mask)
    if mask.shape != images.shape[1:]:
        raise ValueError("foreground_mask must match the spatial shape of augmented_images.")
    if not np.isfinite(mask).all():
        raise ValueError("foreground_mask contains NaN or infinite values.")
    if not np.any(mask > 0):
        raise ValueError("foreground_mask is empty.")
    return images, mask > 0


def _prepare_targets(images, foreground, device):
    """Normalize each image to [0, 1] and zero the background."""
    background = torch.from_numpy(~foreground).to(device)
    targets = torch.from_numpy(images).to(device)
    targets = targets.masked_fill(background, 0.0)
    targets = torch.stack([_normalize01_torch(target) for target in targets])
    return targets.masked_fill(background, 0.0)


def _predict_all(model, latents, coords, foreground, device):
    """Evaluate the trained network for every augmentation."""
    background = torch.from_numpy(~foreground).to(device)
    fits = torch.zeros((len(latents), *foreground.shape), dtype=torch.float32, device=device)
    with torch.no_grad():
        for index in range(len(latents)):
            latent = latents[index:index + 1].repeat(len(coords), 1)
            fit = model(coords, latent).reshape(foreground.shape)
            fits[index] = fit.masked_fill(background, 0.0)
    return fits.cpu().numpy()


def _save_artifacts(output_dir, model, arrays):
    """Write the weights MAX reconstruction can load, plus the fitted images for inspection."""
    from scipy.io import savemat

    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    torch.save(model.encoder.state_dict(), directory / "encoder.pt")
    torch.save(model.latent_encoder.state_dict(), directory / "latent_encoder.pt")
    torch.save(model.mlp.state_dict(), directory / "mlp.pt")
    np.savez_compressed(directory / "prior_embedding_meta.npz", **arrays)
    savemat(directory / "prior_embedding_final_maps.mat", arrays)


def INR_prior_embedding(
    augmented_images: np.ndarray,
    foreground_mask: np.ndarray,
    output_dir: str | Path | None = None,
    *,
    steps: int = 500,
    lr: float = 1e-3,
    lr_latent: float = 5e-5,
    log_every: int = 50,
    seed: int = 0,
    device: str = "cuda:0",
) -> tuple[nn.Module, np.ndarray]:
    """Train the MAX prior on all augmentations of the reference image.

    The network is shared, and each augmentation has its own latent code. One step visits
    every augmentation once. Returns the model and the loss of each step; the weights and
    fitted images are also saved when ``output_dir`` is given.
    """
    _check_settings(steps=steps, lr=lr, lr_latent=lr_latent, device=device)
    images, foreground = _check_images(augmented_images, foreground_mask)
    n_images = len(images)

    torch.manual_seed(seed)
    np.random.seed(seed)
    rng = np.random.default_rng(seed)

    dev = torch.device(device)
    coords = _build_coords(*foreground.shape, dev)
    targets = _prepare_targets(images, foreground, dev)
    foreground_flat = torch.from_numpy(foreground.astype(np.float32)).to(dev).reshape(-1, 1)

    latents = nn.Parameter(torch.randn((n_images, 2), dtype=torch.float32, device=dev))
    model = HashEncodingINR_PreTraining().to(dev)
    optimizer = torch.optim.Adam([
        {"params": model.parameters(), "lr": lr},
        {"params": [latents], "lr": lr_latent},
    ])
    scheduler = lr_scheduler.StepLR(optimizer, step_size=200, gamma=0.1)
    loss_fn = nn.L1Loss()

    loss_history = []
    for step in range(1, steps + 1):
        step_loss = 0.0
        for index in rng.permutation(n_images):
            optimizer.zero_grad(set_to_none=True)
            latent = latents[index:index + 1].repeat(len(coords), 1)
            predicted = model(coords, latent) * foreground_flat
            target = targets[index].reshape(-1, 1) * foreground_flat
            loss = loss_fn(predicted, target)
            loss.backward()
            optimizer.step()
            step_loss += loss.item()
        scheduler.step()

        step_loss /= n_images
        loss_history.append(step_loss)
        if step == 1 or step == steps or (log_every > 0 and step % log_every == 0):
            logging.info("MAX prior training step %d/%d: loss=%.6e", step, steps, step_loss)

    loss_history = np.asarray(loss_history, dtype=np.float32)
    if output_dir is not None:
        fits = _predict_all(model, latents, coords, foreground, dev)
        _save_artifacts(output_dir, model, {
            "fit_map": fits.mean(axis=0),
            "fit_maps_all": fits,
            "augmented_targets": targets.cpu().numpy(),
            "latent_inp": latents.detach().cpu().numpy(),
            "loss_history": loss_history,
        })
    return model, loss_history
