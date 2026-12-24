from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import KSPACE, SAMPLE_MASK


class DataConsistency(Node):
    NAME = "data_consistency"
    INPUTS = PortMap(
        Port('predicted_kspace', KSPACE),
        Port('acquired_kspace', KSPACE),
        Port('sampling_mask', SAMPLE_MASK),
    )
    OUTPUTS = PortMap(
        Port('kspace', KSPACE),
    )
    PARAMS = ParamMap(
        Field('mode', 'choice', default='hard', options=['hard', 'soft']),
        Field('weight', 'float', default=1.0),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.reconstruction:data_consistency',
        args=(
            Input(name='predicted_kspace'),
            Input(name='acquired_kspace'),
            Input(name='sampling_mask'),
        ),
        kwargs={
            'mode': Param(name='mode'),
            'weight': Param(name='weight'),
        },
        targets=(
            Output(name='kspace'),
        ),
    )
