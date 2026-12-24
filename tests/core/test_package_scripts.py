import importlib.util
from pathlib import Path
import subprocess
import sys
import tomllib
from unittest.mock import Mock

import pytest


pytestmark = pytest.mark.core


def test_install_uses_only_the_organized_packages(monkeypatch):
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location("install", root / "scripts" / "install.py")
    install = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(install)
    run = Mock()
    monkeypatch.setattr(install.subprocess, "run", run)
    assert install.main() == 0
    expected = ["packages/core/server", ".", "packages/sdk/ffkit", "packages/sdk/ffdev",
                "packages/clients/gui"]
    assert [call.args[0] for call in run.call_args_list] == [
        [sys.executable, "-m", "pip", "install", "-e", str(root / path), "--no-deps"]
        for path in expected] + [
        [sys.executable, str(root / "scripts" / "manifest" / "setup_manifest.py")]]
    assert all(call.kwargs == {"check": True} for call in run.call_args_list)
    assert [tomllib.loads((root / path / "pyproject.toml").read_text())["project"]["name"]
            for path in expected] == ["fireforgeserver", "fireforge", "fireforgekit", "fireforgedev", "gui"]
    run.reset_mock(side_effect=True)
    run.side_effect = subprocess.CalledProcessError(1, "pip")
    assert install.main() == 1
    assert run.call_count == 1


def test_missing_package_prevents_partial_install(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location("install", root / "scripts" / "install.py")
    install = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(install)
    monkeypatch.setattr(install, "__file__", str(tmp_path / "scripts" / "install.py"))
    run = Mock()
    monkeypatch.setattr(install.subprocess, "run", run)
    assert install.main() == 1
    run.assert_not_called()


def test_uninstall_uses_distribution_names_and_returns_failure(monkeypatch):
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location("uninstall", root / "scripts" / "uninstall.py")
    uninstall = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(uninstall)
    call = Mock(return_value=1)
    monkeypatch.setattr(uninstall.subprocess, "call", call)
    assert uninstall.main() == 1
    call.assert_called_once_with([
        sys.executable, "-m", "pip", "uninstall", "-y", "gui",
        "fireforgedev", "fireforgekit", "fireforge", "fireforgeserver"])
