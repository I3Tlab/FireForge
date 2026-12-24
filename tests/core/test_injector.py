import ast

import pytest

from fireforge.graph.compiler.injector import ASTInjector, InjectionError, Injector


pytestmark = pytest.mark.core


@pytest.mark.parametrize("form", ["source", "module", "statement", "list", "generator"])
def test_injection_accepts_supported_ast_forms(tmp_path, form):
    source = "result = 42"
    statement = ast.parse(source).body[0]
    forms = {"source": source, "module": ast.parse(source), "statement": statement,
             "list": [statement], "generator": iter([statement])}
    path = tmp_path / "template.py"
    path.write_text("INJECTION_MARKER\n")
    Injector(path, {"INJECTION_MARKER": forms[form]}).inject()
    namespace = {}
    exec(compile(path.read_text(), str(path), "exec"), namespace)
    assert namespace["result"] == 42


def test_source_file_injection(tmp_path):
    template = tmp_path / "template.py"
    source = tmp_path / "source.py"
    template.write_text("INJECTION_MARKER\n")
    source.write_text("result = 11\n")
    Injector(template, source).inject()
    assert ast.literal_eval(ast.parse(template.read_text()).body[0].value) == 11


def test_injection_inside_function_and_named_replacements(tmp_path):
    path = tmp_path / "template.py"
    path.write_text("class CLASS_NAME:\n    NAME = NODE_NAME\n    def run(self):\n        MARKER\n")
    Injector(path, {"MARKER": "return 17"},
             replacements={"CLASS_NAME": "Example", "NODE_NAME": "example"}).inject()
    namespace = {}
    exec(path.read_text(), namespace)
    assert namespace["Example"].NAME == "example"
    assert namespace["Example"]().run() == 17


def test_multiple_markers_preserve_statement_order(tmp_path):
    path = tmp_path / "template.py"
    path.write_text("FIRST\nSECOND\n")
    Injector(path, {"FIRST": "values = [1]", "SECOND": "values.append(2)"}).inject()
    namespace = {}
    exec(path.read_text(), namespace)
    assert namespace["values"] == [1, 2]


def test_missing_marker_does_not_overwrite_template(tmp_path):
    path = tmp_path / "template.py"
    original = "value = 1\n"
    path.write_text(original)
    with pytest.raises(InjectionError, match="MISSING"):
        Injector(path, {"MISSING": "value = 2"}).inject()
    assert path.read_text() == original


def test_marker_in_string_is_not_an_injection_site(tmp_path):
    path = tmp_path / "template.py"
    path.write_text("value = 'MARKER'\n")
    with pytest.raises(InjectionError, match="not found"):
        Injector(path, {"MARKER": "value = 2"}).inject()


def test_empty_injection_removes_marker(tmp_path):
    path = tmp_path / "template.py"
    path.write_text("value = 1\nMARKER\n")
    Injector(path, {"MARKER": []}).inject()
    assert len(ast.parse(path.read_text()).body) == 1


@pytest.mark.parametrize("value", [None, 5, object()])
def test_invalid_injection_type(value):
    with pytest.raises(InjectionError, match="Python source or AST statements"):
        ASTInjector({"MARKER": value})
