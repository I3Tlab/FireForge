from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import ANY


class ToComplex128(Node):
    NAME = "to_complex128"

    INPUTS = PortMap(
        Port('array', ANY),
    )
    OUTPUTS = PortMap(
        Port('array', ANY),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.math:to_complex128',
        args=(
            Input(name='array'),
        ),
        kwargs={},
        targets=(
            Output(name='array'),
        ),
    )
