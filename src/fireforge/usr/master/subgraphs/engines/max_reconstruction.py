def run_max_reconstruction(kspace, csm, tissue_mask, prior_model, reference_image):
    import fireforgekit.engines.max.graph_modules
    import fireforgekit.engines.max.Reconstruction
    import fireforgekit.engines.max.Reconstruction
    import fireforgekit.engines.max.Reconstruction
    import fireforgekit.engines.max.Reconstruction
    import fireforgekit.engines.max.graph_modules
    modl_cnn_cnn_module = fireforgekit.engines.max.graph_modules.make_cnn_factory(feat_ch=64, n_blocks=15, residual_scale=1.0, device='cuda:0')
    modl_dc_dc_module = fireforgekit.engines.max.Reconstruction.build_modl_data_consistency(max_iter=10, tol=1e-10)
    inr_prepare_fit_state = fireforgekit.engines.max.Reconstruction.prepare_inr_fit(kspace, csm, tissue_mask, use_prior=True, prior_model=prior_model, seed=3598, device='cuda:0')
    inr_optimize_fit_state = fireforgekit.engines.max.Reconstruction.optimize_inr_fit(inr_prepare_fit_state, steps=500, lr=0.005, latent_lr=0.0001, lambda_tv=0.0)
    inr_evaluate_x_inr, inr_evaluate_inr_model, inr_evaluate_latent_inp, _ = fireforgekit.engines.max.Reconstruction.evaluate_inr_fit(inr_optimize_fit_state)
    modl_unroll_recon_img, modl_unroll_dx = fireforgekit.engines.max.graph_modules.train_modl_with_modules(kspace, csm, tissue_mask, inr_evaluate_x_inr, reference_image, modl_steps=2000, modl_lr=0.0002, n_unrolls=8, dc_lambda_init=0.05, modl_patience=25, slice_batch_size=10, seed=3598, device='cuda:0', denoiser=modl_cnn_cnn_module, data_consistency=modl_dc_dc_module)
    return (modl_unroll_recon_img, modl_unroll_dx)
