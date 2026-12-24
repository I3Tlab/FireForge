from fireforgekit import FireForgeOperation, Input, Node, Output
from fireforgekit import ParamMap, Port, PortMap


class FATESAMRestore(Node):
    NAME = "fate_sam_restore"
    INPUTS = PortMap(
        Port('mask', 'img'),
        Port('orientation', 'fate_sam_orientation'),
    )
    OUTPUTS = PortMap(
        Port('mask', 'img'),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforgekit.engines.fate_sam:restore',
        args=(
            Input(name='mask'),
            Input(name='orientation'),
        ),
        kwargs={},
        targets=(
            Output(name='mask'),
        ),
    )
