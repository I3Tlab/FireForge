from fireforge.nodelib.registry import REGISTRY
from fireforge.nodelib.node import Node
from fireforge.state import state_manager

class GraphError(Exception):
    pass

class Graph:
    def __init__(self, is_subgraph=False):
        self.nodes = {}
        self.connections = []
        
        self.is_subgraph = is_subgraph
    
    @state_manager
    def add(self, nid, node, **params):
        if node not in REGISTRY:
            raise GraphError(f"Node {node} not found in registry.")
        instance = REGISTRY[node]()
        if params:
            instance.set_params(**params)
        self.add_instance(nid, instance)

    @state_manager
    def add_instance(self, nid, node):
        if not isinstance(node, Node):
            raise GraphError("Expected a Node instance.")
        if nid in self.nodes:
            raise GraphError(f"Node ID '{nid}' already exists.")

        self.nodes[nid] = node
    
    @state_manager
    def next_node_id(self, start=0):
        indices = [int(nid.rsplit("_", 1)[1]) for nid in self.nodes
                   if isinstance(nid, str) and "_" in nid
                   and nid.rsplit("_", 1)[1].isdigit()]
        return f"node_{max([start, *indices]) + 1}"

    @state_manager
    def rmv(self, nid):
        self.nodes.pop(nid, None)
        self.connections = [
            connection for connection in self.connections
            if nid not in (connection[0], connection[2])
        ]
    
    @state_manager
    def connect(self, from_node, from_port, to_node, to_port):
        if from_node not in self.nodes:
            raise GraphError(f"Node '{from_node}' does not exist.")
        if to_node not in self.nodes:
            raise GraphError(f"Node '{to_node}' does not exist.")
        if (from_node, from_port, to_node, to_port) in self.connections:
            raise GraphError(f"Connection {from_node} -> {to_node} already exists.")
        if from_port not in self.nodes[from_node].OUTPUTS:
            raise GraphError(f"Output Port '{from_port}' does not exist.")
        if to_port not in self.nodes[to_node].INPUTS:
            raise GraphError(f"Input Port '{to_port}' does not exist.")

        self.connections.append((from_node, from_port, to_node, to_port))
    
    @state_manager
    def rmv_connection(self, cnc):
        if isinstance(cnc, int):
            self.connections = [connection for i, connection in enumerate(self.connections) if i != cnc]
            print(len(self.connections))
            return

        self.connections = [connection for connection in self.connections if connection != cnc]
    
    @state_manager
    def generate_graph(self):
        # utilizing topological sort
        
        indegree = {}

        for nid in self.nodes:
            indegree[nid] = 0
        
        for src, _, dst, _ in self.connections:
            indegree[dst] += 1
        
        queue = []

        for nid in indegree:
            if indegree[nid] == 0:
                queue.append(nid)
        
        self.graph = []

        while queue:
            current_nid = queue.pop(0)
            self.graph.append(current_nid)

            for src, _, dst, _ in self.connections:
                if src == current_nid:
                    indegree[dst] -= 1
                    if indegree[dst] == 0:
                        queue.append(dst)
        
        if len(self.graph) != len(self.nodes):
            raise GraphError("Graph contains a cycle")
