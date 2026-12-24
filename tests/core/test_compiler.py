import ast
from pathlib import Path

import pytest

from fireforge.graph.compiler.compiler import CompilationError, GraphCompiler
from fireforge.graph.compiler.injector import InjectionError
from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param
from fireforge.graph.compiler.validator import ValidationError
from fireforge.state import state


pytestmark = pytest.mark.core


def test_setup_requires_project_name(recon):
    with pytest.raises(CompilationError, match="No project name"):
        GraphCompiler(recon).setup_dir()


def test_explicit_output_filename(recon, ff):
    state.set_project_name("project")
    compiler = GraphCompiler(recon, output_file="custom.py")
    compiler.compile(verbose=True)
    assert Path(compiler.output_path).name == "custom.py"
    assert "[Compiler] Generated" in (ff.tmp / "logs" / "compilation_log.log").read_text()


def test_invalid_graph_produces_no_output(recon, ff):
    state.set_project_name("invalid")
    recon.add("orphan", "magnitude")
    with pytest.raises(ValidationError, match="Orphaned"):
        GraphCompiler(recon).compile()
    assert list((ff.tmp / "compiled").iterdir()) == []


def test_missing_operation_is_reported_with_node_context(recon):
    recon.generate_graph()
    recon.nodes["rss"].OPERATION = None
    with pytest.raises(CompilationError, match="rss.*does not define a valid OPERATION"):
        GraphCompiler(recon)._compile()


def test_operation_error_is_wrapped_with_node_context(recon):
    recon.generate_graph()
    recon.nodes["rss"].OPERATION = FireForgeOperation(
        spec="builtins:abs", args=(Input("coil_img"), Param("missing")),
        kwargs={}, targets=(Output("img"),))
    with pytest.raises(CompilationError, match="Could not compile node 'rss'") as error:
        GraphCompiler(recon)._compile()
    assert isinstance(error.value.__cause__, ValueError)


@pytest.mark.parametrize("source, error, message", [
    ("FIREFORGE = True\n", InjectionError, "not found"),
    (None, FileNotFoundError, None),
])
def test_failed_template_preserves_existing_pipeline_and_removes_temp(recon, ff, source, error, message):
    state.set_project_name("stable")
    compiler = GraphCompiler(recon)
    compiler.compile()
    path = Path(compiler.output_path)
    original = path.read_bytes()
    template = ff.tmp / "broken_template.py"
    if source is not None:
        template.write_text(source)
    compiler.template_path = str(template)
    with pytest.raises(error, match=message):
        compiler.write_pipeline(ast.parse("value = 1").body)
    assert path.read_bytes() == original
    assert list(path.parent.glob("*.tmp")) == []
