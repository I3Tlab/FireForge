from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output
from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port import registry

class MaxReconstruction(Node):
    NAME = 'max_reconstruction'
    SUBGRAPH = True
    COLOR = (105, 65, 137)
    INPUTS = PortMap(Port('kspace', 'kspace'), Port('csm', 'csm'), Port('tissue_mask', 'tissue_mask'), Port('prior_model', 'prior_model'), Port('reference_image', 'reference_image_xyz'))
    OUTPUTS = PortMap(Port('recon_img', 'img'), Port('dx', 'img'))
    PARAMS = ParamMap()
    OPERATION = FireForgeOperation(spec='fireforge.usr.subgraphs.engines.max_reconstruction:run_max_reconstruction', args=(Input(name='kspace'), Input(name='csm'), Input(name='tissue_mask'), Input(name='prior_model'), Input(name='reference_image')), kwargs={}, targets=(Output(name='recon_img'), Output(name='dx')))
