from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import COIL_IMAGE, KSPACE


class IFFT3C(Node):
    NAME = "ifft3c"
    INPUTS = PortMap(
        Port('kspace', KSPACE),
    )
    OUTPUTS = PortMap(
        Port('coil_img', COIL_IMAGE),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.reconstruction:ifft3c',
        args=(
            Input(name='kspace'),
        ),
        kwargs={},
        targets=(
            Output(name='coil_img'),
        ),
    )
