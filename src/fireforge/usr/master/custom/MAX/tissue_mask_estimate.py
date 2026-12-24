from fireforgekit import FireForgeOperation, Input, Node, Output, Param
from fireforgekit import Field, ParamMap, Port, PortMap


class TissueMaskEstimate(Node):
    NAME = "tissue_mask_estimate"
    INPUTS = PortMap(
        Port('kspace', 'kspace'),
    )
    OUTPUTS = PortMap(
        Port('tissue_mask', 'tissue_mask'),
    )
    PARAMS = ParamMap(
        Field('threshold_frac', 'float', default=0.08),
        Field('closing_iters', 'int', default=2),
        Field('fill_holes', 'bool', default=True),
        Field('keep_largest_component', 'bool', default=True),
        Field('min_component_frac', 'float', default=0.01),
        Field('dilate_iters', 'int', default=0),
    )

    OPERATION = FireForgeOperation(
        spec='fireforgekit.engines.max.Reconstruction:estimate_tissue_mask',
        args=(
            Input(name='kspace'),
        ),
        kwargs={
            'threshold_frac': Param(name='threshold_frac'),
            'closing_iters': Param(name='closing_iters'),
            'fill_holes': Param(name='fill_holes'),
            'keep_largest_component': Param(name='keep_largest_component'),
            'min_component_frac': Param(name='min_component_frac'),
            'dilate_iters': Param(name='dilate_iters'),
        },
        targets=(
            Output(name='tissue_mask'),
        ),
        log_before='Estimating approximate tissue mask',
        log_after='Finished tissue mask estimation',
    )
