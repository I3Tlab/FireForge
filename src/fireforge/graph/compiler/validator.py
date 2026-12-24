from fireforge.state import state_manager

from fireforge import constants
from fireforge.nodelib.port.port import port_type_name
from fireforge.logger.file.logger import logger

from fireforge.graph.compiler.utils import get_input_vars_u


class ValidationError(Exception):
    pass

class GraphValidator:
    def __init__(self, graph, stdout=None):
        self.INPUT_REGISTRY = [
            'input_kspace',
            'input_img',
            'input_recon',
            'input_subgraph'
        ]

        self.OUTPUT_REGISTRY = [
            'output_kspace',
            'output_img',
            'output_subgraph'
        ]

        self.stdout = stdout
        self.graph = graph
        self.verbose = False

        self.nodes = graph.nodes
        self.connections = graph.connections

    def activity(self, message):
        logger(self.verbose, "[Validator]", message, constants.VALIDATION_LOG)
        if self.verbose and self.stdout is not None:
            self.stdout(f"[Validator] {message}")

    def validate_nodes(self):
        if not self.nodes:
            raise ValidationError("Graph is empty.")

        for nid, node in self.nodes.items():
            if self.graph.is_subgraph and node.NAME == 'input_recon':
                raise ValidationError(f"Node '{nid}' uses InputRecon in a subgraph; use InputSubgraph instead.")

    def validate_variable_names(self):
        owners = {port: src for src, _, _, port in self.connections
                  if self.nodes[src].NAME == 'input_subgraph'}
        for nid, node in self.nodes.items():
            for port in node.OUTPUTS:
                name = f'{nid}_{port}'
                if port != 'data' and owners.setdefault(name, nid) != nid:
                    raise ValidationError(f"Nodes '{owners[name]}' and '{nid}' both use the variable '{name}'. Rename one of them.")

    def validate_input_node(self):
        for nid in self.nodes:
            if self.nodes[nid].NAME in self.INPUT_REGISTRY:
                return True

        raise ValidationError("No Input Node Detected.")

    def validate_output_node(self):
        output_names = {node.NAME for node in self.nodes.values()}
        if self.graph.is_subgraph:
            if output_names.intersection(('output_img', 'output_kspace')):
                raise ValidationError("OutputImg and OutputKspace are for reconstruction graphs. Use OutputSubgraph instead.")
            if 'output_subgraph' not in output_names:
                raise ValidationError("Subgraph requires an OutputSubgraph node.")
        elif not output_names.intersection(self.OUTPUT_REGISTRY):
            raise ValidationError("No Output Node Detected.")
        elif sum(node.NAME in self.OUTPUT_REGISTRY for node in self.nodes.values()) > 1:
            raise ValidationError("Reconstruction graphs require exactly one output node.")

        return True

    def validate_connections(self):
        for src, src_port, dst, dst_port in self.connections:

            src_type = port_type_name(self.nodes[src].OUTPUTS[src_port].ptype)
            dst_type = port_type_name(self.nodes[dst].INPUTS[dst_port].ptype)

            if src_type != dst_type and src_type != 'any' and dst_type != 'any':
                raise ValidationError(
                    f"Mismatch between {src}.{src_port} ({src_type}) and "
                    f"{dst}.{dst_port} ({dst_type}) | "
                    f"src, {src}: {self.graph.nodes[src].NAME} | "
                    f"dst, {dst}: {self.graph.nodes[dst].NAME}"
                )

    def validate_destination_ports(self):
        port_map = [(dst, dst_port) for _, _, dst, dst_port in self.connections]
        for dst, dst_port in port_map:

            is_collector = self.graph.is_subgraph and self.nodes[dst].NAME == 'output_subgraph'
            if port_map.count((dst, dst_port)) > 1 and not is_collector:
                raise ValidationError(f"Overpopulated destination port detected: {dst}.{dst_port}. ({dst}:{self.graph.nodes[dst].NAME})")

    def validate_connected_nodes(self):
        connected_nodes = set()

        for src, _, dst, _ in self.connections:
            connected_nodes.add(src)
            connected_nodes.add(dst)

        for nid in self.nodes:
            if nid not in connected_nodes:
                raise ValidationError(f"Orphaned Node {nid} ({self.nodes[nid].NAME}) detected.")

    def validate_node_order(self):
        self.graph.generate_graph()

    def validate_connectivity(self):
        if self.graph.is_subgraph or not self.nodes:
            return

        neighbors = {nid: set() for nid in self.nodes}
        for src, _, dst, _ in self.connections:
            neighbors[src].add(dst)
            neighbors[dst].add(src)

        visited = {next(iter(self.nodes))}
        pending = list(visited)
        while pending:
            for nid in neighbors[pending.pop()] - visited:
                visited.add(nid)
                pending.append(nid)

        if len(visited) != len(self.nodes):
            raise ValidationError("Reconstruction graph contains disconnected components.")

    def validate_traversal(self):
        
        for nid in self.graph.graph:

            input_vars = get_input_vars_u(self.graph, nid)


            inputs = self.graph.nodes[nid].INPUTS


            operation = getattr(self.graph.nodes[nid], "OPERATION", None)
            optional_inputs = getattr(operation, "optional_inputs", set())

            for port in inputs:
                if port not in input_vars and port not in optional_inputs:
                    raise ValidationError(f"Node '{nid}' is missing a connection on port '{port}'")


    @state_manager
    def validate(self, verbose=False):
        self.verbose = verbose
        logger.clear(verbose, constants.VALIDATION_LOG)

        self.activity(f"Validating graph ({len(self.nodes)} nodes, {len(self.connections)} connections)")
        try:
            self.validate_nodes()
            self.validate_input_node()
            self.validate_output_node()
            self.validate_connected_nodes()
            self.validate_variable_names()
            self.activity("Graph constraints passed (input, output, orphans)")
            self.validate_connections()
            self.validate_destination_ports()
            count = len(self.connections)
            self.activity(f"Port compatibility and cardinality passed ({count}/{count} connections)")
            self.validate_node_order()
            self.validate_connectivity()
            self.activity(f"Topological order (cycle-free): {' -> '.join(self.graph.graph)}")
            self.validate_traversal()
            count = len(self.nodes)
            self.activity(f"Required inputs satisfied ({count}/{count} nodes)")
        except Exception as error:
            self.activity(f"Validation failed: {error}")
            raise
        self.activity("Validation successful")
