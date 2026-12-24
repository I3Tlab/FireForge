from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import ANY


class ComplexConjugate(Node):
    NAME = "complex_conjugate"

    INPUTS = PortMap(
        Port('array', ANY),
    )
    OUTPUTS = PortMap(
        Port('array', ANY),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.complex_data:complex_conjugate',
        args=(
            Input(name='array'),
        ),
        kwargs={},
        targets=(
            Output(name='array'),
        ),
    )
