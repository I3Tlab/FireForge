from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import IMAGE


class GaussianBlur(Node):
    NAME = "gaussian_blur"

    INPUTS = PortMap(
        Port('img', IMAGE),
    )
    OUTPUTS = PortMap(
        Port('img', IMAGE),
    )

    PARAMS = ParamMap(
        Field('sigma', 'float', default=0.5),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.img:gaussian_blur',
        args=(
            Input(name='img'),
        ),
        kwargs={
            'sigma': Param(name='sigma'),
        },
        targets=(
            Output(name='img'),
        ),
    )
