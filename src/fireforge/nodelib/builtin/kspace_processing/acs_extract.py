from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import KSPACE


class ACSExtract(Node):
    NAME = "acs_extract"

    INPUTS = PortMap(
        Port('kspace', KSPACE),
    )
    OUTPUTS = PortMap(
        Port('acs', KSPACE),
    )

    PARAMS = ParamMap(
        Field('acs_lines', 'int', default=24),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.kspace_processing:acs_extract',
        args=(
            Input(name='kspace'),
        ),
        kwargs={
            'acs_lines': Param(name='acs_lines'),
        },
        targets=(
            Output(name='acs'),
        ),
    )
