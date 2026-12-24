from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output
from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import ANY

# note, all of the nodes in math are forced to strictly take one inp / one out.

class Magnitude(Node):
    NAME = "magnitude"

    INPUTS = PortMap(
        Port('array', ANY),
    )
    OUTPUTS = PortMap(
        Port('array', ANY),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.math:magnitude',
        args=(
            Input(name='array'),
        ),
        kwargs={},
        targets=(
            Output(name='array'),
        ),
    )
