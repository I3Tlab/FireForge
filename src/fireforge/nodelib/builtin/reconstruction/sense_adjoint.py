from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import CSM, IMAGE, KSPACE, SAMPLE_MASK


class SENSEAdjoint(Node):
    NAME = "sense_adjoint"
    INPUTS = PortMap(
        Port('kspace', KSPACE),
        Port('csm', CSM),
        Port('sampling_mask', SAMPLE_MASK),
    )
    OUTPUTS = PortMap(
        Port('img', IMAGE),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.reconstruction:sense_adjoint',
        args=(
            Input(name='kspace'),
            Input(name='csm'),
            Input(name='sampling_mask'),
        ),
        kwargs={},
        targets=(
            Output(name='img'),
        ),
    )
