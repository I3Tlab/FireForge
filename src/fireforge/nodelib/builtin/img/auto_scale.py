from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import IMAGE


class AutoScale(Node):
    NAME = "auto_scale"

    INPUTS = PortMap(
        Port('img', IMAGE),
    )
    OUTPUTS = PortMap(
        Port('img', IMAGE),
    )

    PARAMS = ParamMap(
        Field('low_pct', 'int', default=1),
        Field('high_pct', 'int', default=99),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.img:auto_scale',
        args=(
            Input(name='img'),
        ),
        kwargs={
            'low_pct': Param(name='low_pct'),
            'high_pct': Param(name='high_pct'),
        },
        targets=(
            Output(name='img'),
        ),
    )
