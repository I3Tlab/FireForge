import os
import shutil
import stat

import fireforge.constants as constants


def _remove_readonly(func, path, _):
    os.chmod(path, stat.S_IWRITE)
    func(path)


def get_debug_files(debug_path):
    if not os.path.isdir(debug_path):
        raise FileNotFoundError(f"Debug path not found: {debug_path}.")

    files = []
    for directory, _, filenames in os.walk(debug_path):
        for filename in filenames:
            if filename.lower().endswith(".npy"):
                files.append(os.path.join(directory, filename))
    return sorted(files)


def get_debug_folders():
    return sorted(entry.name for entry in os.scandir(constants.DEBUG_DIR) if entry.is_dir())


def remove_debug_folder(debug_folder):
    debug_root = os.path.realpath(constants.DEBUG_DIR)
    debug_path = os.path.realpath(os.path.join(debug_root, debug_folder))

    try:
        contained = os.path.commonpath((debug_root, debug_path)) == debug_root
    except ValueError:
        contained = False
        
    if not contained or debug_path == debug_root:
        raise ValueError(f"Debug folder escapes debug root: {debug_folder!r}")

    shutil.rmtree(debug_path, onexc=_remove_readonly)
