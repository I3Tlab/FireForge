from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import KSPACE, SAMPLE_MASK, STRING


class CalibrationSelect(Node):
    NAME = "calibration_select"
    INPUTS = PortMap(
        Port('kspace', KSPACE),
        Port('reference_kspace', KSPACE),
        Port('sampling_mask', SAMPLE_MASK),
        Port('reference_mask', SAMPLE_MASK),
    )
    OUTPUTS = PortMap(
        Port('calibration_kspace', KSPACE),
        Port('calibration_mask', SAMPLE_MASK),
        Port('source', STRING),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.reconstruction:calibration_select',
        args=(
            Input(name='kspace'),
            Input(name='reference_kspace'),
            Input(name='sampling_mask'),
            Input(name='reference_mask'),
        ),
        kwargs={},
        targets=(
            Output(name='calibration_kspace'),
            Output(name='calibration_mask'),
            Output(name='source'),
        ),
    )
