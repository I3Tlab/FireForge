from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import IMAGE


class MaskImageCombine(Node):
    NAME = "mask_image_combine"
    INPUTS = PortMap(
        Port('img', IMAGE),
        Port('mask', IMAGE),
    )
    OUTPUTS = PortMap(
        Port('img', IMAGE),
    )
    PARAMS = ParamMap(
        Field('mode', 'choice', default='contour', options=['contour', 'overlay', 'masked']),
        Field('alpha', 'float', default=0.55),
        Field('background_dim', 'float', default=0.75),
        Field('line_width', 'int', default=1),
        Field('halo', 'bool', default=False),
        Field('labels', 'str', default=''),
        Field('keep_largest', 'choice', default='off', options=['off', 'slice', 'volume']),
    )

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.img:combine_mask_image',
        args=(
            Input(name='img'),
            Input(name='mask'),
        ),
        kwargs={
            'mode': Param(name='mode'),
            'alpha': Param(name='alpha', converter=float),
            'background_dim': Param(name='background_dim', converter=float),
            'line_width': Param(name='line_width', converter=int),
            'halo': Param(name='halo', converter=bool),
            'labels': Param(name='labels', converter=str),
            'keep_largest': Param(name='keep_largest'),
        },
        targets=(
            Output(name='img'),
        ),
    )
