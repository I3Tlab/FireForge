from fireforgekit import (
    Field,
    FireForgeOperation,
    Node,
    Output,
    Param,
    ParamMap,
    Port,
    PortMap,
)


class MaxCNNModule(Node):
    NAME = 'max_cnn_module'
    OUTPUTS = PortMap(
        Port('cnn_module', 'max_cnn_module'),
    )
    PARAMS = ParamMap(
        Field('feat_ch', 'int', default=64),
        Field('n_blocks', 'int', default=15),
        Field('residual_scale', 'float', default=1.0),
        Field('device', 'str', default='cuda:0'),
    )

    OPERATION = FireForgeOperation(
        spec='fireforgekit.engines.max.graph_modules:make_cnn_factory',
        args=(),
        kwargs={
            'feat_ch': Param(name='feat_ch'),
            'n_blocks': Param(name='n_blocks'),
            'residual_scale': Param(name='residual_scale'),
            'device': Param(name='device'),
        },
        targets=(
            Output(name='cnn_module'),
        ),
    )
