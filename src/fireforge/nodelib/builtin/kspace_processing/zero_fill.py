from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import KSPACE


class ZeroFill(Node):
    NAME = "zero_fill"

    INPUTS = PortMap(
        Port('kspace', KSPACE),
    )
    OUTPUTS = PortMap(
        Port('kspace', KSPACE),
    )
    PARAMS = ParamMap(
        Field('pad_x', 'int', default=10),
        Field('pad_y', 'int', default=10),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.kspace_processing:zero_fill',
        args=(
            Input(name='kspace'),
        ),
        kwargs={
            'pad_x': Param(name='pad_x'),
            'pad_y': Param(name='pad_y'),
        },
        targets=(
            Output(name='kspace'),
        ),
    )
