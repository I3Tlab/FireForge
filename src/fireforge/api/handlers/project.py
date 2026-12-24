from pathlib import Path

from fireforge import constants
from fireforge.filesystem.load import open_project
from fireforge.filesystem.save import save_graph
from fireforge.filesystem.manager import Manager
from fireforge.graph.graph import Graph
from fireforge.state import state, state_manager
from fireforge.api.handlers.graph import read as read_graph
from fireforge.api.handlers.file import resolve
from fireforge.api.registry import syscall
from fireforge.graph.compiler.compiler import GraphCompiler
from fireforge.graph.compiler.validator import GraphValidator
from fireforge.subgraph.compiler import SubGraphCompiler


def get_project_manager(is_subgraph):
    return Manager(constants.SAVE_SUBGRAPH_PATH if is_subgraph else constants.SAVE_PATH,
                   ".ffsg" if is_subgraph else ".ffg")


def validate_project_name(name, is_subgraph):
    suffix = ".ffsg" if is_subgraph else ".ffg"
    if not isinstance(name, str):
        raise ValueError("Expected a project name.")
    name = name.removesuffix(suffix)
    if not name.strip() or name in (".", "..") or any(c in name for c in "/\\:"):
        raise ValueError("Expected a project name, not a path.")
    return name


@syscall("project.new")
@state_manager
def new(name=None, is_subgraph=False):
    if name is not None:
        name = validate_project_name(name, is_subgraph)
    state_manager.set_project(Graph(is_subgraph=is_subgraph), name)
    return read_graph()


@syscall("project.open")
@state_manager
def open(root, path):
    if root not in ("graphs", "subgraphs"):
        raise ValueError("Projects must be opened from graphs or subgraphs.")
    path = resolve(root, path)
    open_project(path)
    return read_graph()


@syscall("project.save")
@state_manager
def save(name=None):
    name = validate_project_name(state.project_name if name is None else name, state.graph.is_subgraph)
    previous = state.project_name
    previous_path = state.project_path
    state.set_project_name(name)
    try:
        save_graph(state.graph, state.node_pos, name)
    except BaseException:
        state.set_project_name(previous)
        state.project_path = previous_path
        raise
    return {"name": name, "path": state.project_path}


@syscall("project.configure")
@state_manager
def configure(is_subgraph=None, name=None):
    mode = state.graph.is_subgraph if is_subgraph is None else bool(is_subgraph)
    if name is not None:
        name = validate_project_name(name, mode)
    if is_subgraph is not None:
        state_manager.set_subgraph_mode(mode)
    if name is not None:
        state.set_project_name(name)
    return read_graph()


@syscall("project.validate")
@state_manager
def validate(verbose=False):
    GraphValidator(state.graph, stdout=print).validate(verbose=verbose)
    return {"valid": True}


@syscall("project.compile")
@state_manager
def compile_project(output=None, template=constants.DEFAULT_TEMPLATE, class_name=None, debug=False, color=None, verbose=False):
    if isinstance(debug, str):
        resolve('captures', debug)
    output_path = output or f'{state.project_name}.py'
    resolve('subgraph_modules' if state.graph.is_subgraph else 'modules', output_path)
    if state.graph.is_subgraph:
        Manager(constants.SUGBRAPH_ENGINE_OUTPUT_DIR, None).path(output_path)
    if not state.graph.is_subgraph:
        if Path(template).is_absolute():
            raise ValueError('Expected a relative template path.')
        Manager(constants.TEMPLATE_PATH, None).path(template)
    if state.graph.is_subgraph:
        if debug:
            raise ValueError("Subgraph compilation does not support debug captures.")
        if not class_name:
            raise ValueError("Expected a class_name for subgraph compilation.")
        compiler = SubGraphCompiler(state.graph, output_file=output, stdout=print)
        compiler.compile(class_name, verbose=verbose, color=color)
        return {"node_path": str(Path(compiler.nodefile).resolve()),
                "engine_path": str(Path(compiler.enginefile).resolve())}
    if class_name is not None or color is not None:
        raise ValueError("class_name and color apply only to subgraph projects.")
    compiler = GraphCompiler(state.graph, output_file=output, template_file=template, stdout=print)
    compiler.compile(debug=debug, verbose=verbose)
    return {"path": str(Path(compiler.output_path).resolve())}
