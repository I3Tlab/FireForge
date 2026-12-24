from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import CSM, IMAGE, SAMPLE_MASK


class NormalOperator(Node):
    NAME = "normal_operator"

    INPUTS = PortMap(
        Port('img', IMAGE),
        Port('csm', CSM),
        Port('sampling_mask', SAMPLE_MASK),
    )
    OUTPUTS = PortMap(
        Port('img', IMAGE),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.reconstruction:normal_operator',
        args=(
            Input(name='img'),
            Input(name='csm'),
            Input(name='sampling_mask'),
        ),
        kwargs={},
        targets=(
            Output(name='img'),
        ),
    )
