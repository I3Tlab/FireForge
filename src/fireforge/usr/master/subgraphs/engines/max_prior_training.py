def run_max_prior_training(reference_image, tissue_mask):
    import fireforgekit.engines.max.graph_modules
    import fireforgekit.engines.max.graph_modules
    import fireforgekit.engines.max.prior_pipeline
    augmentations_prepare_prepared_reference, augmentations_prepare_prepared_mask = fireforgekit.engines.max.graph_modules.prepare_reference(reference_image, tissue_mask)
    augmentations_augment_augmentations = fireforgekit.engines.max.graph_modules.apply_augmentations(augmentations_prepare_prepared_reference, augmentations_prepare_prepared_mask, max_augmentations=30)
    prior_prior_model, _ = fireforgekit.engines.max.prior_pipeline.train_prior_from_bank(augmentations_augment_augmentations, tissue_mask, steps=500, lr=0.001, latent_lr=5e-05, device='cuda:0', output_dir=None)
    return prior_prior_model
