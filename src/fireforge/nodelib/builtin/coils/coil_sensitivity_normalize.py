from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import CSM


class CoilSensitivityNormalize(Node):
    NAME = "coil_sensitivity_normalize"

    INPUTS = PortMap(
        Port('csm', CSM),
    )
    OUTPUTS = PortMap(
        Port('csm', CSM),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.coils:coil_sensitivity_normalize',
        args=(
            Input(name='csm'),
        ),
        kwargs={},
        targets=(
            Output(name='csm'),
        ),
    )
