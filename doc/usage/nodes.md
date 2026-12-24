# Built-in node reference

Use these identifiers as the node type in FFDev, as in `ff.add_node("inverse", "ifft2c")`. The
editor uses display labels such as **IFFT2C** and **OutputImg**. Click a node identifier
to open its declaration.

Ports are listed as `inputs → outputs`; `—` means none. An input marked `?`
may remain disconnected. Parameter values shown are defaults; choice options
appear in parentheses. See [Your first reconstruction](../start.md) for editing.

For reconstruction templates that return images, finish with `output_img`.
`output_kspace` sets the template's result to k-space; use a template that
handles that result rather than the standard image-formatting templates.

## Input and output

| Node | Purpose | Inputs → outputs | Parameter defaults |
| --- | --- | --- | --- |
| [input_recon](../../src/fireforge/nodelib/builtin/io/input_recon.py) | Expose reconstruction inputs. | — → `kspace`, `reference_kspace`, `noise`, `phasecorr`, `navigator`, `sampling_mask`, `reference_mask`, `acquisition_headers`, `reference_headers`, `mrd_header` | — |
| [input_img](../../src/fireforge/nodelib/builtin/io/input_img.py) | Expose image inputs, for graphs that process images instead of k-space. | — → `image`, `image_headers`, `image_meta`, `mrd_header` | — |
| [output_img](../../src/fireforge/nodelib/builtin/io/output_img.py) | Set the image returned to the template. | `img` → — | — |
| [output_kspace](../../src/fireforge/nodelib/builtin/io/output_kspace.py) | Set the value returned to the template as k-space. | `kspace` → — | — |
| [input_subgraph](../../src/fireforge/nodelib/builtin/subgraph/input_sg.py) | Expose external inputs to a subgraph. | — → `node` | — |
| [output_subgraph](../../src/fireforge/nodelib/builtin/subgraph/output_sg.py) | Collect a subgraph's return values. | `node` → — | — |

## K-space processing

| Node | Purpose | Inputs → outputs | Parameter defaults |
| --- | --- | --- | --- |
| [sampling_mask_generate](../../src/fireforge/nodelib/builtin/kspace_processing/sampling_mask_generate.py) | Generate a seeded ky-line sampling mask, including central ACS lines. | `kspace` → `sampling_mask` | `acceleration=4`; `acs_lines=24`; `pattern='uniform'` (`uniform`, `variable_density`); `density_power=2.0`; `seed=0` |
| [sampling_mask_apply](../../src/fireforge/nodelib/builtin/kspace_processing/sampling_mask_apply.py) | Zero samples outside a sampling mask. | `kspace`, `sampling_mask` → `kspace` | — |
| [kspace_zero_pad](../../src/fireforge/nodelib/builtin/kspace_processing/kspace_zero_pad.py) | Pad to target in-plane sizes while keeping DC centered; 0 keeps an axis. | `kspace` → `kspace` | `size_y=0`; `size_x=0` |
| [kspace_center_crop](../../src/fireforge/nodelib/builtin/kspace_processing/kspace_center_crop.py) | Crop to target in-plane sizes while keeping DC centered; 0 keeps an axis. | `kspace` → `kspace` | `size_y=24`; `size_x=0` |
| [acs_extract](../../src/fireforge/nodelib/builtin/kspace_processing/acs_extract.py) | Extract central calibration lines. | `kspace` → `acs` | `acs_lines=24` |
| [hanning_filter](../../src/fireforge/nodelib/builtin/kspace_processing/hanning_filter.py) | Apply a Hanning window in-plane. | `kspace` → `kspace` | `filter_width=0.5` |
| [kspace_mask](../../src/fireforge/nodelib/builtin/kspace_processing/kspace_mask.py) | Undersample while preserving central ACS lines. | `kspace` → `kspace` | `accelerations=4`; `acs_lines=24` |
| [zero_fill](../../src/fireforge/nodelib/builtin/kspace_processing/zero_fill.py) | Add centered zero padding. | `kspace` → `kspace` | `pad_x=10`; `pad_y=10` |
| [remove_ro_oversampling](../../src/fireforge/nodelib/builtin/reconstruction/remove_ro_oversampling.py) | Remove readout oversampling using the MRD header. | `kspace`, `reference_kspace?`, `sampling_mask?`, `reference_mask?`, `mrd_header` → `kspace`, `reference_kspace`, `sampling_mask`, `reference_mask` | — |

