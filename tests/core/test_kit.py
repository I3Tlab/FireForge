import importlib
import io
import sys

import pytest

import fireforgekit as kit
from fireforge.manifest.api import get_manifest
from fireforge.manifest.load import load_manifest
from fireforgekit import _engines
from fireforgekit.shell import FireForgeKitShell


pytestmark = pytest.mark.core


@pytest.fixture(autouse=True)
def engine_imports():
    previous_meta_path = list(sys.meta_path)
    modules = set(sys.modules)
    _engines.install_engine_finder()
    yield
    sys.meta_path[:] = previous_meta_path
    for name in list(sys.modules):
        if name.startswith("fireforgekit.engines.") and name not in modules:
            module = sys.modules.pop(name)
            parent, _, attribute = name.rpartition(".")
            if parent in sys.modules and getattr(sys.modules[parent], attribute, None) is module:
                delattr(sys.modules[parent], attribute)


@pytest.fixture
def custom_node(tmp_path):
    path = tmp_path / "kit_node.py"
    path.write_text("from fireforgekit import Node\nclass KitNode(Node):\n    NAME = 'kit_test_node'\n")
    return path


def test_custom_node_module_registration_and_unload(custom_node):
    assert kit.load_node_module(custom_node, "Test Nodes") == ("kit_test_node",)
    manifest = get_manifest()
    assert "kit_test_node" in manifest["registered_nodes"]
    assert manifest["pallete_positions"]["Test Nodes"] == ["kit_test_node"]
    registry, palette = {}, {}
    load_manifest(registry=registry, pallete=palette)
    assert registry["kit_test_node"]().NAME == "kit_test_node"
    assert palette["Test Nodes"] == [{"label": "KitNode", "u": "kit_test_node"}]
    kit.define_pallete_location("kit_test_node", "Other")
    assert kit.unload_node_module("kit_test_node") is True
    assert "kit_test_node" not in get_manifest()["registered_nodes"]
    assert all("kit_test_node" not in names for names in get_manifest()["pallete_positions"].values())
    assert load_manifest(registry={}, pallete={}) == {}
    assert kit.unload_node_module("kit_test_node") is False


@pytest.mark.parametrize("name", ["", "for", "_private", "1bad", "bad-name", "a.b", None, 1])
def test_invalid_engine_names(name):
    with pytest.raises(ValueError, match="Python identifier"):
        _engines.validate_engine_name(name)


def test_engine_registration_is_lazy_and_imports_when_requested(tmp_path):
    path = tmp_path / "engine.py"
    path.write_text("def double(value):\n    return value * 2\n")
    qualified = kit.load_engine_module(path, "test_double")
    assert qualified == "fireforgekit.engines.test_double"
    assert qualified not in sys.modules
    module = importlib.import_module(qualified)
    assert module.double(7) == 14
    assert kit.unload_engine_module("test_double") is True
    assert qualified not in sys.modules
    assert "test_double" not in kit.list_engines()
    with pytest.raises(ModuleNotFoundError, match="not registered"):
        importlib.import_module(qualified)
    assert kit.unload_engine_module("test_double") is False


def test_engine_registration_does_not_execute_source(tmp_path):
    path = tmp_path / "broken_engine.py"
    path.write_text("raise RuntimeError('execute only on import')\n")
    qualified = kit.load_engine_module(path, "test_lazy")
    assert "test_lazy" in kit.list_engines()
    with pytest.raises(RuntimeError, match="execute only on import"):
        importlib.import_module(qualified)
    assert qualified not in sys.modules


def test_engine_registration_is_idempotent_and_rejects_conflicting_source(tmp_path):
    first, second = tmp_path / "first.py", tmp_path / "second.py"
    first.write_text("value = 1")
    second.write_text("value = 2")
    kit.load_engine_module(first, "test_conflict")
    kit.load_engine_module(first, "test_conflict")
    with pytest.raises(ValueError, match="already registered"):
        kit.load_engine_module(second, "test_conflict")
    assert kit.list_engines() == {"test_conflict": str(first.resolve())}


