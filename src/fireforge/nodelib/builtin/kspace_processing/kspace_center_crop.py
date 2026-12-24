from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import KSPACE


class KspaceCenterCrop(Node):
    NAME = "kspace_center_crop"

    INPUTS = PortMap(
        Port('kspace', KSPACE),
    )
    OUTPUTS = PortMap(
        Port('kspace', KSPACE),
    )
    PARAMS = ParamMap(
        Field('size_y', 'int', default=24),
        Field('size_x', 'int', default=0),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.kspace_processing:kspace_center_crop',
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
