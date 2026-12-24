def run_max_acquisition_setup(kspace, reference_kspace, sampling_mask, reference_mask, mrd_header):
    import fireforge.nodelib.engine.reconstruction
    import fireforgekit.engines.max.Reconstruction
    import logging
    import fireforge.nodelib.engine.reconstruction
    import fireforge.nodelib.engine.reconstruction
    sampling_oversampling_kspace, sampling_oversampling_reference_kspace, sampling_oversampling_sampling_mask, sampling_oversampling_reference_mask = fireforge.nodelib.engine.reconstruction.remove_ro_oversampling_inputs(kspace, reference_kspace, sampling_mask, reference_mask, mrd_header)
    logging.debug('Estimating approximate tissue mask')
    tissue_mask_tissue_mask = fireforgekit.engines.max.Reconstruction.estimate_tissue_mask(sampling_oversampling_kspace, threshold_frac=0.12, closing_iters=2, fill_holes=True, keep_largest_component=True, min_component_frac=0.05, dilate_iters=2)
    logging.debug('Finished tissue mask estimation')
    sampling_calibration_calibration_kspace, sampling_calibration_calibration_mask, sampling_calibration_source = fireforge.nodelib.engine.reconstruction.calibration_select(sampling_oversampling_kspace, sampling_oversampling_reference_kspace, sampling_oversampling_sampling_mask, sampling_oversampling_reference_mask)
    csm_csm, csm_eigenvalue_maps = fireforge.nodelib.engine.reconstruction.espirit_calibration(sampling_calibration_calibration_kspace, kernel_size=6, threshold=0.02, crop=0.25, num_maps=1)
    return (sampling_oversampling_kspace, sampling_calibration_calibration_kspace, sampling_calibration_calibration_mask, csm_csm, tissue_mask_tissue_mask)
