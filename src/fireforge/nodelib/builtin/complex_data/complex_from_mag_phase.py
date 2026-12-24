from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import ANY


class ComplexFromMagPhase(Node):
    NAME = "complex_from_mag_phase"
    INPUTS = PortMap(
        Port('magnitude', ANY),
        Port('phase', ANY),
    )
    OUTPUTS = PortMap(
        Port('array', ANY),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.complex_data:complex_from_mag_phase',
        args=(
            Input(name='magnitude'),
            Input(name='phase'),
        ),
        kwargs={},
        targets=(
            Output(name='array'),
        ),
    )
