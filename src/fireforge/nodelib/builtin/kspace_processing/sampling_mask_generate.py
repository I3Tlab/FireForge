from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import KSPACE, SAMPLE_MASK


class SamplingMaskGenerate(Node):
    NAME = "sampling_mask_generate"

    INPUTS = PortMap(
        Port('kspace', KSPACE),
    )
    OUTPUTS = PortMap(
        Port('sampling_mask', SAMPLE_MASK),
    )
    PARAMS = ParamMap(
        Field('acceleration', 'int', default=4),
        Field('acs_lines', 'int', default=24),
        Field('pattern', 'choice', default='uniform', options=['uniform', 'variable_density']),
        Field('density_power', 'float', default=2.0),
        Field('seed', 'int', default=0),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.kspace_processing:sampling_mask_generate',
        args=(
            Input(name='kspace'),
        ),
        kwargs={
            'acceleration': Param(name='acceleration'),
            'acs_lines': Param(name='acs_lines'),
            'pattern': Param(name='pattern'),
            'density_power': Param(name='density_power'),
            'seed': Param(name='seed'),
        },
        targets=(
            Output(name='sampling_mask'),
        ),
    )
