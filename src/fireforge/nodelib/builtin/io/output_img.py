from fireforge.nodelib.node import Node
from fireforge.graph.compiler.operation import FireForgeOperation, Global, Input
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import IMAGE


class OutputImg(Node):
    NAME = "output_img"

    INPUTS = PortMap(
        Port('img', IMAGE),
    )
    OUTPUTS = PortMap()
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.io:pass_output',
        args=(
            Input(name='img'),
        ),
        kwargs={},
        targets=(
            Global(name='data'),
        ),
    )
