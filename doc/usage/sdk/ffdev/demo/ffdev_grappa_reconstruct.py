from pathlib import Path

import fireforgedev as ff
from fireforge.constants import INPUT_DATA_PATH


with ff.start_session(uid="master", pwd="master"):
    # Load the graph saved by ffdev_grappa_create.py.
    ff.open_project('ffdev_grappa_demo')
    ff.compile_graph('ffdev_grappa_demo.py')

    # Matched noise-free phantoms: fully sampled reference and R=2 test data.
    for name, acceleration in [('grappa_full.h5', 1), ('grappa_r2.h5', 2)]:
        if not (Path(INPUT_DATA_PATH) / name).exists():
            ff.generate_phantom(name, matrix_size=64, coils=4, oversampling=1,
                                       acceleration=acceleration, noise_level=0,
                                       acs_lines=24, noise_scans=0,
                                       phasecorr_readouts=0, navigator_readouts=0)

    ff.reconstruct('ffdev_grappa_demo', 'grappa_full.h5', 'grappa_reference.h5')
    ff.reconstruct('ffdev_grappa_demo', 'grappa_r2.h5', 'grappa_result.h5')

    # Print SSIM, NMSE and PSNR against the fully sampled reconstruction.
    print(ff.run_metric('grappa_reference.h5', 'grappa_result.h5'))
