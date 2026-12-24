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


class MaxINROptimize(Node):
    NAME = 'max_inr_optimize'
    INPUTS = PortMap(
        Port('fit_state', 'max_inr_state'),
    )
    OUTPUTS = PortMap(
        Port('fit_state', 'max_inr_state'),
    )
    PARAMS = ParamMap(
        Field('steps', 'int', default=500),
        Field('lr', 'float', default=0.005),
        Field('latent_lr', 'float', default=0.0001),
        Field('lambda_tv', 'float', default=0.0),
    )

    OPERATION = FireForgeOperation(
        spec='fireforgekit.engines.max.Reconstruction:optimize_inr_fit',
        args=(
            Input(name='fit_state'),
        ),
        kwargs={
            'steps': Param(name='steps'),
            'lr': Param(name='lr'),
            'latent_lr': Param(name='latent_lr'),
            'lambda_tv': Param(name='lambda_tv'),
        },
        targets=(
            Output(name='fit_state'),
        ),
    )
