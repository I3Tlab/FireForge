from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import CSM, IMAGE, KSPACE, SAMPLE_MASK


class SENSEForward(Node):
    NAME = "sense_forward"
    INPUTS = PortMap(
        Port('img', IMAGE),
        Port('csm', CSM),
        Port('sampling_mask', SAMPLE_MASK),
    )
    OUTPUTS = PortMap(
        Port('kspace', KSPACE),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.reconstruction:sense_forward',
        args=(
            Input(name='img'),
            Input(name='csm'),
            Input(name='sampling_mask'),
        ),
        kwargs={},
        targets=(
            Output(name='kspace'),
        ),
    )
