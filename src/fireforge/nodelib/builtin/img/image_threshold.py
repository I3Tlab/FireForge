from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import IMAGE


class ImageThreshold(Node):
    NAME = "image_threshold"
    INPUTS = PortMap(
        Port('img', IMAGE),
    )
    OUTPUTS = PortMap(
        Port('img', IMAGE),
    )
    PARAMS = ParamMap(
        Field('mode', 'choice', default='above', options=['above', 'below']),
        Field('cutoff', 'float', default=0.01),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.img:threshold',
        args=(
            Input(name='img'),
        ),
        kwargs={
            'mode': Param(name='mode'),
            'cutoff': Param(name='cutoff'),
        },
        targets=(
            Output(name='img'),
        ),
    )