@pytest.mark.parametrize("namespace_package", [False, True])
def test_package_engines_support_relative_imports_and_unload_children(tmp_path, namespace_package):
    package = tmp_path / "package"
    package.mkdir()
    if not namespace_package:
        (package / "__init__.py").write_text("from .child import value\n")
    (package / "child.py").write_text("value = 42\n")
    qualified = kit.load_engine_module(package, "test_package")
    module = importlib.import_module(qualified + ".child")
    assert module.value == 42
    kit.unload_engine_module("test_package")
    assert not any(name == qualified or name.startswith(qualified + ".") for name in sys.modules)


def test_missing_and_invalid_engine_source(tmp_path):
    with pytest.raises(FileNotFoundError):
        kit.load_engine_module(tmp_path / "missing.py", "test_missing")
    path = tmp_path / "invalid.txt"
    path.write_text("text")
    with pytest.raises(ValueError, match=".py file or directory"):
        kit.load_engine_module(path, "test_invalid")


def test_import_of_unregistered_engine_has_actionable_error():
    importlib.import_module("fireforgekit.engines")
    with pytest.raises(ModuleNotFoundError, match="not registered"):
        importlib.import_module("fireforgekit.engines.test_unregistered")


def test_engine_finder_installation_is_idempotent():
    _engines.install_engine_finder()
    _engines.install_engine_finder()
    assert sum(isinstance(finder, _engines.EngineFinder) for finder in sys.meta_path) == 1


@pytest.mark.parametrize("argument, expected", [
    ('"C:\\path with spaces\\node.py" "Test Nodes"', ["C:\\path with spaces\\node.py", "Test Nodes"]),
    ("node-module path.py Custom", ["node-module", "path.py", "Custom"]),
    ("", []), ("path#name.py", ["path#name.py"]),
])
def test_shell_argument_splitting(argument, expected):
    assert FireForgeKitShell._split_args(argument) == expected


def test_shell_runs_noninteractive_load_unload_commands(custom_node):
    output = io.StringIO()
    shell = FireForgeKitShell(stdout=output)
    result = shell.run_commands(["# comment", "", f'load node "{custom_node}" "Test Nodes"', "unload node kit_test_node"])
    assert result == 0
    assert "Registered kit_test_node" in output.getvalue()
    assert "Unloaded 'kit_test_node'" in output.getvalue()


def test_shell_loads_lists_and_unloads_engine(tmp_path):
    path = tmp_path / "shell engine.py"
    path.write_text("def double(value):\n    return value * 2\n")
    output = io.StringIO()
    shell = FireForgeKitShell(stdout=output)
    assert shell.run_commands([f'load engine "{path}" test_shell', "list engines"]) == 0
    assert kit.list_engines() == {"test_shell": str(path.resolve())}
    assert "test_shell:" in output.getvalue()
    module = importlib.import_module("fireforgekit.engines.test_shell")
    assert module.double(4) == 8
    assert shell.run_commands(["unload engine test_shell"]) == 0
    assert kit.list_engines() == {}
    assert "fireforgekit.engines.test_shell" not in sys.modules


@pytest.mark.parametrize("command", ["load", "unload", "list wrong", "unknown", "load engine missing", "unload engine"])
def test_shell_invalid_commands_return_failure(command):
    output = io.StringIO()
    assert FireForgeKitShell(stdout=output).run_commands([command]) == 1
    assert "ffkit:" in output.getvalue()


@pytest.mark.parametrize("options, uid", [([], "master"), (["--user", "alice"], "alice")])
def test_commands_change_the_selected_accounts_manifest(tmp_path, monkeypatch, capsys, options, uid):
    from fireforge import constants
    from fireforgekit.__main__ import main

    for name in ("master", "alice"):
        (tmp_path / "usr" / name).mkdir(parents=True)
    monkeypatch.setattr(constants, "USER_BASE", str(tmp_path / "usr"))
    monkeypatch.setattr(constants, "USR", str(tmp_path / "usr"))
    engine = tmp_path / "gain_engine.py"
    engine.write_text("def apply_gain(img, gain):\n    return img * gain\n")
    assert main([*options, "load", "engine", str(engine), "gain_demo"]) == 0
    assert [path.parents[1].name for path in tmp_path.rglob("manifest.ffm")
            if "gain_demo" in path.read_text()] == [uid]


def test_unknown_account_is_rejected(capsys):
    from fireforgekit.__main__ import main

    with pytest.raises(SystemExit):
        main(["--user", "../nobody", "list", "nodes"])
    assert "No account folder" in capsys.readouterr().err
