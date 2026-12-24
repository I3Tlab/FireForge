from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import KSPACE


class HanningFilter(Node):
    NAME = "hanning_filter"

    INPUTS = PortMap(
        Port('kspace', KSPACE),
    )
    OUTPUTS = PortMap(
        Port('kspace', KSPACE),
    )

    PARAMS = ParamMap(
        Field('filter_width', 'float', default=0.5),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.kspace_processing:hanning_filter',
        args=(
            Input(name='kspace'),
            Param(name='filter_width'),
        ),
        kwargs={},
        targets=(
            Output(name='kspace'),
        ),
    )
