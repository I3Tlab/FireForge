import pytest

from fireforge.filesystem.load import load_nodes
from fireforge.nodelib.registry import REGISTRY


pytestmark = pytest.mark.core


@pytest.mark.parametrize("name", ["missing", "NAME", "compile", "set_param", "__dict__"])
def test_unknown_parameters_cannot_overwrite_node_attributes(name):
    node = REGISTRY["crop"]()
    original = node.get_params()
    with pytest.raises(ValueError, match="Unknown parameter"):
        node.set_param(name, "invalid")
    assert node.get_params() == original
    assert node.NAME == "crop"
    assert callable(node.compile)


def test_load_rejects_undeclared_parameters():
    with pytest.raises(ValueError, match="Unknown parameter"):
        load_nodes({"node": {"type": "crop", "params": {"NAME": "changed"}}})


def test_batch_parameters_reject_unknown_names_before_any_updates():
    node = REGISTRY["crop"]()
    original = node.get_params()
    with pytest.raises(ValueError, match="Unknown parameter"):
        node.set_params(width=37, missing=1)
    assert node.get_params() == original


def test_batch_parameters_use_setter_on_shared_worker():
    import threading
    from fireforge.state import state_manager

    node = REGISTRY["crop"]()
    calls = []
    setter = node.set_param

    def tracked(name, value):
        calls.append((name, threading.get_ident()))
        setter(name, value)

    node.set_param = tracked
    node.set_params(width=37, height=49)
    assert node.get_params() == {"width": 37, "height": 49}
    worker = state_manager(threading.get_ident)()
    assert calls == [("width", worker), ("height", worker)]
    assert worker != threading.get_ident()


def test_compilation_receives_only_declared_parameters():
    from unittest.mock import Mock

    node = REGISTRY["crop"]()
    node.set_param("width", 37)
    node.runtime_cache = object()
    node.OPERATION = Mock()
    node.compile({"array": "source"}, {"array": "target"})
    assert node.OPERATION.compile.call_args.args[2] == {"width": 37, "height": 512}
