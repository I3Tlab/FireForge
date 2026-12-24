from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import KSPACE


class KspaceZeroPad(Node):
    NAME = "kspace_zero_pad"

    INPUTS = PortMap(
        Port('kspace', KSPACE),
    )
    OUTPUTS = PortMap(
        Port('kspace', KSPACE),
    )
    PARAMS = ParamMap(
        Field('size_y', 'int', default=0),
        Field('size_x', 'int', default=0),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.kspace_processing:kspace_zero_pad',
        args=(
            Input(name='kspace'),
        ),
        kwargs={
            'size_y': Param(name='size_y'),
            'size_x': Param(name='size_x'),
        },
        targets=(
            Output(name='kspace'),
        ),
    )
