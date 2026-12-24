from fireforge.graph.compiler.operation import FireForgeOperation, Global, Output
from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap

class InputImg(Node):
    NAME = "input_img"

    INPUTS = PortMap()
    OUTPUTS = PortMap(
        Port('image', 'img'),
        Port('image_headers', 'image_headers'),
        Port('image_meta', 'image_meta'),
        Port('mrd_header', 'mrd_header'),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.io:image_inputs',
        args=(
            Global(name='pipeline_inputs'),
        ),
        kwargs={},
        targets=(
            Output(name='image'),
            Output(name='image_headers'),
            Output(name='image_meta'),
            Output(name='mrd_header'),
        ),
    )
