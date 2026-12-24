from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import KSPACE, MRD_HEADER, SAMPLE_MASK


class RemoveROOversampling(Node):
    NAME = 'remove_ro_oversampling'
    INPUTS = PortMap(
        Port('kspace', KSPACE),
        Port('reference_kspace', KSPACE),
        Port('sampling_mask', SAMPLE_MASK),
        Port('reference_mask', SAMPLE_MASK),
        Port('mrd_header', MRD_HEADER),
    )
    OUTPUTS = PortMap(
        Port('kspace', KSPACE),
        Port('reference_kspace', KSPACE),
        Port('sampling_mask', SAMPLE_MASK),
        Port('reference_mask', SAMPLE_MASK),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.reconstruction:remove_ro_oversampling_inputs',
        args=(
            Input(name='kspace'),
            Input(name='reference_kspace', default=None),
            Input(name='sampling_mask', default=None),
            Input(name='reference_mask', default=None),
            Input(name='mrd_header'),
        ),
        kwargs={},
        targets=(
            Output(name='kspace'),
            Output(name='reference_kspace'),
            Output(name='sampling_mask'),
            Output(name='reference_mask'),
        ),
    )
