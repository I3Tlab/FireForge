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


class MaxDCModule(Node):
    NAME = 'max_dc_module'
    OUTPUTS = PortMap(
        Port('dc_module', 'max_dc_module'),
    )
    PARAMS = ParamMap(
        Field('max_iter', 'int', default=10),
        Field('tol', 'float', default=1e-10),
    )

    OPERATION = FireForgeOperation(
        spec='fireforgekit.engines.max.Reconstruction:build_modl_data_consistency',
        args=(),
        kwargs={
            'max_iter': Param(name='max_iter'),
            'tol': Param(name='tol'),
        },
        targets=(
            Output(name='dc_module'),
        ),
    )
