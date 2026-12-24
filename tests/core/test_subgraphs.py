import ast
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from fireforge.nodelib.port.registry import IMAGE, KSPACE
from fireforge.graph.graph import Graph
from fireforge.nodelib.registry import REGISTRY
from fireforge.state import state
from fireforge.subgraph.compiler import SubGraphCompilationError, SubGraphCompiler
from fireforge.subgraph import update


pytestmark = pytest.mark.core


def test_compile_register_and_execute_subgraph(subgraph, ff, complex_array):
    state.set_project_name("test_reconstruction")
    compiler = SubGraphCompiler(subgraph)
    compiler.compile("TestReconstruction", color=(10, 20, 30), verbose=True)
    assert set(compiler.input_ports) == {"kspace"}
    assert set(compiler.output_ports) == {"img"}
    assert REGISTRY["test_reconstruction"].COLOR == (10, 20, 30)
    assert REGISTRY["test_reconstruction"].SUBGRAPH is True
    data = complex_array((2, 3, 7, 8))
    operation = REGISTRY['test_reconstruction'].OPERATION.compile({'kspace': 'data'}, {'img': 'result'})
    code = ast.Module(body=operation.imports + operation.operation, type_ignores=[])
    namespace = {'data': data}
    exec(compile(ast.fix_missing_locations(code), '<generated operation>', 'exec'), namespace)
    result = namespace['result']
    expected = np.fft.fftshift(np.fft.ifft2(
        np.fft.ifftshift(data, axes=(-2, -1)), norm="ortho"), axes=(-2, -1))
    np.testing.assert_allclose(result, np.sqrt(np.sum(np.abs(expected) ** 2, axis=0)),
                               rtol=2e-6, atol=2e-6)
    assert Path(compiler.nodefile).parent == ff.tmp / "subgraphs" / "compiled"

    outer = Graph(is_subgraph=True)
    for nid, kind in (('inp', 'input_subgraph'), ('nested', 'test_reconstruction'), ('out', 'output_subgraph')):
        outer.add(nid, kind)
    outer.connect('inp', 'node', 'nested', 'kspace')
    outer.connect('nested', 'img', 'out', 'node')
    state.set_project_name('outer_subgraph')
    SubGraphCompiler(outer).compile('OuterSubgraph')
    operation = REGISTRY['outer_subgraph'].OPERATION.compile({'kspace': 'data'}, {'img': 'result'})
    code = ast.Module(body=operation.imports + operation.operation, type_ignores=[])
    namespace = {'data': data}
    exec(compile(ast.fix_missing_locations(code), '<nested operation>', 'exec'), namespace)
    np.testing.assert_allclose(namespace['result'], result, rtol=2e-6, atol=2e-6)


def test_existing_engine_imports_select_only_the_current_user(tmp_path):
    script = """
import importlib
import sys
from fireforge.usr.subgraphs.engines.outer import run_outer

assert run_outer() == sys.argv[1]
try:
    importlib.import_module('fireforge.usr.subgraphs.engines.' + sys.argv[2])
except ModuleNotFoundError:
    pass
else:
    raise AssertionError('Imported another user engine')
"""
    for uid in ('bob', 'alice'):
        directory = tmp_path / uid / 'subgraphs' / 'engines'
        directory.mkdir(parents=True)
        (directory / 'same.py').write_text(f'def run_same():\n    return {uid!r}\n', encoding='utf-8')
        (directory / f'{uid}_only.py').write_text('', encoding='utf-8')
        (directory / 'outer.py').write_text(
            'from fireforge.usr.subgraphs.engines.same import run_same\n'
            'def run_outer():\n    return run_same()\n', encoding='utf-8')
    for uid, other in (('bob', 'alice'), ('alice', 'bob')):
        env = os.environ.copy()
        env['FIREFORGE_USER_ROOT'] = str(tmp_path / uid)
        subprocess.run([sys.executable, '-c', script, uid, f'{other}_only'],
                       env=env, check=True, capture_output=True, text=True, timeout=20)


def test_recompiling_subgraph_preserves_existing_color(subgraph):
    state.set_project_name("colored")
    SubGraphCompiler(subgraph).compile("Colored", color=[1, 2, 3])
    SubGraphCompiler(subgraph).compile("Colored")
    assert REGISTRY["colored"].COLOR == (1, 2, 3)


