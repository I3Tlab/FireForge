from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import COIL_IMAGE, CSM, IMAGE


class AdaptiveCoilCombine(Node):
    NAME = "adaptive_coil_combine"

    INPUTS = PortMap(
        Port('coil_img', COIL_IMAGE),
    )
    OUTPUTS = PortMap(
        Port('img', IMAGE),
        Port('csm', CSM),
    )
    PARAMS = ParamMap(
        Field('block_size', 'int', default=7),
        Field('iterations', 'int', default=8),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.coils:adaptive_coil_combine',
        args=(
            Input(name='coil_img'),
        ),
        kwargs={
            'block_size': Param(name='block_size'),
            'iterations': Param(name='iterations'),
        },
        targets=(
            Output(name='img'),
            Output(name='csm'),
        ),
    )
