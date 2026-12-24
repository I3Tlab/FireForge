
from fireforge.graph.compiler.operation import FireForgeOperation, Global, Output
from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import ANY

class InputSubgraph(Node):
    NAME = "input_subgraph"

    INPUTS = PortMap()
    OUTPUTS = PortMap(
        Port('node', ANY),
    )
    PARAMS = ParamMap()


    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.io:pass_input',
        args=(
            Global(name='data'),
        ),
        kwargs={},
        targets=(
            Output(name='node'),
        ),
    )
