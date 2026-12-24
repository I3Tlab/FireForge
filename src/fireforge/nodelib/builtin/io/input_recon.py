from fireforge.graph.compiler.operation import FireForgeOperation, Global, Output
from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port.registry import ACQUISITION_HEADERS, AUXILIARY_DATA, KSPACE, MRD_HEADER, NOISE, SAMPLE_MASK


class InputRecon(Node):
    NAME = "input_recon"

    INPUTS = PortMap()
    OUTPUTS = PortMap(
        Port('kspace', KSPACE),
        Port('reference_kspace', KSPACE),
        Port('noise', NOISE),
        Port('phasecorr', AUXILIARY_DATA),
        Port('navigator', AUXILIARY_DATA),
        Port('sampling_mask', SAMPLE_MASK),
        Port('reference_mask', SAMPLE_MASK),
        Port('acquisition_headers', ACQUISITION_HEADERS),
        Port('reference_headers', ACQUISITION_HEADERS),
        Port('mrd_header', MRD_HEADER),
    )

    PARAMS = ParamMap()

    OPERATION = FireForgeOperation(
        spec='fireforge.nodelib.engine.io:reconstruction_inputs',
        args=(
            Global(name='pipeline_inputs'),
        ),
        kwargs={},
        targets=(
            Output(name='kspace'),
            Output(name='reference_kspace'),
            Output(name='noise'),
            Output(name='phasecorr'),
            Output(name='navigator'),
            Output(name='sampling_mask'),
            Output(name='reference_mask'),
            Output(name='acquisition_headers'),
            Output(name='reference_headers'),
            Output(name='mrd_header'),
        ),
    )
