from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import ANY


class ComplexChannelsSplit(Node):
    NAME = "complex_channels_split"
    INPUTS = PortMap(
        Port('array', ANY),
    )
    OUTPUTS = PortMap(
        Port('channels', ANY),
    )
    PARAMS = ParamMap(
        Field('axis', 'int', default=-1),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.complex_data:complex_channels_split',
        args=(
            Input(name='array'),
        ),
        kwargs={
            'axis': Param(name='axis'),
        },
        targets=(
            Output(name='channels'),
        ),
    )
