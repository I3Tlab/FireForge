# FFDev reconstruction example

Start the master with `fireforge`, then run this script in an activated
FireForge environment. FFDev authenticates with explicit credentials and starts
or reuses your daemon. This uses the
built-in `master` account; replace it with your own if you changed it.

```python
import fireforgedev as ff

with ff.start_session(uid="master", pwd="master"):
    ff.new_project("ffdev_demo")
    ff.add_node("source", "input_recon")
    ff.add_node("inverse", "ifft2c")
    ff.add_node("combine", "rss")
    ff.add_node("sink", "output_img")

    ff.connect("source", "kspace", "inverse", "kspace")
    ff.connect("inverse", "coil_img", "combine", "coil_img")
    ff.connect("combine", "img", "sink", "img")

    ff.save_graph()
    ff.validate()
    compiled = ff.compile_graph("ffdev_demo.py", template="template_2d_volume.py")
    print("Compiled:", compiled["path"])

    ff.generate_phantom("ffdev_phantom.h5", matrix_size=64, oversampling=1)
    result = ff.reconstruct("ffdev_demo.py", "ffdev_phantom.h5", "ffdev_result.h5")
    print("Passed:", result["passed"])
    print("Output:", result["output"])
```

The graph applies a centered inverse Fourier transform to each coil, then
combines coil images with root-sum-of-squares. Files are stored on the daemon
machine; closing the session leaves the daemon, saved projects, and datasets intact.

To select a different master address, configure it before the
same `with ff.start_session(uid, pwd)` block:

```python
ff.sconfig.host = "127.0.0.1"
ff.sconfig.port = 65431
```

## Runnable FFDev demos

The [demo directory](demo/) contains additional scripts. Start `fireforge` and
run these commands from the repository root in the activated environment.

### GRAPPA reconstruction

1. [Create the GRAPPA graph](demo/ffdev_grappa_create.py) with calibration,
   GRAPPA interpolation, inverse FFT and root-sum-of-squares coil combination.
2. [Compile and reconstruct](demo/ffdev_grappa_reconstruct.py) fully sampled and
   accelerated synthetic datasets, then compare the results using SSIM, NMSE
   and PSNR.

```sh
python doc/usage/sdk/ffdev/demo/ffdev_grappa_create.py
python doc/usage/sdk/ffdev/demo/ffdev_grappa_reconstruct.py
```

### Other example

[Inspect an existing session](demo/ffdev_existing_instance.py): query nodes, connections, positions, saved graphs and managed datasets with a project already open.
