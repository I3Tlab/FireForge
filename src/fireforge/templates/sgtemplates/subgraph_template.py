from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output
from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import Port, PortMap
from fireforge.nodelib.port import registry

class SUBGRAPH_CLASS_NAME(Node):
    NAME = SUBGRAPH_NODE_NAME
    SUBGRAPH = True

    IO_INJECTION_MARKER

    PARAMS = ParamMap()

    OPERATION_INJECTION_MARKER
