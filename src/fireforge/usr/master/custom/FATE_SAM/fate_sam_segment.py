from fireforgekit import FireForgeOperation, Input, Node, Output, Param
from fireforgekit import Field, ParamMap, Port, PortMap


class FATESAMSegment(Node):
    NAME = "fate_sam_segment"
    INPUTS = PortMap(
        Port('img', 'img'),
        Port('model', 'fate_sam_model'),
    )
    OUTPUTS = PortMap(
        Port('mask', 'img'),
    )
    PARAMS = ParamMap(
        Field('top_k', 'int', default=3),
        Field('seeding', 'choice', default='centre', options=['centre', 'per_half', 'every_n']),
        Field('seed_spacing', 'int', default=8),
    )

    OPERATION = FireForgeOperation(
        spec='fireforgekit.engines.fate_sam:segment',
        args=(
            Input(name='img'),
            Input(name='model'),
        ),
        kwargs={
            'top_k': Param(name='top_k', converter=int),
            'seeding': Param(name='seeding'),
            'seed_spacing': Param(name='seed_spacing', converter=int),
        },
        targets=(
            Output(name='mask'),
        ),
    )
