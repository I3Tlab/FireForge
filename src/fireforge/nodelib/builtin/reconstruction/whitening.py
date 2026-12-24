from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import COIL_TRANSFORM, KSPACE, NOISE, NOISE_COVARIANCE


class Whitening(Node):
    NAME = "whitening"
    INPUTS = PortMap(
        Port('kspace', KSPACE),
        Port('noise', NOISE),
    )
    OUTPUTS = PortMap(
        Port('kspace', KSPACE),
        Port('whitener', COIL_TRANSFORM),
        Port('covariance', NOISE_COVARIANCE),
    )
    PARAMS = ParamMap(
        Field('normalize', 'bool', default=False),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.reconstruction:whitening',
        args=(
            Input(name='kspace'),
            Input(name='noise'),
        ),
        kwargs={
            'normalize': Param(name='normalize'),
        },
        targets=(
            Output(name='kspace'),
            Output(name='whitener'),
            Output(name='covariance'),
        ),
    )
