from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import IMAGE


class WindowLevel(Node):
    NAME = "window_level"

    INPUTS = PortMap(
        Port('img', IMAGE),
    )
    OUTPUTS = PortMap(
        Port('img', IMAGE),
    )

    PARAMS = ParamMap(
        Field('auto', 'bool', default=True),
        Field('center', 'float', default=0.5),
        Field('width', 'float', default=1.0),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.img:window_level',
        args=(
            Input(name='img'),
        ),
        kwargs={
            'auto': Param(name='auto'),
            'center': Param(name='center'),
            'width': Param(name='width'),
        },
        targets=(
            Output(name='img'),
        ),
    )
