from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output
from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port import registry

class MaxAcquisitionSetup(Node):
    NAME = 'max_acquisition_setup'
    SUBGRAPH = True
    COLOR = (45, 110, 90)
    INPUTS = PortMap(Port('kspace', registry.KSPACE), Port('reference_kspace', registry.KSPACE), Port('sampling_mask', registry.SAMPLE_MASK), Port('reference_mask', registry.SAMPLE_MASK), Port('mrd_header', registry.MRD_HEADER))
    OUTPUTS = PortMap(Port('kspace', registry.KSPACE), Port('calibration_kspace', registry.KSPACE), Port('calibration_mask', registry.SAMPLE_MASK), Port('csm', registry.CSM), Port('tissue_mask', 'tissue_mask'))
    PARAMS = ParamMap()
    OPERATION = FireForgeOperation(spec='fireforge.usr.subgraphs.engines.max_acquisition_setup:run_max_acquisition_setup', args=(Input(name='kspace'), Input(name='reference_kspace'), Input(name='sampling_mask'), Input(name='reference_mask'), Input(name='mrd_header')), kwargs={}, targets=(Output(name='kspace'), Output(name='calibration_kspace'), Output(name='calibration_mask'), Output(name='csm'), Output(name='tissue_mask')))
