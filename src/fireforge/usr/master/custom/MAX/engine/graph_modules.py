from functools import partial

from . import prior_pipeline as prior
from . import Reconstruction as recon


def prepare_reference(reference_image, tissue_mask):
    return prior.prepare_reference(reference_image, tissue_mask)


def apply_augmentations(prepared_reference, prepared_mask, *, max_augmentations=30):
    return prior.generate_augmentation_bank(
        prepared_reference,
        prepared_mask,
        max_augmentations=max_augmentations,
    )


def make_cnn_factory(*, device="cuda:0", feat_ch=64, n_blocks=15, residual_scale=1.0):
    """Defer building the CNN: train_modl_stage2 sets the seed before its weights are drawn."""
    return partial(
        recon.build_modl_cnn,
        device=device,
        feat_ch=feat_ch,
        n_blocks=n_blocks,
        residual_scale=residual_scale,
    )


def train_modl_with_modules(*args, denoiser, data_consistency, **kwargs):
    return recon.train_modl_stage2(
        *args,
        denoiser=denoiser,
        data_consistency=data_consistency,
        **kwargs,
    )
