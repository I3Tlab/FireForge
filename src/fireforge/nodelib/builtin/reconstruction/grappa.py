from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import KSPACE, SAMPLE_MASK


class GRAPPA(Node):
    NAME = "grappa"
    INPUTS = PortMap(
        Port('kspace', KSPACE),
        Port('calibration_kspace', KSPACE),
        Port('sampling_mask', SAMPLE_MASK),
        Port('calibration_mask', SAMPLE_MASK),
    )
    OUTPUTS = PortMap(
        Port('kspace', KSPACE),
    )
    PARAMS = ParamMap(
        Field('kernel_height', 'int', default=5),
        Field('kernel_width', 'int', default=5),
        Field('regularization', 'float', default=0.01),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.reconstruction:grappa_recon',
        args=(
            Input(name='kspace'),
            Input(name='calibration_kspace'),
            Input(name='sampling_mask'),
            Input(name='calibration_mask'),
        ),
        kwargs={
            'kernel_height': Param(name='kernel_height'),
            'kernel_width': Param(name='kernel_width'),
            'regularization': Param(name='regularization'),
        },
        targets=(
            Output(name='kspace'),
        ),
    )
