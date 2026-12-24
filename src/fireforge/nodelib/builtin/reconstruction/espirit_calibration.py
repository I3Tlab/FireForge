from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import CSM, EIGENVALUE_MAPS, KSPACE


class ESPIRiTCalibration(Node):
    NAME = "espirit_calibration"
    INPUTS = PortMap(
        Port('calibration_kspace', KSPACE),
    )
    OUTPUTS = PortMap(
        Port('csm', CSM),
        Port('eigenvalue_maps', EIGENVALUE_MAPS),
    )
    PARAMS = ParamMap(
        Field('kernel_size', 'int', default=6),
        Field('threshold', 'float', default=0.02),
        Field('crop', 'float', default=0.8),
        Field('num_maps', 'int', default=1),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.reconstruction:espirit_calibration',
        args=(
            Input(name='calibration_kspace'),
        ),
        kwargs={
            'kernel_size': Param(name='kernel_size'),
            'threshold': Param(name='threshold'),
            'crop': Param(name='crop'),
            'num_maps': Param(name='num_maps'),
        },
        targets=(
            Output(name='csm'),
            Output(name='eigenvalue_maps'),
        ),
    )
