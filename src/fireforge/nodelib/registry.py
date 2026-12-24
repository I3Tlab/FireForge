from fireforge.nodelib.builtin.coils import (
    adaptive_coil_combine,
    coil_sensitivity_normalize,
    coil_sensitivity_smooth,
    coil_combine, 
    coil_reduction, 
    walsh_sensitivity_estimate
)


from fireforge.nodelib.builtin.img import (
    auto_scale, 
    crop, 
    gaussian_blur,
    invert_contrast,
    mask_image_combine,
    minmax_norm, 
    window_level,
    image_threshold
)

from fireforge.nodelib.builtin.io import (
    input_img,
    input_recon,
    output_img,
    output_kspace,
)

from fireforge.nodelib.builtin.subgraph import input_sg, output_sg

from fireforge.nodelib.builtin.kspace_processing import (
    kspace_center_crop,
    kspace_zero_pad,
    sampling_mask_apply,
    sampling_mask_generate,
    acs_extract,
    hanning_filter,
    kspace_mask,
    zero_fill
)

from fireforge.nodelib.builtin.multi_coil_processing import rss

from fireforge.nodelib.builtin.math import to_complex64, to_complex128, magnitude

from fireforge.nodelib.builtin.regularization import threshold

from fireforge.nodelib.builtin.reconstruction import (
    noise_covariance_estimate,
    normal_operator,
    zero_filled_recon,
    calibration_select,
    coil_compress_svd,
    compressed_sensing,
    data_consistency,
    espirit_calibration,
    fft1c,
    fft2c,
    fft3c,
    grappa,
    ifft1c,
    ifft2c,
    ifft3c,
    whitening,
    remove_ro_oversampling,
    sense,
    sense_adjoint,
    sense_forward,
)

from fireforge.nodelib.builtin.complex_data import (
    complex_conjugate,
    imag_part,
    real_part,
    complex_channels_merge,
    complex_channels_split,
    complex_from_mag_phase,
    phase,
)

REGISTRY = {
    "crop": crop.Crop,
    "output_img": output_img.OutputImg,
    "output_kspace": output_kspace.OutputKspace,
    "input_recon": input_recon.InputRecon,
    "input_img": input_img.InputImg,
    "input_subgraph":input_sg.InputSubgraph,
    "output_subgraph":output_sg.OutputSubgraph,
    "magnitude": magnitude.Magnitude,
    "to_complex64": to_complex64.ToComplex64,
    "to_complex128": to_complex128.ToComplex128,
    "minmax_norm": minmax_norm.MinMaxNormalize,
    "rss": rss.RSS,
    "walsh_sensitivity_estimate": walsh_sensitivity_estimate.WalshSensitivityEstimate,
    "coil_combine": coil_combine.CoilCombine,
    "window_level": window_level.WindowLevel,
    "acs_extract": acs_extract.ACSExtract,
    "auto_scale": auto_scale.AutoScale,
    "coil_reduction": coil_reduction.CoilReduction,
    "gaussian_blur": gaussian_blur.GaussianBlur,
    "hanning_filter": hanning_filter.HanningFilter,
    "kspace_mask": kspace_mask.KspaceMask, 
    "image_threshold": image_threshold.ImageThreshold,
    "zero_fill": zero_fill.ZeroFill,
    "invert_contrast": invert_contrast.InvertContrast,
    "mask_image_combine": mask_image_combine.MaskImageCombine,
    "whitening": whitening.Whitening,
    "calibration_select": calibration_select.CalibrationSelect,
    "remove_ro_oversampling": remove_ro_oversampling.RemoveROOversampling,
    "coil_compress_svd": coil_compress_svd.CoilCompressSVD,
    "espirit_calibration": espirit_calibration.ESPIRiTCalibration,
    "grappa": grappa.GRAPPA,
    "sense": sense.SENSE,
    "compressed_sensing": compressed_sensing.CompressedSense,
    "fft1c": fft1c.FFT1C,
    "fft2c": fft2c.FFT2C,
    "fft3c": fft3c.FFT3C,
    "ifft1c": ifft1c.IFFT1C,
    "ifft2c": ifft2c.IFFT2C,
    "ifft3c": ifft3c.IFFT3C,
    "sense_forward": sense_forward.SENSEForward,
    "sense_adjoint": sense_adjoint.SENSEAdjoint,
    "data_consistency": data_consistency.DataConsistency,
    "threshold": threshold.Threshold,
    "phase": phase.Phase,
    "complex_from_mag_phase": complex_from_mag_phase.ComplexFromMagPhase,
    "complex_channels_split": complex_channels_split.ComplexChannelsSplit,
    "complex_channels_merge": complex_channels_merge.ComplexChannelsMerge,
    "real_part": real_part.RealPart,
    "imag_part": imag_part.ImagPart,
    "complex_conjugate": complex_conjugate.ComplexConjugate,
    "sampling_mask_apply": sampling_mask_apply.SamplingMaskApply,
    "sampling_mask_generate": sampling_mask_generate.SamplingMaskGenerate,
    "kspace_zero_pad": kspace_zero_pad.KspaceZeroPad,
    "kspace_center_crop": kspace_center_crop.KspaceCenterCrop,
    "coil_sensitivity_normalize": coil_sensitivity_normalize.CoilSensitivityNormalize,
    "coil_sensitivity_smooth": coil_sensitivity_smooth.CoilSensitivitySmooth,
    "adaptive_coil_combine": adaptive_coil_combine.AdaptiveCoilCombine,
    "noise_covariance_estimate": noise_covariance_estimate.NoiseCovarianceEstimate,
    "normal_operator": normal_operator.NormalOperator,
    "zero_filled_recon": zero_filled_recon.ZeroFilledRecon,
}
