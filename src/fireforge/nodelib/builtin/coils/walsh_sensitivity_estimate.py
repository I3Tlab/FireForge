from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import CSM, KSPACE


class WalshSensitivityEstimate(Node):
    NAME = "walsh_sensitivity_estimate"
    INPUTS = PortMap(
        Port('calibration_kspace', KSPACE),
    )
    OUTPUTS = PortMap(
        Port('csm', CSM),
    )
    PARAMS = ParamMap(
        Field('calibration_size', 'int', default=24),
        Field('block_size', 'int', default=20),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.coils:walsh_sensitivity_estimate',
        args=(
            Input(name='calibration_kspace'),
        ),
        kwargs={
            'calibration_size': Param(name='calibration_size'),
            'block_size': Param(name='block_size'),
        },
        targets=(
            Output(name='csm'),
        ),
    )
