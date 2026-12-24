from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import COIL_IMAGE


class CoilReduction(Node):
    NAME = "coil_reduction"

    INPUTS = PortMap(
        Port('coil_img', COIL_IMAGE),
    )
    OUTPUTS = PortMap(
        Port('coil_img', COIL_IMAGE),
    )

    PARAMS = ParamMap(
        Field('n_coils', 'int', default=15),
    )



    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.coils:coil_reduction',
        args=(
            Input(name='coil_img'),
        ),
        kwargs={
            'n_coils': Param(name='n_coils'),
        },
        targets=(
            Output(name='coil_img'),
        ),
    )
