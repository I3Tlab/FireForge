from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import IMAGE, KSPACE


class FFT3C(Node):
    NAME = "fft3c"
    INPUTS = PortMap(
        Port('img', IMAGE),
    )
    OUTPUTS = PortMap(
        Port('kspace', KSPACE),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.reconstruction:fft3c',
        args=(
            Input(name='img'),
        ),
        kwargs={},
        targets=(
            Output(name='kspace'),
        ),
    )
