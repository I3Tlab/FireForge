from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import ANY


class Threshold(Node):
    NAME = "threshold"
    INPUTS = PortMap(
        Port('array', ANY),
    )
    OUTPUTS = PortMap(
        Port('array', ANY),
    )
    PARAMS = ParamMap(
        Field('mode', 'choice', default='soft', options=['soft', 'hard']),
        Field('threshold', 'float', default=0.0),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.regularization:threshold',
        args=(
            Input(name='array'),
        ),
        kwargs={
            'threshold': Param(name='threshold'),
            'mode': Param(name='mode'),
        },
        targets=(
            Output(name='array'),
        ),
    )
