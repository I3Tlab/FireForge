from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import CSM


class CoilSensitivitySmooth(Node):
    NAME = "coil_sensitivity_smooth"

    INPUTS = PortMap(
        Port('csm', CSM),
    )
    OUTPUTS = PortMap(
        Port('csm', CSM),
    )
    PARAMS = ParamMap(
        Field('sigma', 'float', default=1.0),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.coils:coil_sensitivity_smooth',
        args=(
            Input(name='csm'),
        ),
        kwargs={
            'sigma': Param(name='sigma'),
        },
        targets=(
            Output(name='csm'),
        ),
    )
