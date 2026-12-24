from fireforgekit import (
    Field,
    FireForgeOperation,
    Input,
    Node,
    Output,
    Param,
    ParamMap,
    Port,
    PortMap,
)


class MaxApplyAugmentations(Node):
    NAME = 'max_apply_augmentations'
    INPUTS = PortMap(
        Port('prepared_reference', 'reference_image_xyz'),
        Port('prepared_mask', 'tissue_mask'),
    )
    OUTPUTS = PortMap(
        Port('augmentations', 'augmentations'),
    )
    PARAMS = ParamMap(
        Field('max_augmentations', 'int', default=30),
    )

    OPERATION = FireForgeOperation(
        spec='fireforgekit.engines.max.graph_modules:apply_augmentations',
        args=(
            Input(name='prepared_reference'),
            Input(name='prepared_mask'),
        ),
        kwargs={
            'max_augmentations': Param(name='max_augmentations'),
        },
        targets=(
            Output(name='augmentations'),
        ),
    )
