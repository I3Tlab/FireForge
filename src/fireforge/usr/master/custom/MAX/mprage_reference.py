from fireforgekit import FireForgeOperation, Node, Output, Param
from fireforgekit import Field, ParamMap, Port, PortMap


class MPRAGEReference(Node):
    NAME = "mprage_reference"
    INPUTS = PortMap()
    OUTPUTS = PortMap(
        Port('reference_image', 'reference_image_xyz'),
    )
    PARAMS = ParamMap(
        Field('path', 'path', default=''),
        Field('key', 'str', default='Mprage2Flair'),
        Field('axis_order', 'choice', default='xyz', options=['xyz', 'zyx']),
    )

    OPERATION = FireForgeOperation(
        spec='fireforgekit.engines.max.prior_pipeline:load_mprage_reference',
        args=(
            Param(name='path'),
        ),
        kwargs={
            'key': Param(name='key'),
            'axis_order': Param(name='axis_order'),
        },
        targets=(
            Output(name='reference_image'),
        ),
    )
