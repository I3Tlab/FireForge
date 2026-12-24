from fireforgekit import (
    Connected,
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


class MaxINRPrepare(Node):
    NAME = 'max_inr_prepare'
    INPUTS = PortMap(
        Port('kspace', 'kspace'),
        Port('csm', 'csm'),
        Port('tissue_mask', 'tissue_mask'),
        Port('prior_model', 'prior_model'),
    )
    OUTPUTS = PortMap(
        Port('fit_state', 'max_inr_state'),
    )
    PARAMS = ParamMap(
        Field('seed', 'int', default=3598),
        Field('device', 'str', default='cuda:0'),
    )

    OPERATION = FireForgeOperation(
        spec='fireforgekit.engines.max.Reconstruction:prepare_inr_fit',
        args=(
            Input(name='kspace'),
            Input(name='csm'),
            Input(name='tissue_mask'),
        ),
        kwargs={
            'use_prior': Connected(name='prior_model'),
            'prior_model': Input(name='prior_model', default=None),
            'seed': Param(name='seed'),
            'device': Param(name='device'),
        },
        targets=(
            Output(name='fit_state'),
        ),
    )
