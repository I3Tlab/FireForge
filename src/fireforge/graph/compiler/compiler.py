import ast
import os
import shutil
import tempfile

from fireforge.graph.compiler.validator import GraphValidator

from fireforge.graph.compiler.injector import InjectionError, Injector
from fireforge.graph.compiler.operation import FireForgeOperation
from fireforge.logger.file.logger import logger

import fireforge.constants as constants
from fireforge.state import state, state_manager

class CompilationError(Exception):
    pass

class GraphCompiler:
    def __init__(self, graph, output_file=None, template_file=constants.DEFAULT_TEMPLATE, stdout=None):
        self.stdout = stdout
        self.graph = graph
        self.verbose = False

        self.template_file = template_file
        self.output_file = output_file or f'{state.project_name}.py'

        self.template_path = os.path.join(constants.TEMPLATE_PATH, self.template_file)

    def activity(self, message, phase="Compiler"):
        logger(self.verbose, f"[{phase}]", message, constants.COMPILATION_LOG)
        if self.verbose and self.stdout is not None:
            self.stdout(f"[{phase}] {message}")

    def validate_graph(self):
        self.activity(f"Compiling graph ({len(self.graph.nodes)} nodes, {len(self.graph.connections)} connections)")

        validator = GraphValidator(self.graph, stdout=self.stdout)

        validator.validate(verbose=self.verbose)

    def setup_dir(self, output_dir=None):
        if not state.project_name:
            raise CompilationError('No project name set; cannot create output file.')

        output_dir = output_dir or constants.OUTPUT_DIR
        os.makedirs(output_dir, exist_ok=True)

        self.output_path = os.path.join(output_dir, self.output_file)

    def inject(self, statements, output_path=None):
        Injector(
            output_path or self.output_path,
            statements,
            replacements={'DEBUG_NAME': self.debug or ''},
        ).inject()

        self.activity("Template injection successful", phase="Compiler")

    def write_pipeline(self, statements):
        descriptor, temporary_path = tempfile.mkstemp(
            dir=os.path.dirname(self.output_path),
            prefix=f'.{os.path.basename(self.output_path)}.',
            suffix='.tmp',
        )
        try:
            os.close(descriptor)
            shutil.copy2(self.template_path, temporary_path)
            self.inject(statements, output_path=temporary_path)
            os.replace(temporary_path, self.output_path)
        finally:
            if os.path.exists(temporary_path):
                os.remove(temporary_path)

        self.activity(f"Generated {self.output_path}")

    def get_input_vars(self, nid):
        input_vars = {}
        for src, src_port, dst, dst_port in self.graph.connections:
            if dst == nid:
                input_vars[dst_port] = self.var_name(src, src_port)

        return input_vars

    def get_output_vars(self, nid):
        return {port: self.var_name(nid, port) for port in self.graph.nodes[nid].OUTPUTS}

    def var_name(self, node_id, port_name):
        if port_name == 'data': return 'data'

        return f"{node_id}_{port_name}"

    def debug_operations(self, nid, output_vars):
        return [
            ast.Expr(
                value=ast.Call(
                    func=ast.Name(id="save_debug_value", ctx=ast.Load()),
                    args=[
                        ast.Name(id=output_var, ctx=ast.Load()),
                        ast.Name(id="debugFolder", ctx=ast.Load()),
                        ast.Constant(value=f"{nid}_{port}"),
                    ],
                    keywords=[],
                )
            )
            for port, output_var in output_vars.items()
        ]

    def _compile(self, debug=False):
        self.activity(f"Generating AST for {len(self.graph.graph)} nodes" + (" (debug enabled)" if debug else ""), phase="Compiler")
        imports = []
        operations = []

        for nid in self.graph.graph:
            node = self.graph.nodes[nid]
            operation = getattr(node, "OPERATION", None)

            if not isinstance(operation, FireForgeOperation):
                raise CompilationError(
                    f"Node '{nid}' ({node.NAME}) does not define a valid OPERATION"
                )

            input_vars = self.get_input_vars(nid)
            output_vars = self.get_output_vars(nid)

            try:
                compiled = node.compile(input_vars, output_vars)
            except ValueError as error:
                raise CompilationError(
                    f"Could not compile node '{nid}' ({node.NAME}): {error}"
                ) from error

            imports.extend(compiled.imports)
            operations.extend(compiled.operation)

            if debug:
                operations.extend(self.debug_operations(nid, output_vars))

        return imports + operations

    @state_manager
    def compile(self, debug=False, verbose=False):
        self.debug = debug
        self.verbose = verbose
        
        logger.clear(verbose, constants.COMPILATION_LOG)

        self.validate_graph()
        compiled = self._compile(debug=debug)
        self.setup_dir()
        self.write_pipeline(compiled)
        self.activity("Compilation successful")
