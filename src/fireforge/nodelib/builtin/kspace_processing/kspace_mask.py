from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import KSPACE


class KspaceMask(Node):
    NAME = "kspace_mask"

    INPUTS = PortMap(
        Port('kspace', KSPACE),
    )
    OUTPUTS = PortMap(
        Port('kspace', KSPACE),
    )

    PARAMS = ParamMap(
        Field('accelerations', 'int', default=4),
        Field('acs_lines', 'int', default=24),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.kspace_processing:kspace_mask',
        args=(
            Input(name='kspace'),
        ),
        kwargs={
            'accel': Param(name='accelerations'),
            'acs': Param(name='acs_lines'),
        },
        targets=(
            Output(name='kspace'),
        ),
    )
