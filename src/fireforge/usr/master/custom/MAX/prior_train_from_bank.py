from fireforgekit import Discard, FireForgeOperation, Input, Node, Output, Param
from fireforgekit import Field, ParamMap, Port, PortMap


class PriorTrainFromBank(Node):
    NAME = "prior_train_from_bank"
    INPUTS = PortMap(
        Port('augmentations', 'augmentations'),
        Port('tissue_mask', 'tissue_mask'),
    )
    OUTPUTS = PortMap(
        Port('prior_model', 'prior_model'),
    )
    PARAMS = ParamMap(
        Field('steps', 'int', default=500),
        Field('lr', 'float', default=0.001),
        Field('latent_lr', 'float', default=5e-05),
        Field('device', 'choice', default='cuda:0', options=['cuda:0', 'cuda:1']),
        Field('output_dir', 'path', default=''),
    )

    OPERATION = FireForgeOperation(
        spec='fireforgekit.engines.max.prior_pipeline:train_prior_from_bank',
        args=(
            Input(name='augmentations'),
            Input(name='tissue_mask'),
        ),
        kwargs={
            'steps': Param(name='steps'),
            'lr': Param(name='lr'),
            'latent_lr': Param(name='latent_lr'),
            'device': Param(name='device'),
            'output_dir': Param(name='output_dir', converter=lambda value: value or None),
        },
        targets=(
            Output(name='prior_model'),
            Discard(),
        ),
    )