## Calibration and coils

| Node | Purpose | Inputs → outputs | Parameter defaults |
| --- | --- | --- | --- |
| [noise_covariance_estimate](../../src/fireforge/nodelib/builtin/reconstruction/noise_covariance_estimate.py) | Estimate receiver noise covariance as N N^H / sample count. | `noise` → `covariance` | — |
| [coil_sensitivity_normalize](../../src/fireforge/nodelib/builtin/coils/coil_sensitivity_normalize.py) | Normalize maps to unit RSS over coils, preserving zero support. | `csm` → `csm` | — |
| [coil_sensitivity_smooth](../../src/fireforge/nodelib/builtin/coils/coil_sensitivity_smooth.py) | Smooth maps in-plane and renormalize, preserving zero support. | `csm` → `csm` | `sigma=1.0` |
| [adaptive_coil_combine](../../src/fireforge/nodelib/builtin/coils/adaptive_coil_combine.py) | Estimate Walsh maps from coil images and combine them using NumPy/SciPy. | `coil_img` → `img`, `csm` | `block_size=7`; `iterations=8` |
| [whitening](../../src/fireforge/nodelib/builtin/reconstruction/whitening.py) | Whiten data using noise samples (BART). | `kspace`, `noise` → `kspace`, `whitener`, `covariance` | `normalize=False` |
| [calibration_select](../../src/fireforge/nodelib/builtin/reconstruction/calibration_select.py) | Choose reference calibration when available, otherwise imaging data. | `kspace`, `reference_kspace`, `sampling_mask`, `reference_mask` → `calibration_kspace`, `calibration_mask`, `source` | — |
| [coil_compress_svd](../../src/fireforge/nodelib/builtin/reconstruction/coil_compress_svd.py) | Apply an SVD coil compression transform (BART); 0 keeps all coils. | `kspace`, `calibration_kspace` → `kspace`, `calibration_kspace`, `compression_matrix` | `n_coils=0` |
| [walsh_sensitivity_estimate](../../src/fireforge/nodelib/builtin/coils/walsh_sensitivity_estimate.py) | Estimate sensitivity maps with Walsh calibration (BART). | `calibration_kspace` → `csm` | `calibration_size=24`; `block_size=20` |
| [espirit_calibration](../../src/fireforge/nodelib/builtin/reconstruction/espirit_calibration.py) | Estimate sensitivity and eigenvalue maps (BART). | `calibration_kspace` → `csm`, `eigenvalue_maps` | `kernel_size=6`; `threshold=0.02`; `crop=0.8`; `num_maps=1` |
| [coil_combine](../../src/fireforge/nodelib/builtin/coils/coil_combine.py) | Combine coil images using sensitivity maps. | `coil_img`, `csm` → `img` | — |
| [coil_reduction](../../src/fireforge/nodelib/builtin/coils/coil_reduction.py) | Keep the highest-energy coil images. | `coil_img` → `coil_img` | `n_coils=15` |

## Fourier transforms and encoding

