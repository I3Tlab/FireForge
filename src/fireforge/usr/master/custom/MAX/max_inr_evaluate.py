from fireforgekit import (
    Discard,
    FireForgeOperation,
    Input,
    Node,
    Output,
    Port,
    PortMap,
)


class MaxINREvaluate(Node):
    NAME = 'max_inr_evaluate'
    INPUTS = PortMap(
        Port('fit_state', 'max_inr_state'),
    )
    OUTPUTS = PortMap(
        Port('x_inr', 'x_inr'),
        Port('inr_model', 'inr_model'),
        Port('latent_inp', 'latent_inp'),
    )

    OPERATION = FireForgeOperation(
        spec='fireforgekit.engines.max.Reconstruction:evaluate_inr_fit',
        args=(
            Input(name='fit_state'),
        ),
        kwargs={},
        targets=(
            Output(name='x_inr'),
            Output(name='inr_model'),
            Output(name='latent_inp'),
            Discard(),
        ),
    )
