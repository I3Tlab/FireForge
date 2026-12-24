import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


pytestmark = pytest.mark.core
SCRIPTS = Path(__file__).resolve().parents[2] / 'scripts' / 'manifest'
NODE = """from fireforgekit import IMAGE, FireForgeOperation, Input, Node, Output, Port, PortMap


class {name}(Node):
    NAME = '{name}'
    INPUTS = PortMap(Port('img', IMAGE))
    OUTPUTS = PortMap(Port('img', IMAGE))
    OPERATION = FireForgeOperation(spec='fireforgekit.engines.{alias}:run', args=(Input('img'),),
                                   kwargs={{}}, targets=(Output('img'),))
"""


@pytest.fixture
def clone(tmp_path):
    shutil.copytree(SCRIPTS, tmp_path / 'scripts' / 'manifest')
    return tmp_path


def add_project(clone, uid, project, node):
    folder = clone / 'src' / 'fireforge' / 'usr' / uid / 'custom' / project
    (folder / 'engine').mkdir(parents=True)
    (folder / 'engine' / '__init__.py').write_text('def run(img):\n    return img\n')
    (folder / f'{node}.py').write_text(NODE.format(name=node, alias=project.lower()))
    return folder


def run(clone, *args, script='setup_manifest.py'):
    env = {k: v for k, v in os.environ.items() if k != 'FIREFORGE_USER_ROOT'}
    return subprocess.run([sys.executable, str(clone / 'scripts' / 'manifest' / script), *args],
                          env=env, capture_output=True, text=True, timeout=60)


def manifest(clone, uid):
    path = clone / 'src' / 'fireforge' / 'usr' / uid / 'manifests' / 'manifest.ffm'
    return json.loads(path.read_text()), path


def test_each_user_gets_the_bundled_projects_and_their_own(clone):
    shared = add_project(clone, 'master', 'SHARED', 'shared_node')
    own = add_project(clone, 'alice', 'OWN', 'own_node')
    for args in (('--user', 'alice'), ()):
        result = run(clone, *args)
        assert result.returncode == 0, result.stderr
    alice, _ = manifest(clone, 'alice')
    master, _ = manifest(clone, 'master')
    assert alice['registered_nodes'] == {'own_node': str(own / 'own_node.py'),
                                         'shared_node': str(shared / 'shared_node.py')}
    assert alice['registered_engines'] == {'own': str(own / 'engine'), 'shared': str(shared / 'engine')}
    assert set(master['registered_nodes']) == {'shared_node'}
    assert master['pallete_positions'] == {'SHARED': ['shared_node']}


def test_rerun_replaces_moved_paths_and_keeps_other_registrations(clone):
    shared = add_project(clone, 'master', 'SHARED', 'shared_node')
    assert run(clone).returncode == 0
    data, path = manifest(clone, 'master')
    data['registered_nodes'] = {'shared_node': 'C:\\old\\custom\\SHARED\\shared_node.py', 'mine': '/work/mine.py'}
    data['registered_engines'] = {'shared': '/old/custom/SHARED/engine', 'mine': '/work/engine.py'}
    data['pallete_positions']['Custom'] = ['mine']
    path.write_text(json.dumps(data))
    result = run(clone, '--user', 'master')
    assert result.returncode == 0, result.stderr
    data, _ = manifest(clone, 'master')
    assert data['registered_nodes'] == {'mine': '/work/mine.py', 'shared_node': str(shared / 'shared_node.py')}
    assert data['registered_engines'] == {'mine': '/work/engine.py', 'shared': str(shared / 'engine')}
    assert data['pallete_positions'] == {'SHARED': ['shared_node'], 'Custom': ['mine']}


def test_clear_only_empties_the_named_user(clone):
    add_project(clone, 'master', 'SHARED', 'shared_node')
    assert run(clone).returncode == run(clone, '--user', 'alice').returncode == 0
    assert run(clone, '--user', 'alice', script='clear_manifest.py').returncode == 0
    assert not manifest(clone, 'alice')[0]['registered_nodes']
    assert manifest(clone, 'master')[0]['registered_nodes']


@pytest.mark.parametrize('uid', ['', '..', '../outside', 'a/b'])
def test_user_cannot_leave_the_accounts_folder(clone, uid):
    result = run(clone, '--user', uid)
    assert result.returncode == 2 and 'Invalid user' in result.stderr
