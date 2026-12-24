from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output
from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import COIL_IMAGE, IMAGE


class RSS(Node):
    NAME = "rss"

    INPUTS = PortMap(
        Port('coil_img', COIL_IMAGE),
    )
    OUTPUTS = PortMap(
        Port('img', IMAGE),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.multi_coil_processing:rss',
        args=(
            Input(name='coil_img'),
        ),
        kwargs={},
        targets=(
            Output(name='img'),
        ),
    )
