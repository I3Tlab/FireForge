from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import COIL_TRANSFORM, KSPACE


class CoilCompressSVD(Node):
    NAME = "coil_compress_svd"
    INPUTS = PortMap(
        Port('kspace', KSPACE),
        Port('calibration_kspace', KSPACE),
    )
    OUTPUTS = PortMap(
        Port('kspace', KSPACE),
        Port('calibration_kspace', KSPACE),
        Port('compression_matrix', COIL_TRANSFORM),
    )
    PARAMS = ParamMap(
        Field('n_coils', 'int', default=0),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.reconstruction:coil_compress_svd',
        args=(
            Input(name='kspace'),
            Input(name='calibration_kspace'),
        ),
        kwargs={
            'n_coils': Param(name='n_coils'),
        },
        targets=(
            Output(name='kspace'),
            Output(name='calibration_kspace'),
            Output(name='compression_matrix'),
        ),
    )