| Node | Purpose | Inputs → outputs | Parameter defaults |
| --- | --- | --- | --- |
| [normal_operator](../../src/fireforge/nodelib/builtin/reconstruction/normal_operator.py) | Apply E^H E with the orthonormal SENSE operators. | `img`, `csm`, `sampling_mask` → `img` | — |
| [fft1c](../../src/fireforge/nodelib/builtin/reconstruction/fft1c.py) | Centered, orthonormal 1D Fourier transform. | `img` → `kspace` | — |
| [fft2c](../../src/fireforge/nodelib/builtin/reconstruction/fft2c.py) | Centered, orthonormal 2D Fourier transform. | `img` → `kspace` | — |
| [fft3c](../../src/fireforge/nodelib/builtin/reconstruction/fft3c.py) | Centered, orthonormal 3D Fourier transform. | `img` → `kspace` | — |
| [ifft1c](../../src/fireforge/nodelib/builtin/reconstruction/ifft1c.py) | Centered, orthonormal 1D inverse Fourier transform. | `kspace` → `coil_img` | — |
| [ifft2c](../../src/fireforge/nodelib/builtin/reconstruction/ifft2c.py) | Centered, orthonormal 2D inverse Fourier transform. | `kspace` → `coil_img` | — |
| [ifft3c](../../src/fireforge/nodelib/builtin/reconstruction/ifft3c.py) | Centered, orthonormal 3D inverse Fourier transform. | `kspace` → `coil_img` | — |
| [sense_forward](../../src/fireforge/nodelib/builtin/reconstruction/sense_forward.py) | Apply sensitivity encoding and a sampling mask. | `img`, `csm`, `sampling_mask` → `kspace` | — |
| [sense_adjoint](../../src/fireforge/nodelib/builtin/reconstruction/sense_adjoint.py) | Apply the adjoint sensitivity encoding operator. | `kspace`, `csm`, `sampling_mask` → `img` | — |
| [data_consistency](../../src/fireforge/nodelib/builtin/reconstruction/data_consistency.py) | Replace or blend acquired k-space samples. | `predicted_kspace`, `acquired_kspace`, `sampling_mask` → `kspace` | `mode='hard'` (`hard`, `soft`); `weight=1.0` |

## Reconstruction and coil combination

| Node | Purpose | Inputs → outputs | Parameter defaults |
| --- | --- | --- | --- |
| [zero_filled_recon](../../src/fireforge/nodelib/builtin/reconstruction/zero_filled_recon.py) | Mask k-space, apply IFFT2C, and combine coils with RSS. | `kspace`, `sampling_mask` → `img` | — |
| [grappa](../../src/fireforge/nodelib/builtin/reconstruction/grappa.py) | Reconstruct missing Cartesian samples with pygrappa. | `kspace`, `calibration_kspace`, `sampling_mask`, `calibration_mask` → `kspace` | `kernel_height=5`; `kernel_width=5`; `regularization=0.01` |
| [sense](../../src/fireforge/nodelib/builtin/reconstruction/sense.py) | Iterative SENSE reconstruction (BART). | `kspace`, `csm`, `sampling_mask` → `img`, `residual` | `regularization=0.0`; `iterations=30`; `gpu=False` |
| [compressed_sensing](../../src/fireforge/nodelib/builtin/reconstruction/compressed_sensing.py) | Wavelet/TV regularized reconstruction (BART). | `kspace`, `csm`, `sampling_mask` → `img`, `residual` | `wavelet_weight=0.001`; `tv_weight=0.0`; `iterations=100`; `gpu=False` |
| [rss](../../src/fireforge/nodelib/builtin/multi_coil_processing/rss.py) | Root-sum-of-squares coil combination. | `coil_img` → `img` | — |

## Complex values and math

