from fireforgekit import FireForgeOperation, Input, Node, Output, Param
from fireforgekit import Field, ParamMap, Port, PortMap


class FATESAMOrient(Node):
    NAME = "fate_sam_orient"
    INPUTS = PortMap(
        Port('img', 'img'),
        Port('model', 'fate_sam_model'),
        Port('mrd_header', 'mrd_header'),
        Port('acquisition_headers', 'acquisition_headers'),
    )
    OUTPUTS = PortMap(
        Port('img', 'img'),
        Port('orientation', 'fate_sam_orientation'),
    )
    PARAMS = ParamMap(
        Field('mode', 'choice', default='auto', options=['auto', 'as_is']),
    )

    OPERATION = FireForgeOperation(
        spec='fireforgekit.engines.fate_sam:orient',
        args=(
            Input(name='img'),
            Input(name='model'),
            Input(name='mrd_header', default=None),
            Input(name='acquisition_headers', default=None),
        ),
        kwargs={
            'mode': Param(name='mode'),
        },
        targets=(
            Output(name='img'),
            Output(name='orientation'),
        ),
    )
