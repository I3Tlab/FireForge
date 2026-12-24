import ast
import importlib
import inspect

import pytest

from fireforge.graph.compiler.operation import FireForgeOperation, Input, Output, Param
from fireforge.nodelib.node import Node
from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import PortMap
from fireforge.nodelib.registry import REGISTRY


pytestmark = pytest.mark.nodes


@pytest.mark.parametrize("kind", sorted(REGISTRY))
def test_builtin_node_contract_and_compilation(kind):
    node = REGISTRY[kind]()
    assert isinstance(node, Node)
    assert node.NAME == kind
    assert isinstance(node.INPUTS, PortMap)
    assert isinstance(node.OUTPUTS, PortMap)
    assert isinstance(node.PARAMS, ParamMap)
    assert isinstance(node.OPERATION, FireForgeOperation)
    assert set(vars(node)) == set(node.PARAMS)
    for name, field in node.PARAMS.items():
        assert getattr(node, name) == field.default
        if field.options is not None:
            assert field.default in field.options
    inputs = {name: f"source_{index}" for index, name in enumerate(node.INPUTS)}
    outputs = {name: f"result_{index}" for index, name in enumerate(node.OUTPUTS)}
    compiled = node.compile(inputs, outputs)
    tree = ast.fix_missing_locations(ast.Module(body=compiled.imports + compiled.operation, type_ignores=[]))
    compile(tree, f"<node {kind}>", "exec")

    op = node.OPERATION
    for binding in (*op.args, *op.kwargs.values()):
        if isinstance(binding, Input):
            assert binding.name in node.INPUTS
        if isinstance(binding, Param):
            assert binding.name in node.PARAMS
    for binding in op.targets:
        if isinstance(binding, Output):
            assert binding.name in node.OUTPUTS
    function = getattr(importlib.import_module(op.module), op.function)
    inspect.signature(function).bind(*[None for _ in op.args], **{name: None for name in op.kwargs})
