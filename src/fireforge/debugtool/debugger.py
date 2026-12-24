from fireforge.state import state_manager

import os
from dataclasses import dataclass

import numpy as np

from fireforge import constants 

from fireforge.debugtool.utils import get_debug_files


@dataclass(frozen=True)
class ShapeRecord:
    nid: str
    node_name: str
    port: str
    type: str
    shape: tuple
    dtype: str
    path: str

    @property
    def is_available(self):
        return self.path is not None


class Debugger:
    def __init__(self, graph, debug_name=None):
        self.graph = graph
        self.debug_name = debug_name
        
        self.order = self.get_order()
        self.debug_path = os.path.join(constants.DEBUG_DIR, self.debug_name)
        
        self.debug_files = get_debug_files(self.debug_path)
    
        self.file_variables = {
            os.path.splitext(os.path.basename(path))[0]: path
            for path in self.debug_files
        }
        

    def get_order(self):
        self.graph.generate_graph()
        return list(self.graph.graph)

    def variable_name(self, nid, port):
        return f"{nid}_{port}"

    def load(self, nid, port):
        path = self.file_variables[self.variable_name(nid, port)]
        return np.load(path, allow_pickle=False)

    def record(self, nid, port, type, variable):
        path = self.file_variables.get(variable)
        shape = dtype = None
        if path:
            try:
                value = np.load(path, mmap_mode="r", allow_pickle=False)
                shape = tuple(value.shape)
                dtype = str(value.dtype)
            except (OSError, ValueError):
                path = None

        node = self.graph.nodes[nid]
        
        return ShapeRecord(
            nid=nid,
            node_name=getattr(node, "NAME", node.__class__.__name__),
            port=port,
            type=type,
            shape=shape,
            dtype=dtype,
            path=path,
        )

    def inspect(self):
        records = []
        incoming = {}
        for src, src_port, dst, dst_port in self.graph.connections:
            if dst not in incoming:
                incoming[dst] = {}

            incoming[dst][dst_port] = (src, src_port)

        for nid in self.order:
            node = self.graph.nodes[nid]
            
            for port in node.INPUTS:
                source = incoming[nid][port]
                variable = self.variable_name(*source) if source else ""
                
                records.append(self.record(nid, port, "input", variable))
            for port in node.OUTPUTS:
                records.append(
                    self.record(
                        nid,
                        port,
                        "output",
                        self.variable_name(nid, port),
                    )
                )
        return records

    def describe(self, record):
        if not record.is_available:
            return "not captured"
        dimensions = " x ".join(str(size) for size in record.shape) or "scalar"
        return f"({dimensions})  {record.dtype}"

    def render(self):
        records = self.inspect()
        grouped = {nid: [] for nid in self.order}
        for record in records:
            grouped[record.nid].append(record)

        title = f"Data shape trace: {os.path.basename(self.debug_path)}"
        lines = [title, "=" * len(title)]
        for index, nid in enumerate(self.order, start=1):
            node_records = grouped[nid]
            node_name = (
                node_records[0].node_name
                if node_records
                else self.graph.nodes[nid].NAME
            )
            lines.append(f"{index:>2}. {nid}  [{node_name}]")
            for record in node_records:
                marker = "IN " if record.type == "input" else "OUT"
                lines.append(
                    f"    {marker}  {record.port:<18} {self.describe(record)}"
                )
                
        return "\n".join(lines)

    @state_manager
    def render_dict(self):
        records = self.inspect()

        grouped = {nid: [] for nid in self.order}
        for record in records:
            grouped[record.nid].append(record)

        result = {}

        for index, nid in enumerate(self.order, start=1):
            node_records = grouped[nid]
            
            node_name = (
                node_records[0].node_name
                if node_records
                else self.graph.nodes[nid].NAME
            )

            result[nid] = {
                "index": index,
                "node_name": node_name,
                "records": [],
            }

            for record in node_records:
                result[nid]["records"].append(
                    {
                        "type": record.type,
                        "port": record.port,
                        "description": self.describe(record),
                    }
                )

        return result

    def display(self):
        text = self.render()
        
        print(text)
