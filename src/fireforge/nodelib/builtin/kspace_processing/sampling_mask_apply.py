from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import KSPACE, SAMPLE_MASK


class SamplingMaskApply(Node):
    NAME = "sampling_mask_apply"

    INPUTS = PortMap(
        Port('kspace', KSPACE),
        Port('sampling_mask', SAMPLE_MASK),
    )
    OUTPUTS = PortMap(
        Port('kspace', KSPACE),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.kspace_processing:sampling_mask_apply',
        args=(
            Input(name='kspace'),
            Input(name='sampling_mask'),
        ),
        kwargs={},
        targets=(
            Output(name='kspace'),
        ),
    )
