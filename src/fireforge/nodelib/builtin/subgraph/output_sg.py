
from fireforge.graph.compiler.operation import FireForgeOperation, Global, Input
from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import ANY

class OutputSubgraph(Node):
    NAME = "output_subgraph"

    INPUTS = PortMap(
        Port('node', ANY),
    )
    OUTPUTS = PortMap()
    PARAMS = ParamMap()


    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.io:pass_output',
        args=(
            Input(name='node'),
        ),
        kwargs={},
        targets=(
            Global(name='data'),
        ),
    )
