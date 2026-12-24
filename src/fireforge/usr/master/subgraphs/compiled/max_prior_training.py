from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output
from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port import registry

class MaxPriorTraining(Node):
    NAME = 'max_prior_training'
    SUBGRAPH = True
    COLOR = (52, 84, 150)
    INPUTS = PortMap(Port('reference_image', 'reference_image_xyz'), Port('tissue_mask', 'tissue_mask'))
    OUTPUTS = PortMap(Port('prior_model', 'prior_model'))
    PARAMS = ParamMap()
    OPERATION = FireForgeOperation(spec='fireforge.usr.subgraphs.engines.max_prior_training:run_max_prior_training', args=(Input(name='reference_image'), Input(name='tissue_mask')), kwargs={}, targets=(Output(name='prior_model'),))
