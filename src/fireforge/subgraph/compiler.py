import ast
import keyword
import os
import shutil
from pathlib import Path

import fireforge.constants as constants
from fireforge.state import state, state_manager

from fireforge.graph.compiler.injector import InjectionError, Injector
from fireforge.graph.compiler.operation import FireForgeOperation
from fireforge.graph.compiler.validator import GraphValidator
from fireforge.logger.file.logger import logger
from fireforge.nodelib.port import registry
from fireforge.nodelib.port.port import Port, PortMap, port_type_name
from fireforge.nodelib.registry import REGISTRY
from fireforge.subgraph.update import update_registry


class SubGraphCompilationError(Exception):
    pass

class SubGraphCompiler:
    def __init__(self, graph, output_file=None, stdout=None):
        self.stdout = stdout
        self.graph = graph
        self.output_file = output_file or f"{state.project_name}.py"
        self.template_path = os.path.join(
            constants.SUBGRAPH_TEMPLATE_PATH,
            "subgraph_template.py",
        )

        self.verbose = False
        self.input_ports = PortMap()
        self.output_ports = PortMap()
        self.output_vars = {}

    def activity(self, message, phase="SubgraphCompiler"):
        logger(
            self.verbose,
            f"[{phase}]",
            message,
            constants.SUBGRAPH_COMPILATION_LOG,
        )
        if self.verbose and self.stdout is not None:
            self.stdout(f"[{phase}] {message}")

    def validate_names(self):
        output_path = Path(self.output_file)
        if output_path.name != self.output_file or output_path.suffix != ".py":
            raise SubGraphCompilationError(
                "Subgraph output must be a Python filename without directories"
            )

        self.module_name = output_path.stem
        if not self.module_name.isidentifier() or keyword.iskeyword(self.module_name):
            raise SubGraphCompilationError(
                f"Invalid subgraph module name: {self.module_name!r}"
            )
        if not self.class_name.isidentifier() or keyword.iskeyword(self.class_name):
            raise SubGraphCompilationError(
                f"Invalid subgraph class name: {self.class_name!r}"
            )
        if state.project_name.lower() == "base":
            raise SubGraphCompilationError("Invalid project name.")

        existing = REGISTRY.get(self.module_name)
        if existing is not None and not getattr(existing, "SUBGRAPH", False):
            raise SubGraphCompilationError(
                f"Invalid subgraph name {self.module_name!r}; "
                "it is already an existing node."
            )

    def setup_dir(self):
        if not state.project_name:
            raise SubGraphCompilationError(
                "No project name set; cannot create output file."
            )

        self.validate_names()
        os.makedirs(constants.SUBGRAPH_OUTPUT_DIR, exist_ok=True)
        os.makedirs(constants.SUGBRAPH_ENGINE_OUTPUT_DIR, exist_ok=True)

        self.nodefile = os.path.join(
            constants.SUBGRAPH_OUTPUT_DIR,
            self.output_file,
        )
        self.enginefile = os.path.join(
            constants.SUGBRAPH_ENGINE_OUTPUT_DIR,
            self.output_file,
        )
        self.function_name = f"run_{self.module_name}"
        self.operation_spec = (
            f"fireforge.usr.subgraphs.engines.{self.module_name}:"
            f"{self.function_name}"
        )

    @staticmethod
    def var_name(node_id, port_name):
        if port_name == "data": return "data"

        return f"{node_id}_{port_name}"

    def get_input_vars(self, nid):
        input_vars = {}
        for src, src_port, dst, dst_port in self.graph.connections:
            if dst != nid:
                continue
            if self.graph.nodes[src].NAME == "input_subgraph":
                input_vars[dst_port] = dst_port
            else:
                input_vars[dst_port] = self.var_name(src, src_port)
        return input_vars

    def get_output_vars(self, nid):
        return {
            port: self.var_name(nid, port)
            for port in self.graph.nodes[nid].OUTPUTS
        }

    def register_input(self, port_name, port_type):
        if port_name in self.input_ports and port_type_name(self.input_ports[port_name].ptype) != port_type_name(port_type):
            raise SubGraphCompilationError(
                f"Subgraph input {port_name!r} has conflicting types"
            )
        if port_name not in self.input_ports:
            self.input_ports = PortMap(
                *self.input_ports.values(), Port(port_name, port_type)
            )

    def register_output(self, port_name, port_type, variable):
        if port_name in self.output_ports and (
            port_type_name(self.output_ports[port_name].ptype) != port_type_name(port_type)
            or self.output_vars[port_name] != variable
        ):
            raise SubGraphCompilationError(
                f"Subgraph output {port_name!r} is connected more than once"
            )
        if port_name not in self.output_ports:
            self.output_ports = PortMap(
                *self.output_ports.values(), Port(port_name, port_type)
            )
            self.output_vars[port_name] = variable

    def discover_ports(self):
        self.input_ports = PortMap()
        self.output_ports = PortMap()
        self.output_vars = {}

        for nid in self.graph.graph:
            node = self.graph.nodes[nid]
            if node.NAME == "input_subgraph":
                for src, _, dst, dst_port in self.graph.connections:
                    if src != nid:
                        continue
                    self.register_input(dst_port, self.graph.nodes[dst].INPUTS[dst_port].ptype)
            elif node.NAME == "output_subgraph":
                for src, src_port, dst, dst_port in self.graph.connections:
                    if dst != nid:
                        continue
                    variable = (
                        dst_port if self.graph.nodes[src].NAME == "input_subgraph"
                        else self.var_name(src, src_port)
                    )
                    self.register_output(
                        src_port,
                        self.graph.nodes[src].OUTPUTS[src_port].ptype,
                        variable,
                    )

        self.activity(f"Interface: inputs={list(self.input_ports)}, outputs={list(self.output_ports)}")

    def compile_engine_function(self):
        count = sum(self.graph.nodes[nid].NAME not in {"input_subgraph", "output_subgraph"} for nid in self.graph.graph)
        self.activity(f"Generating AST for {count} operation nodes", phase="Compiler")
        imports = []
        operations = []

        for nid in self.graph.graph:
            node = self.graph.nodes[nid]
            if node.NAME in {"input_subgraph", "output_subgraph"}:
                continue

            operation = node.OPERATION

            if not isinstance(operation, FireForgeOperation):
                raise SubGraphCompilationError(
                    f"Node '{nid}' ({node.NAME}) has not been ported to OPERATION"
                )

            input_vars = self.get_input_vars(nid)
            output_vars = self.get_output_vars(nid)

            try:
                compiled = operation.compile(
                    input_vars,
                    output_vars,
                    node.get_params(),
                )
            except ValueError as error:
                raise SubGraphCompilationError(
                    f"Could not compile node '{nid}' ({node.NAME}): {error}"
                ) from error

            imports.extend(compiled.imports)
            operations.extend(compiled.operation)

        return_values = [
            ast.Name(id=self.output_vars[name], ctx=ast.Load())
            for name in self.output_ports
        ]
        if len(return_values) == 1:
            return_value = return_values[0]
        else:
            return_value = ast.Tuple(elts=return_values, ctx=ast.Load())

        function = ast.FunctionDef(
            name=self.function_name,
            args=ast.arguments(
                posonlyargs=[],
                args=[ast.arg(arg=name) for name in self.input_ports],
                vararg=None,
                kwonlyargs=[],
                kw_defaults=[],
                kwarg=None,
                defaults=[],
            ),
            body=imports + operations + [ast.Return(value=return_value)],
            decorator_list=[],
        )
        module = ast.fix_missing_locations(
            ast.Module(body=[function], type_ignores=[])
        )
        Path(self.enginefile).write_text(ast.unparse(module) + "\n")
        self.activity(f"Wrote engine function to '{self.enginefile}'")

    def generate_operation_call(self):
        def bindings(expression, names):
            return ast.Tuple(
                elts=[
                    ast.Call(
                        func=ast.Name(id=expression, ctx=ast.Load()),
                        args=[],
                        keywords=[ast.keyword(arg="name", value=ast.Constant(value=name))],
                    )
                    for name in names
                ],
                ctx=ast.Load(),
            )

        return ast.Assign(
            targets=[ast.Name(id="OPERATION", ctx=ast.Store())],
            value=ast.Call(
                func=ast.Name(id="FireForgeOperation", ctx=ast.Load()),
                args=[],
                keywords=[
                    ast.keyword(arg="spec", value=ast.Constant(value=self.operation_spec)),
                    ast.keyword(
                        arg="args",
                        value=bindings("Input", self.input_ports),
                    ),
                    ast.keyword(arg="kwargs", value=ast.Dict(keys=[], values=[])),
                    ast.keyword(
                        arg="targets",
                        value=bindings("Output", self.output_ports),
                    ),
                ],
            ),
        )

    def node_injections(self):
        def port_expression(ptype):
            if isinstance(ptype, str):
                return ast.Constant(value=ptype)
            for name, value in vars(registry).items():
                if name.isupper() and value is ptype:
                    return ast.Attribute(
                        value=ast.Name(id="registry", ctx=ast.Load()),
                        attr=name,
                        ctx=ast.Load(),
                    )
            if isinstance(ptype, registry.Misc):
                return ast.Call(
                    func=ast.Attribute(
                        value=ast.Name(id="registry", ctx=ast.Load()),
                        attr="Misc",
                        ctx=ast.Load(),
                    ),
                    args=[ast.Constant(value=ptype.name)],
                    keywords=[],
                )
            return ast.Call(
                func=ast.Attribute(
                    value=ast.Name(id="registry", ctx=ast.Load()),
                    attr="PortType",
                    ctx=ast.Load(),
                ),
                args=[
                    ast.Constant(value=ptype.name),
                    ast.Constant(value=ptype.dtype),
                    ast.parse(repr(ptype.shape), mode="eval").body,
                ],
                keywords=[],
            )

        io_statements = [
            ast.Assign(
                targets=[ast.Name(id=attribute, ctx=ast.Store())],
                value=ast.Call(
                    func=ast.Name(id="PortMap", ctx=ast.Load()),
                    args=[
                        ast.Call(
                            func=ast.Name(id="Port", ctx=ast.Load()),
                            args=[
                                ast.Constant(value=name),
                                port_expression(port.ptype),
                            ],
                            keywords=[],
                        )
                        for name, port in ports.items()
                    ],
                    keywords=[],
                ),
            )
            for attribute, ports in (("INPUTS", self.input_ports), ("OUTPUTS", self.output_ports))
        ]

        operation_statement = self.generate_operation_call()

        return {
            "IO_INJECTION_MARKER": [
                ast.Assign(
                    targets=[ast.Name(id="COLOR", ctx=ast.Store())],
                    value=ast.parse(repr(self.color), mode="eval").body,
                ),
                *io_statements,
            ],
            "OPERATION_INJECTION_MARKER": [operation_statement],
        }

    def inject_node(self):
        injections = self.node_injections()
        shutil.copy2(self.template_path, self.nodefile)
        Injector(
            self.nodefile,
            injections,
            replacements={
                "SUBGRAPH_CLASS_NAME": self.class_name,
                "SUBGRAPH_NODE_NAME": self.module_name,
            },
        ).inject()
        self.activity("Node wrapper injection successful", phase="Compiler")

    def validate_graph(self):
        self.activity(f"Compiling subgraph ({len(self.graph.nodes)} nodes, {len(self.graph.connections)} connections)")
        validator = GraphValidator(self.graph, stdout=self.stdout)
        validator.validate(verbose=self.verbose)

    def register_subgraph(self):
        update_registry()
        self.activity(
            f"Subgraph successfully generated at '{self.nodefile}' "
            f"Generated engine function at '{self.enginefile}'"
        )

    @state_manager
    def compile(
        self,
        class_name,
        verbose=False,
        color=None,
    ):
        self.verbose = verbose
        self.class_name = class_name
        existing = REGISTRY.get(Path(self.output_file).stem)
        self.color = color if color is not None else getattr(existing, "COLOR", None)
        if self.color is not None:
            if not isinstance(self.color, (tuple, list)) or len(self.color) != 3 or any(
                type(channel) is not int or not 0 <= channel <= 255 for channel in self.color
            ):
                raise SubGraphCompilationError("Subgraph color must contain three RGB integers from 0 to 255")
            self.color = tuple(self.color)

        logger.clear(verbose, constants.SUBGRAPH_COMPILATION_LOG)

        self.validate_graph()
        self.setup_dir()
        self.discover_ports()
        self.compile_engine_function()
        self.inject_node()
        self.register_subgraph()
        self.activity("Compilation successful")
