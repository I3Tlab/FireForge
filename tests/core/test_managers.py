import os
from pathlib import Path

import pytest

from fireforge.filesystem.manager import Manager
from fireforge.filesystem.managers.graph_manager import GraphManager
from fireforge.filesystem.managers.subgraph_manager import SubgraphManager
from fireforge.filesystem.managers.template_manager import TemplateManager
from fireforge.filesystem.managers.modules.module_manager import ModuleManager
from fireforge.filesystem.managers.modules.subgraph_module_manager import SubgraphModuleManager


pytestmark = pytest.mark.core


@pytest.mark.parametrize("manager_class, suffix", [
    (GraphManager, ".ffg"), (SubgraphManager, ".ffsg"),
    (TemplateManager, ".py"), (ModuleManager, ".py"),
    (SubgraphModuleManager, ".py"),
])
def test_manager_paths(manager_class, suffix, tmp_path):
    manager = manager_class(str(tmp_path))
    assert Path(manager.path("nested/example")) == tmp_path / "nested" / f"example{suffix}"


@pytest.mark.parametrize("name", [
    "../escape",
    "nested/../../escape",
    pytest.param("..\\escape", marks=pytest.mark.skipif(
        os.name != "nt", reason="Backslash path traversal requires Windows")),
])
def test_managers_reject_path_traversal(tmp_path, name):
    with pytest.raises(ValueError, match="escapes managed root"):
        Manager(str(tmp_path), ".ffg").path(name)


def test_managers_reject_absolute_outside_path(tmp_path):
    with pytest.raises(ValueError, match="escapes managed root"):
        Manager(str(tmp_path), ".ffg").path(str(tmp_path.parent / "outside"))


def test_listing_is_recursive_sorted_and_filtered(tmp_path):
    directory = tmp_path / "files"
    (directory / "nested").mkdir(parents=True)
    for name in ("z.ffg", "a.ffg", "other.py", "nested/b.ffg"):
        (directory / name).write_text("data")
    assert Manager(str(directory), ".ffg").get_files() == sorted(
        ["a.ffg", "z.ffg", str(Path("nested/b.ffg"))])
    assert Manager(str(directory), None).get_files() == sorted(
        ["a.ffg", "z.ffg", "other.py", str(Path("nested/b.ffg"))])


def test_listing_condition_receives_full_paths(tmp_path):
    (tmp_path / "a.py").write_text("accept")
    (tmp_path / "b.py").write_text("reject")
    manager = Manager(str(tmp_path), ".py", condition=lambda path: Path(path).read_text() == "accept")
    assert manager.get_files() == ["a.py"]


def test_missing_directory_lists_nothing(tmp_path):
    assert Manager(str(tmp_path / "missing"), ".ffg").get_files() == []


def test_rename_and_remove_real_files(tmp_path):
    manager = Manager(str(tmp_path), ".ffg")
    (tmp_path / "old.ffg").write_text("contents")
    manager.rename_file("old", "new")
    assert not (tmp_path / "old.ffg").exists()
    assert (tmp_path / "new.ffg").read_text() == "contents"
    manager.rmv_file("new")
    assert manager.get_files() == []
    with pytest.raises(FileNotFoundError):
        manager.rmv_file("missing")


@pytest.mark.parametrize("source, expected", [
    ("FIREFORGE = True", True), ("FIREFORGE: bool = True", True),
    ("x = FIREFORGE = True", True), ("FIREFORGE = False", False),
    ("FIREFORGE = 1", False), ("FIREFORGE = 'True'", False),
    ("# FIREFORGE = True", False), ("text = 'FIREFORGE = True'", False),
    ("def f():\n    FIREFORGE = True", False),
    ("FIREFORGE = True\nFIREFORGE = False", False),
    ("FIREFORGE = False\nFIREFORGE = True", True),
    ("not valid python !", False), ("FIREFORGE = bool(1)", False),
])
def test_module_detection_parses_top_level_literals(tmp_path, source, expected):
    path = tmp_path / "module.py"
    path.write_text(source)
    assert ModuleManager(str(tmp_path)).is_fireforge_module(path) is expected


def test_module_detection_never_executes_module(tmp_path):
    sentinel = tmp_path / "sentinel"
    path = tmp_path / "module.py"
    path.write_text(f"FIREFORGE = True\nraise RuntimeError('must not execute')\n"
                    f"open({str(sentinel)!r}, 'w').close()\n")
    assert ModuleManager(str(tmp_path)).get_files() == ["module.py"]
    assert not sentinel.exists()


def test_module_detection_handles_missing_and_non_utf8_files(tmp_path):
    manager = ModuleManager(str(tmp_path))
    path = tmp_path / "broken.py"
    assert manager.is_fireforge_module(path) is False
    path.write_bytes(b"\xff\xfe\x00")
    assert manager.is_fireforge_module(path) is False


@pytest.mark.parametrize("with_suffix", [False, True])
@pytest.mark.parametrize("manager_class", [ModuleManager, SubgraphModuleManager])
def test_python_module_rename_and_remove_accept_suffix(tmp_path, with_suffix, manager_class):
    manager = manager_class(str(tmp_path))
    (tmp_path / "old.py").write_text("FIREFORGE = True\n")
    suffix = ".py" if with_suffix else ""
    manager.rename_file(f"old{suffix}", f"new{suffix}")
    assert (tmp_path / "new.py").exists()
    manager.rmv_file(f"new{suffix}")
    assert not (tmp_path / "new.py").exists()


def test_subgraph_module_listing_inspects_wrappers(tmp_path):
    (tmp_path / "example.py").write_text(
        "from fireforge.nodelib.node import Node\n"
        "class Example(Node):\n    NAME = 'example'\n    SUBGRAPH = True\n")
    (tmp_path / "ordinary.py").write_text("class Ordinary:\n    pass\n")
    assert SubgraphModuleManager(str(tmp_path)).get_files() == {"example.py": ("Example", "example")}
