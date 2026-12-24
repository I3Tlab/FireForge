from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import NOISE, NOISE_COVARIANCE


class NoiseCovarianceEstimate(Node):
    NAME = "noise_covariance_estimate"

    INPUTS = PortMap(
        Port('noise', NOISE),
    )
    OUTPUTS = PortMap(
        Port('covariance', NOISE_COVARIANCE),
    )
    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.reconstruction:noise_covariance_estimate',
        args=(
            Input(name='noise'),
        ),
        kwargs={},
        targets=(
            Output(name='covariance'),
        ),
    )
