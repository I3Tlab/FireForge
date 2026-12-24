from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import IMAGE

class Crop(Node):
    NAME = "crop"

    INPUTS = PortMap(
        Port("img", IMAGE)
    )

    OUTPUTS = PortMap(
        Port("img", IMAGE)
    )

    PARAMS = ParamMap(
        Field("width", "int", default=512),
        Field("height", "int", default=512),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.img:crop',
        args=(
            Input(name='img'),
        ),
        kwargs={
            'width': Param(name='width'),
            'height': Param(name='height'),
        },
        targets=(
            Output(name='img'),     
        ),
    )
