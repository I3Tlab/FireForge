from fireforge.nodelib.node import Node
from fireforge.graph.compiler.operation import FireForgeOperation, Global, Input
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import KSPACE


class OutputKspace(Node):
    NAME = "output_kspace"

    INPUTS = PortMap(
        Port('kspace', KSPACE),
    )
    OUTPUTS = PortMap()
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.io:pass_output',
        args=(
            Input(name='kspace'),
        ),
        kwargs={},
        targets=(
            Global(name='data'),
        ),
    )
