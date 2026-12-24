import fireforgedev as ff


with ff.start_session(uid="master", pwd="master"):
    ff.new_project('ffdev_grappa_demo')
    ff.add_node('source', 'input_recon')
    ff.add_node('calibration', 'calibration_select')
    ff.add_node('grappa', 'grappa')
    ff.add_node('inverse', 'ifft2c')
    ff.add_node('combine', 'rss')
    ff.add_node('sink', 'output_img')

    for port in ('kspace', 'reference_kspace', 'sampling_mask', 'reference_mask'):
        ff.connect('source', port, 'calibration', port)

    ff.connect('source', 'kspace', 'grappa', 'kspace')
    ff.connect('source', 'sampling_mask', 'grappa', 'sampling_mask')
    ff.connect('calibration', 'calibration_kspace', 'grappa', 'calibration_kspace')
    ff.connect('calibration', 'calibration_mask', 'grappa', 'calibration_mask')
    ff.connect('grappa', 'kspace', 'inverse', 'kspace')
    ff.connect('inverse', 'coil_img', 'combine', 'coil_img')
    ff.connect('combine', 'img', 'sink', 'img')

    for i, node in enumerate(('source', 'calibration', 'grappa', 'inverse', 'combine', 'sink')):
        ff.set_position(node, i * 250, 0)

    ff.validate()
    ff.save_graph('ffdev_grappa_demo')
