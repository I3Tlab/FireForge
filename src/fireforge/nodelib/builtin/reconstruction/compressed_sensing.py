from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param

from fireforge.nodelib.node import Node
from fireforge.nodelib.param import Field, ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import CSM, IMAGE, KSPACE, RECON_RESIDUAL, SAMPLE_MASK


class CompressedSense(Node):
    NAME = "compressed_sensing"
    
    INPUTS = PortMap(
        Port('kspace', KSPACE),
        Port('csm', CSM),
        Port('sampling_mask', SAMPLE_MASK),
    )
    
    OUTPUTS = PortMap(
        Port('img', IMAGE),
        Port('residual', RECON_RESIDUAL),
    )
    
    PARAMS = ParamMap(
        Field('wavelet_weight', 'float', default=0.001),
        Field('tv_weight', 'float', default=0.0),
        Field('iterations', 'int', default=100),
        Field('gpu', 'bool', default=False),
    )

    OPERATION = FireForgeOperation(
        spec="fireforge.nodelib.engine.reconstruction:compressed_sensing",
        args=(
            Input(name="kspace"),
            Input(name="csm"),
            Input(name="sampling_mask"),
        ),
        kwargs={
            "wavelet_weight": Param(name="wavelet_weight"),
            "tv_weight": Param(name="tv_weight"),
            "iterations": Param(name="iterations"),
            "gpu": Param(name="gpu"),
        },
        targets=(Output(name="img"), Output(name="residual")),
    )
