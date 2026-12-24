# Your first reconstruction

This walks through building, compiling, and simulating a graph in the [GUI](usage/gui.md).
The same steps from Python are in the [FFDev example](usage/sdk/ffdev/demo.md).

## Open a graph

Sign in as `master` (password `master`), choose **File > Open**, and open `fft.ffg`. It reads k-space, applies an
inverse Fourier transform to each coil, combines the coils, and returns an image:

`input_recon → ifft2c → rss → output_img`

To build it yourself, choose **File > New**, add those nodes from the palette, and connect
`kspace`, `coil_img`, and `img` in turn.

## Compile

Choose **Run > Validate** to check the connections, then **Run > Compile**. Keep the default
template, `template_2d_volume.py`. The compiled module is written to your account's `compiled` folder.

### Choosing a template

The template decides when your graph runs and what shape its data has.

| Template | Use it for | Graph runs | k-space input | Graph output |
| --- | --- | --- | --- | --- |
| `template_2d_volume.py` (default) | 2D scans, one or more slices | Once, after the whole scan | `[coil, slice, y, x]` | `[slice, y, x]` or `[y, x]` |
| `template_2d_slice.py` | 2D scans, sending each image as soon as it is ready | Once per slice, as the slice finishes | `[coil, 1, y, x]` | `[1, y, x]` or `[y, x]` |
| `template_3d_volume.py` | 3D scans with a single slab, such as MPRAGE | Once, after the whole scan | `[coil, partition, y, x]` | `[partition, y, x]` |

- With `template_2d_slice.py`, reference and other calibration data must arrive before the slice
  that needs it.
- With `template_3d_volume.py`, use the 3D transforms, such as `ifft3c`. The output is cropped to
  the reconstructed matrix, including partition oversampling.

## Simulate

1. Choose **Data > Generate Shepp-Logan Phantom** to create an input dataset.
2. Choose **Tools > Compilation > ModuleSimu**, pick the compiled module and the phantom, and run it.
3. View the result in **Tools > Data & Results > SimuViewer**.

To reconstruct online, choose **Run > Run ISMRMRD Server** and point the scanner's MRD client
at that server.

Next: [built-in nodes](usage/nodes.md) and [writing custom nodes](usage/sdk/ffkit/custom-nodes.md).
