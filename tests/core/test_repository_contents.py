from pathlib import Path, PurePosixPath
import subprocess

import pytest


pytestmark = pytest.mark.core
ROOT = Path(__file__).resolve().parents[2]
ACCOUNTS = 'src/fireforge/usr/'
LOCAL_FOLDERS = {'data', 'debug', 'logs', 'manifests'}
TEXT = {'.ffg', '.ffsg', '.json', '.md', '.py', '.toml', '.txt', '.yaml'}
OTHER = {'.gitignore', 'LICENSE', 'LICENSE_cctorch', 'fflogo.ico'}
DOCUMENTATION_ASSETS = {
    PurePosixPath('doc/assets/mri-reconstruction-results-and-workflow.png'),
    PurePosixPath('doc/assets/mri-segmentation-results-and-workflow.png'),
    PurePosixPath('doc/assets/online-qsm-results-and-workflow.png'),
    PurePosixPath('doc/assets/walkthrough.gif'),
}


def tracked_files():
    if not (ROOT / '.git').exists():
        pytest.skip('Not a Git checkout')
    result = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True, text=True, check=True)
    return [PurePosixPath(path) for path in result.stdout.split('\0') if path]


def test_only_allowed_files_are_tracked():
    assert [str(path) for path in tracked_files()
            if path.suffix not in TEXT and path.name not in OTHER
            and path not in DOCUMENTATION_ASSETS] == []


def test_account_state_is_not_tracked():
    for path in tracked_files():
        if str(path).startswith(ACCOUNTS):
            parts = path.relative_to(ACCOUNTS).parts
            assert parts[0] in {'__init__.py', 'master'}, path
            assert len(parts) < 2 or parts[1] not in LOCAL_FOLDERS, path
