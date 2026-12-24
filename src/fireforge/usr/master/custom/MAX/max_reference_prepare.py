from fireforgekit import (
    FireForgeOperation,
    Input,
    Node,
    Output,
    Port,
    PortMap,
)


class MaxReferencePrepare(Node):
    NAME = 'max_reference_prepare'
    INPUTS = PortMap(
        Port('reference_image', 'reference_image_xyz'),
        Port('tissue_mask', 'tissue_mask'),
    )
    OUTPUTS = PortMap(
        Port('prepared_reference', 'reference_image_xyz'),
        Port('prepared_mask', 'tissue_mask'),
    )

    OPERATION = FireForgeOperation(
        spec='fireforgekit.engines.max.graph_modules:prepare_reference',
        args=(
            Input(name='reference_image'),
            Input(name='tissue_mask'),
        ),
        kwargs={},
        targets=(
            Output(name='prepared_reference'),
            Output(name='prepared_mask'),
        ),
    )