| Node | Purpose | Inputs → outputs | Parameter defaults |
| --- | --- | --- | --- |
| [real_part](../../src/fireforge/nodelib/builtin/complex_data/real_part.py) | Extract the real component. | `array` → `real` | — |
| [imag_part](../../src/fireforge/nodelib/builtin/complex_data/imag_part.py) | Extract the imaginary component. | `array` → `imag` | — |
| [complex_conjugate](../../src/fireforge/nodelib/builtin/complex_data/complex_conjugate.py) | Conjugate numeric values. | `array` → `array` | — |
| [magnitude](../../src/fireforge/nodelib/builtin/math/magnitude.py) | Absolute value of an array. | `array` → `array` | — |
| [to_complex64](../../src/fireforge/nodelib/builtin/math/to_complex64.py) | Cast values to complex64. | `array` → `array` | — |
| [to_complex128](../../src/fireforge/nodelib/builtin/math/to_complex128.py) | Cast values to complex128. | `array` → `array` | — |
| [phase](../../src/fireforge/nodelib/builtin/complex_data/phase.py) | Extract phase in radians. | `array` → `phase` | — |
| [complex_from_mag_phase](../../src/fireforge/nodelib/builtin/complex_data/complex_from_mag_phase.py) | Combine magnitude and phase into complex values. | `magnitude`, `phase` → `array` | — |
| [complex_channels_split](../../src/fireforge/nodelib/builtin/complex_data/complex_channels_split.py) | Stack real and imaginary values along a channel axis. | `array` → `channels` | `axis=-1` |
| [complex_channels_merge](../../src/fireforge/nodelib/builtin/complex_data/complex_channels_merge.py) | Combine real and imaginary channels into complex values. | `channels` → `array` | `axis=-1` |
| [threshold](../../src/fireforge/nodelib/builtin/regularization/threshold.py) | Apply soft or hard magnitude thresholding. | `array` → `array` | `mode='soft'` (`soft`, `hard`); `threshold=0.0` |

## Image processing

| Node | Purpose | Inputs → outputs | Parameter defaults |
| --- | --- | --- | --- |
| [auto_scale](../../src/fireforge/nodelib/builtin/img/auto_scale.py) | Scale magnitudes to [0, 1] with percentile clipping. | `img` → `img` | `low_pct=1`; `high_pct=99` |
| [crop](../../src/fireforge/nodelib/builtin/img/crop.py) | Center-crop an image. | `img` → `img` | `width=512`; `height=512` |
| [gaussian_blur](../../src/fireforge/nodelib/builtin/img/gaussian_blur.py) | Apply Gaussian smoothing to image magnitudes. | `img` → `img` | `sigma=0.5` |
| [image_threshold](../../src/fireforge/nodelib/builtin/img/image_threshold.py) | Zero values above or below the magnitude cutoff. | `img` → `img` | `mode='above'` (`above`, `below`); `cutoff=0.01` |
| [invert_contrast](../../src/fireforge/nodelib/builtin/img/invert_contrast.py) | Compute max(img) minus img. | `img` → `img` | — |
| [mask_image_combine](../../src/fireforge/nodelib/builtin/img/mask_image_combine.py) | Display label contours, overlays, or masked magnitudes. | `img`, `mask` → `img` | `mode='contour'` (`contour`, `overlay`, `masked`); `alpha=0.55`; `background_dim=0.75`; `line_width=1`; `halo=False`; `labels=''`; `keep_largest='off'` (`off`, `slice`, `volume`) |
| [minmax_norm](../../src/fireforge/nodelib/builtin/img/minmax_norm.py) | Normalize intensities to [0, 1]. | `img` → `img` | — |
| [window_level](../../src/fireforge/nodelib/builtin/img/window_level.py) | Scale magnitudes using automatic or manual window/level. | `img` → `img` | `auto=True`; `center=0.5`; `width=1.0` |

## Notes

`mask_image_combine.labels` accepts comma-separated class IDs; empty selects
all labels. `keep_largest` keeps the largest component per class in each slice
or across the volume. `line_width` is measured in pixels.

`zero_fill.pad_x` and `pad_y` are total added samples, split around the center.
`remove_ro_oversampling` requires `kspace` and `mrd_header`; its other inputs
are optional and are cropped consistently when connected.

`normal_operator` uses centered, orthonormal FFTs: with full sampling and
unit-RSS sensitivity maps, its result equals the input image. Likewise,
`zero_filled_recon` of fully sampled data from normalized coil maps returns
the image magnitude without an extra FFT scaling factor. Both operate in-plane,
with the slice axis treated as a batch.

`sampling_mask_generate` uses the same ky-line pattern for each slice, sampling
all readout points on selected lines. For variable density, the line budget is
`ceil(ny / acceleration)` unless the required ACS block is larger; the ACS block
is always retained.

`adaptive_coil_combine` references phase to the highest-energy coil. Its local
correlation matrices require memory proportional to `ky * kx * coils**2` per
slice; compress coils before combining large datasets.
