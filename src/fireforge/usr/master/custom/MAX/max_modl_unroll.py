from fireforgekit import (
    Field,
    FireForgeOperation,
    Input,
    Node,
    Output,
    Param,
    ParamMap,
    Port,
    PortMap,
)


class MaxMoDLUnroll(Node):
    NAME = 'max_modl_unroll'
    INPUTS = PortMap(
        Port('kspace', 'kspace'),
        Port('csm', 'csm'),
        Port('tissue_mask', 'tissue_mask'),
        Port('x_inr', 'x_inr'),
        Port('reference_image', 'reference_image_xyz'),
        Port('cnn_module', 'max_cnn_module'),
        Port('dc_module', 'max_dc_module'),
    )
    OUTPUTS = PortMap(
        Port('recon_img', 'img'),
        Port('dx', 'img'),
    )
    PARAMS = ParamMap(
        Field('modl_steps', 'int', default=2000),
        Field('modl_lr', 'float', default=0.0002),
        Field('n_unrolls', 'int', default=8),
        Field('dc_lambda_init', 'float', default=0.05),
        Field('modl_patience', 'int', default=25),
        Field('slice_batch_size', 'int', default=10),
        Field('seed', 'int', default=3598),
        Field('device', 'str', default='cuda:0'),
    )

    OPERATION = FireForgeOperation(
        spec='fireforgekit.engines.max.graph_modules:train_modl_with_modules',
        args=(
            Input(name='kspace'),
            Input(name='csm'),
            Input(name='tissue_mask'),
            Input(name='x_inr'),
            Input(name='reference_image'),
        ),
        kwargs={
            'modl_steps': Param(name='modl_steps'),
            'modl_lr': Param(name='modl_lr'),
            'n_unrolls': Param(name='n_unrolls'),
            'dc_lambda_init': Param(name='dc_lambda_init'),
            'modl_patience': Param(name='modl_patience'),
            'slice_batch_size': Param(name='slice_batch_size'),
            'seed': Param(name='seed'),
            'device': Param(name='device'),
            'denoiser': Input(name='cnn_module'),
            'data_consistency': Input(name='dc_module'),
        },
        targets=(
            Output(name='recon_img'),
            Output(name='dx'),
        ),
    )
