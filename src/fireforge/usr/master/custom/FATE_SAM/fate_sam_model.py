from fireforgekit import FireForgeOperation, Node, Output, Param
from fireforgekit import Field, ParamMap, PortMap, Port


class FATESAMModel(Node):
    NAME = "fate_sam_model"
    INPUTS = PortMap()
    OUTPUTS = PortMap(
        Port('model', 'fate_sam_model'),
    )
    PARAMS = ParamMap(
        Field('gpu_index', 'int', default=0),
    )

    OPERATION = FireForgeOperation(
        spec='fireforgekit.engines.fate_sam:load_model',
        args=(),
        kwargs={
            'gpu_index': Param(name='gpu_index', converter=int),
        },
        targets=(
            Output(name='model'),
        ),
    )
