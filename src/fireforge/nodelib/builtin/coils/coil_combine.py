from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output
from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import CSM, COIL_IMAGE, IMAGE


class CoilCombine(Node):
    NAME = "coil_combine"
    INPUTS = PortMap(
        Port('coil_img', COIL_IMAGE),
        Port('csm', CSM),
    )
    OUTPUTS = PortMap(
        Port('img', IMAGE),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.coils:coil_combine',
        args=(
            Input(name='coil_img'),
            Input(name='csm'),
        ),
        kwargs={},
        targets=(
            Output(name='img'),
        ),
    )
