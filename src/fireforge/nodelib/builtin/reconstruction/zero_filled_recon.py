from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import IMAGE, KSPACE, SAMPLE_MASK


class ZeroFilledRecon(Node):
    NAME = "zero_filled_recon"

    INPUTS = PortMap(
        Port('kspace', KSPACE),
        Port('sampling_mask', SAMPLE_MASK),
    )
    OUTPUTS = PortMap(
        Port('img', IMAGE),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.reconstruction:zero_filled_recon',
        args=(
            Input(name='kspace'),
            Input(name='sampling_mask'),
        ),
        kwargs={},
        targets=(
            Output(name='img'),
        ),
    )
