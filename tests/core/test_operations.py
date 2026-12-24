import ast

import pytest

from fireforge.graph.compiler.operation import (
    Connected, Discard, FireForgeOperation, Global, Input, Literal,
    OperationError, Output, Param,
)


pytestmark = pytest.mark.core


def operation(**overrides):
    options = dict(spec="builtins:abs", args=(Input("value"),),
                   kwargs={}, targets=(Output("result"),))
    options.update(overrides)
    return FireForgeOperation(**options)


def execute(op, inputs=None, outputs=None, params=None, namespace=None):
    compiled = op.compile(inputs or {}, outputs or {}, params)
    module = ast.Module(body=compiled.imports + compiled.operation, type_ignores=[])
    namespace = {} if namespace is None else namespace
    exec(compile(ast.fix_missing_locations(module), "<test operation>", "exec"), namespace)
    return namespace


@pytest.mark.parametrize("spec", ["abs", ":abs", "builtins:", "a..b:f",
                                       "a-b:f", "class:f", "a:for", "a:b.c",
                                       "a:f()", "a:b;c", "a:1bad"])
def test_invalid_specs_are_rejected(spec):
    with pytest.raises(OperationError):
        operation(spec=spec)


def test_kit_abbreviation_is_expanded():
    assert operation(spec="($kit).example:run").module == "fireforgekit.engines.example"


@pytest.mark.parametrize("field, value", [
    ("args", "x"), ("args", Input("x")), ("args", None),
    ("targets", Output("x")), ("targets", "x"),
    ("kwargs", []), ("kwargs", None),
    ("log_before", 1), ("log_after", False),
    ("args", (3,)), ("kwargs", {"x": 3}),
    ("kwargs", {"not-valid": Literal(1)}),
    ("kwargs", {"for": Literal(1)}), ("kwargs", {1: Literal(1)}),
    ("targets", (Input("x"),)),
])
def test_invalid_bindings_are_rejected(field, value):
    with pytest.raises(OperationError):
        operation(**{field: value})


@pytest.mark.parametrize("value", [None, True, 7, -3.5, 2 + 4j, b"data",
                                        "quotes ' \" and newline\n", [], (), {},
                                        [1, (2, None)], {"nested": [True, 3]}])
def test_literal_round_trip(value):
    expression = ast.Expression(body=FireForgeOperation.literal(value))
    actual = eval(compile(ast.fix_missing_locations(expression), "<literal>", "eval"))
    assert actual == value
    assert type(actual) is type(value)


@pytest.mark.parametrize("value", [{1, 2}, object(), lambda: None])
def test_unsupported_literals(value):
    with pytest.raises(OperationError, match="Unsupported literal"):
        FireForgeOperation.literal(value)


@pytest.mark.parametrize("name", ["", "1abc", "a.b", "a-b", "for", None, 42,
                                       "x; print('injection')"])
def test_generated_identifiers_reject_invalid_names(name):
    with pytest.raises(OperationError, match="Invalid generated variable"):
        operation().compile({"value": name}, {"result": "result"})


def test_required_input_is_executed():
    namespace = execute(operation(), {"value": "source"}, {"result": "result"},
                        namespace={"source": -7})
    assert namespace["result"] == 7


def test_missing_required_input_is_reported():
    with pytest.raises(OperationError, match="Missing operation input port"):
        operation().compile({}, {"result": "result"})


def test_optional_input_default_and_connected_override():
    op = operation(args=(Input("value", default=-5),))
    assert execute(op, outputs={"result": "r"})["r"] == 5
    assert execute(op, {"value": "v"}, {"result": "r"}, namespace={"v": -9})["r"] == 9


def test_required_binding_takes_precedence_over_optional_binding():
    op = operation(args=(Input("x", default=0), Input("x"), Input("y", default=None)))
    assert op.optional_inputs == {"y"}


def test_parameter_converter_runs_before_literal_generation():
    op = operation(args=(Param("value", converter=int),))
    assert execute(op, outputs={"result": "r"}, params={"value": "-4"})["r"] == 4


def test_missing_parameter_is_reported():
    with pytest.raises(OperationError, match="Missing operation parameter"):
        operation(args=(Param("value"),)).compile({}, {"result": "r"})


@pytest.mark.parametrize("connected", [False, True])
def test_connected_binding_reflects_wiring(connected):
    op = operation(spec="builtins:bool", args=(Connected("value"),))
    result = execute(op, {"value": "v"} if connected else {}, {"result": "r"})
    assert result["r"] is connected


def test_global_input_and_output():
    op = operation(args=(Global("source"),), targets=(Global("data"),))
    assert execute(op, namespace={"source": -3})["data"] == 3


def test_multiple_targets_and_discard():
    op = operation(spec="builtins:divmod", args=(Literal(17), Literal(5)),
                   targets=(Output("quotient"), Discard()))
    result = execute(op, outputs={"quotient": "q"})
    assert result["q"] == 3


def test_no_targets_emits_side_effect_call(capsys):
    execute(operation(spec="builtins:print", args=(Literal("hello"),), targets=()))
    assert capsys.readouterr().out == "hello\n"


def test_missing_output_binding():
    with pytest.raises(OperationError, match="Invalid operation target"):
        operation().compile({"value": "v"}, {})


def test_keyword_bindings_and_logs(caplog):
    op = operation(spec="builtins:round", args=(Literal(1.234),),
                   kwargs={"ndigits": Literal(2)}, log_before="before", log_after="after")
    with caplog.at_level("DEBUG"):
        result = execute(op, outputs={"result": "r"})
    assert result["r"] == 1.23
    assert [record.message for record in caplog.records] == ["before", "after"]


def test_compilation_treats_parameter_source_as_data(tmp_path):
    sentinel = tmp_path / "should_not_exist"
    payload = f"__import__('pathlib').Path({str(sentinel)!r}).touch()"
    op = operation(spec="builtins:str", args=(Param("text"),))
    assert execute(op, outputs={"result": "r"}, params={"text": payload})["r"] == payload
    assert not sentinel.exists()
