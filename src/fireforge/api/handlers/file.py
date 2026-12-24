from base64 import b64encode
from pathlib import Path
import shutil

from fireforge import constants
from fireforge.api.registry import syscall
from fireforge.filesystem.manager import Manager
from fireforge.filesystem.managers.modules.module_manager import ModuleManager
from fireforge.filesystem.managers.modules.subgraph_module_manager import SubgraphModuleManager
from fireforge.debugtool.utils import remove_debug_folder
from fireforge.state import state, state_manager
from fireforge.subgraph.update import update_registry


def roots():
    return {"graphs": constants.SAVE_PATH, "subgraphs": constants.SAVE_SUBGRAPH_PATH,
            "modules": constants.OUTPUT_DIR, "subgraph_modules": constants.SUBGRAPH_OUTPUT_DIR,
            "templates": constants.GLOBAL_TEMPLATE_PATH, "input": constants.INPUT_DATA_PATH,
            "output": constants.OUTPUT_DATA_PATH, "captures": constants.DEBUG_DIR,
            "logs": constants.LOG_PATH, "manifests": constants.MANIFEST_DIR}


def log_paths():
    return {"validation.log": constants.VALIDATION_LOG, "compilation.log": constants.COMPILATION_LOG,
            "subgraph_compilation.log": constants.SUBGRAPH_COMPILATION_LOG,
            "server.log": constants.SERVER_LOG, "client.log": constants.CLIENT_LOG,
            "daemon.log": constants.DAEMON_LOG}


def resolve(root, path=""):
    directories = roots()
    if root not in directories:
        raise ValueError(f"Unknown file root: {root}")
    if Path(path).is_absolute():
        raise ValueError("Expected a path relative to the selected root.")
    if root == "logs" and path:
        if path not in log_paths():
            raise ValueError(f"Unknown log file: {path}")
        return Path(log_paths()[path]).resolve()
    return Path(Manager(directories[root], None).path(path))


def describe(root, path, node_types=None):
    target = resolve(root, path)
    stat = target.stat()
    metadata = {}
    if root == "modules" and target.is_file() and target.suffix == ".py":
        metadata["fireforge"] = ModuleManager(roots()[root]).is_fireforge_module(target)
    elif root == "subgraph_modules" and target.is_file() and target.suffix == ".py":
        if node_types is None:
            node_types = SubgraphModuleManager(roots()[root]).get_files()
        node = node_types.get(str(Path(path)))
        if node is not None:
            metadata = {"class_name": node[0], "internal_name": node[1]}
    return {"name": path, "path": str(target), "size": stat.st_size,
            "modified": stat.st_mtime, "is_dir": target.is_dir(), "metadata": metadata}


def refresh_registration(path):
    if path.is_relative_to(Path(constants.SUBGRAPH_OUTPUT_DIR).resolve()):
        update_registry()


def require_writable(root):
    if root in ("logs", "manifests", "templates"):
        raise PermissionError(f"File root is read-only: {root}")


@syscall("file.list")
@state_manager
def list_files(root, path="", recursive=False):
    directory = resolve(root, path)
    if not directory.exists():
        return []
    if not directory.is_dir():
        raise NotADirectoryError(directory)
    if root == "logs":
        return [describe(root, name) for name, target in sorted(log_paths().items()) if Path(target).is_file()]
    entries = directory.rglob("*") if recursive else directory.iterdir()
    base = Path(roots()[root]).resolve()
    node_types = SubgraphModuleManager(roots()[root]).get_files() if root == "subgraph_modules" else None
    return [describe(root, target.relative_to(base).as_posix(), node_types) for target in sorted(entries)]


@syscall("file.stat")
@state_manager
def stat_file(root, path):
    return describe(root, path)


@syscall("file.read")
@state_manager
def read_file(root, path):
    return b64encode(resolve(root, path).read_bytes()).decode("ascii")


@syscall("file.copy")
@state_manager
def copy_file(root, path, destination_root, destination):
    source = resolve(root, path)
    target = resolve(destination_root, destination)
    if not source.is_file():
        raise FileNotFoundError(source)
    if source != target:
        require_writable(destination_root)
        if target.exists():
            raise FileExistsError(target)
        shutil.copyfile(source, target)
        refresh_registration(target)
    return {"path": str(target)}


@syscall("file.rename")
@state_manager
def rename_file(root, path, new_path):
    source, target = resolve(root, path), resolve(root, new_path)
    require_writable(root)
    if source == Path(roots()[root]).resolve() or target == Path(roots()[root]).resolve():
        raise ValueError("Cannot rename a managed root.")
    if target.exists():
        raise FileExistsError(target)
    active = state.project_path
    source.rename(target)
    if root in ("graphs", "subgraphs") and active and source == Path(active).resolve():
        state.set_project_name(target.stem)
        state.project_path = str(target)
    refresh_registration(source)
    return describe(root, new_path)


@syscall("file.delete")
@state_manager
def delete_file(root, path, recursive=False):
    target = resolve(root, path)
    require_writable(root)
    if target == Path(roots()[root]).resolve():
        raise ValueError("Cannot delete a managed root.")
    if target.is_dir():
        if recursive:
            if root == "captures":
                remove_debug_folder(path)
            else:
                shutil.rmtree(target)
        else:
            target.rmdir()
    else:
        target.unlink()
    refresh_registration(target)