@pytest.mark.parametrize("color", [(1, 2), (1, 2, 3, 4), (-1, 2, 3), (256, 2, 3),
                                        (True, 2, 3), (1.5, 2, 3), "red", {1, 2, 3}])
def test_invalid_colors_fail_before_writing(subgraph, ff, color):
    state.set_project_name("invalid_color")
    with pytest.raises(SubGraphCompilationError, match="three RGB integers"):
        SubGraphCompiler(subgraph).compile("InvalidColor", color=color)
    assert list((ff.tmp / "subgraphs" / "compiled").iterdir()) == []


@pytest.mark.parametrize("filename", ["../escape.py", "folder/example.py", "wrong.txt",
                                           "not-valid.py", "1invalid.py", "for.py", "crop.py"])
def test_invalid_output_names(subgraph, filename):
    state.set_project_name("valid")
    compiler = SubGraphCompiler(subgraph, output_file=filename)
    with pytest.raises(SubGraphCompilationError):
        compiler.compile("Example")


@pytest.mark.parametrize("class_name", ["", "1Bad", "not-valid", "for", "A.B"])
def test_invalid_class_names(subgraph, class_name):
    state.set_project_name("valid")
    with pytest.raises(SubGraphCompilationError, match="Invalid subgraph class"):
        SubGraphCompiler(subgraph).compile(class_name)


@pytest.mark.parametrize("name", [None, "base", "BASE"])
def test_invalid_project_names(subgraph, name):
    state.set_project_name(name)
    with pytest.raises(SubGraphCompilationError):
        SubGraphCompiler(subgraph).compile("Example")


def test_port_registration_deduplicates_and_rejects_conflicts(subgraph):
    compiler = SubGraphCompiler(subgraph)
    compiler.register_input("value", KSPACE)
    compiler.register_input("value", KSPACE)
    assert len(compiler.input_ports) == 1
    with pytest.raises(SubGraphCompilationError, match="conflicting types"):
        compiler.register_input("value", IMAGE)
    compiler.register_output("value", IMAGE, "first")
    compiler.register_output("value", IMAGE, "first")
    with pytest.raises(SubGraphCompilationError, match="connected more than once"):
        compiler.register_output("value", IMAGE, "second")
    with pytest.raises(SubGraphCompilationError, match="connected more than once"):
        compiler.register_output("value", KSPACE, "first")


def test_collector_generates_multiple_return_values(subgraph, load_pipeline, complex_array):
    state.set_project_name("multi_output")
    subgraph.connect("ifft", "coil_img", "out", "node")
    compiler = SubGraphCompiler(subgraph)
    compiler.compile("MultiOutput")
    engine = load_pipeline(compiler.enginefile)
    values = engine.run_multi_output(complex_array((2, 1, 6, 8)))
    assert isinstance(values, tuple)
    assert len(values) == 2
    by_name = dict(zip(compiler.output_ports, values))
    np.testing.assert_allclose(by_name["img"], np.linalg.norm(by_name["coil_img"], axis=0), rtol=1e-6)


def test_discovery_is_recursive_sorted_and_ignores_temporary_wrapper(ff):
    root = ff.tmp / "subgraphs" / "compiled"
    (root / "nested").mkdir()
    for name in ("b.py", "a.py", "nested/c.py", "compiled_subgraph_tmp.py", "ignore.txt"):
        (root / name).write_text("")
    assert update.discover_modules() == sorted([root / "a.py", root / "b.py", root / "nested/c.py"])


def test_registry_refresh_is_idempotent_and_removes_deleted_subgraphs(subgraph, ff):
    from fireforge.nodelib.palette import SG_PALLETE

    state.set_project_name("refresh_test")
    compiler = SubGraphCompiler(subgraph)
    compiler.compile("RefreshTest")
    update.update_registry()
    update.update_registry()
    entries = [entry for entry in SG_PALLETE["SubGraphs"] if entry["u"] == "refresh_test"]
    assert entries == [{"label": "RefreshTest", "u": "refresh_test"}]
    Path(compiler.nodefile).unlink()
    update.update_registry()
    assert "refresh_test" not in REGISTRY
    assert "crop" in REGISTRY
    assert not any(entry["u"] == "refresh_test" for entry in SG_PALLETE["SubGraphs"])
