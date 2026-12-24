import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import Thread
from time import monotonic, sleep
from unittest.mock import Mock

import pytest

pytestmark = pytest.mark.core


@pytest.fixture
def dev(monkeypatch):
    source = Path(__file__).resolve().parents[2] / 'packages/sdk/ffdev/src'
    monkeypatch.syspath_prepend(str(source))
    module = importlib.import_module('fireforgedev')
    return module


@pytest.fixture
def owner(dev, ff, monkeypatch):
    from fireforge.ipc.master import MasterDaemon

    accounts = ff.tmp / 'accounts.json'
    accounts.write_text(json.dumps({'users': {'bob': {'password': 'test'}}}), encoding='utf-8')
    master = MasterDaemon(accounts_path=accounts, user_root=ff.tmp / 'users', port=0)
    results = []
    thread = Thread(target=lambda: results.append(master.run()))
    thread.start()
    try:
        deadline = monotonic() + 5
        while master.port == 0 and monotonic() < deadline:
            sleep(0.01)
        assert master.port != 0
        monkeypatch.setattr(dev.sconfig, 'host', '127.0.0.1')
        monkeypatch.setattr(dev.sconfig, 'port', master.port)
        with dev.start_session('bob', 'test') as session:
            yield session
        assert session.client.request('daemon.status') == 0
    finally:
        dev.stop_session()
        master.stop()
        thread.join(10)
        assert not thread.is_alive()
        assert results == [0]


@pytest.mark.parametrize('failed', [False, True])
def test_session_connects_without_initializing_or_stopping_backend(dev, monkeypatch, failed):
    from fireforge.state import state_manager

    session_module = importlib.import_module('fireforgedev.session')
    client = Mock()
    client.port = 45001
    client.credentials = {'uid': 'bob', 'pwd': 'test'}
    if failed:
        client.login.side_effect = RuntimeError('Invalid UID or password.')
    constructor = Mock(return_value=client)
    initialize = Mock()
    monkeypatch.setattr(session_module, 'FireForgeClient', constructor)
    monkeypatch.setattr(state_manager, 'init', initialize)
    monkeypatch.setattr(dev.sconfig, 'host', 'daemon.example')
    monkeypatch.setattr(dev.sconfig, 'port', 12345)
    try:
        if failed:
            with pytest.raises(RuntimeError, match='Invalid UID or password'):
                dev.start_session('bob', 'test')
            assert not session_module._session or not session_module._session.running
        else:
            with dev.start_session('bob', 'test') as session:
                assert session.running
                assert session.port == 45001
                assert dev.start_session('bob', 'test') is session
                with pytest.raises(ValueError, match='already connected'):
                    dev.start_session('bob', 'test', port=12346)
                with pytest.raises(ValueError, match='already connected'):
                    dev.start_session('alice', 'other')
            assert not session.running
        constructor.assert_called_once_with(host='daemon.example', master_port=12345)
        client.login.assert_called_once_with('bob', 'test')
        client.request.assert_not_called()
        initialize.assert_not_called()
    finally:
        dev.stop_session()


def test_handler_uses_structured_requests(dev, monkeypatch):
    api = importlib.import_module('fireforgedev.api')
    client = Mock()
    client.request.return_value = {'node_id': 'crop'}
    monkeypatch.setattr(api, 'get_session', lambda: Mock(client=client))
    assert dev.add_node('crop', 'crop', width=37) == {'node_id': 'crop'}
    client.request.assert_called_once_with('graph.node.add', dict(node_id='crop', node_type='crop', params={'width': 37}))


def test_session_requires_explicit_credentials_and_never_prompts(dev, monkeypatch):
    prompt = Mock(side_effect=AssertionError('Scripts must not prompt'))
    monkeypatch.setattr('builtins.input', prompt)
    monkeypatch.setattr('getpass.getpass', prompt)
    with pytest.raises(TypeError):
        dev.start_session()
    with pytest.raises(TypeError):
        dev.start_session(uid='bob')
    prompt.assert_not_called()


def test_syscalls_operate_on_existing_server(dev, owner):
    assert dev.new_project('client_graph')['name'] == 'client_graph'
    assert dev.add_node('crop', 'crop', width=37) == {'node_id': 'crop'}
    assert dev.set_position('crop', 10, 20) == [10, 20]
    assert dev.set_params('crop', height=91)['height'] == 91
    saved = dev.save_graph('client_graph')
    payload = json.loads(Path(saved['path']).read_text())
    assert payload['nodes']['crop']['params'] == {'width': 37, 'height': 91}
    assert dev.nodes()['crop']['parameters']['width'] == 37
    assert dev.positions() == {'crop': [10, 20]}
    assert dev.inspect_node('crop')['values']['height'] == 91
    assert 'crop' in dev.registry()


def test_second_process_shares_daemon_and_leaves_it_running(dev, owner):
    dev.new_project('shared')
    dev.add_node('crop', 'crop', width=11)
    root = Path(__file__).resolve().parents[2]
    env = os.environ.copy()
    env['PYTHONPATH'] = os.pathsep.join(str(root / path) for path in ('src', 'packages/sdk/ffdev/src'))
    script = f"""
import fireforgedev as ff
from fireforge.state import state_manager
ff.sconfig.port = {owner.master_port}
with ff.start_session('bob', 'test'):
    assert ff.nodes()['crop']['parameters']['width'] == 11
    assert ff.set_params('crop', width=91)['width'] == 91
    ff.save_graph('shared')
    assert not state_manager.is_initialized
"""
    result = subprocess.run([sys.executable, '-c', script], env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert owner.running
    assert dev.nodes()['crop']['parameters']['width'] == 91


def test_graph_and_subgraph_compilation_return_paths(dev, owner):
    dev.new_project('remote_recon')
    for nid, kind in (('source','input_recon'),('inverse','ifft2c'),('combine','rss'),('sink','output_img')):
        dev.add_node(nid, kind)
    dev.connect('source','kspace','inverse','kspace')
    dev.connect('inverse','coil_img','combine','coil_img')
    dev.connect('combine','img','sink','img')
    assert dev.validate() == {'valid': True}
    result = dev.compile_graph('remote_recon.py', debug='named')
    assert Path(result['path']).is_file()
    assert dev.list_modules() == [result['path']]
    phantom = dev.generate_phantom('small.h5', matrix_size=8, coils=2, oversampling=1, acs_lines=8,
                                  noise_scans=0, phasecorr_readouts=0, navigator_readouts=0)
    assert Path(phantom['path']).is_file()
    assert dev.list_data()[0]['name'] == 'small.h5'
    with pytest.raises(RuntimeError, match='escapes managed'):
        dev.reconstruct('remote_recon', 'small.h5', '../escape.h5')
    dev.new_project('nested', is_subgraph=True)
    for nid, kind in (('source','input_subgraph'),('inverse','ifft2c'),('sink','output_subgraph')):
        dev.add_node(nid, kind)
    dev.connect('source','node','inverse','kspace')
    dev.connect('inverse','coil_img','sink','node')
    result = dev.compile_graph('nested.py', class_name='Nested', color=(1, 2, 3))
    assert Path(result['node_path']).is_file() and Path(result['engine_path']).is_file()
    assert dev.list_modules(is_subgraph=True) == [result['node_path']]


def test_errors_and_connections_have_structured_results(dev, owner):
    dev.new_project('errors')
    dev.add_node('a', 'crop')
    dev.add_node('b', 'crop')
    dev.connect('a', 'img', 'b', 'img')
    assert dev.connections() == [['a', 'img', 'b', 'img']]
    dev.disconnect(0)
    assert dev.connections() == []
    with pytest.raises(RuntimeError, match='KeyError'):
        owner.client.request('missing.operation')
    with pytest.raises(RuntimeError, match='arguments object'):
        owner.client.request('graph.read', [])
    assert set(dev.nodes()) == {'a', 'b'}


def test_typed_api_client_uses_remote_worker_and_imports_no_handlers(dev, owner):
    from fireforge.api import client as api
    request = owner.client.request
    assert api.project.new('typed_client', request=request)["name"] == "typed_client"
    assert api.graph.add_node('crop', 'crop', {'width': 57}, request=request) == {"node_id": "crop"}
    assert api.graph.set_position('crop', 1, 2, request=request) == [1, 2]
    assert api.graph.inspect_node('crop', request=request)["values"]["width"] == 57
    script = "import sys; import fireforge.api.client; assert not any(n == 'fireforge.api.handlers' or n.startswith('fireforge.api.handlers.') for n in sys.modules)"
    subprocess.run([sys.executable, "-c", script], check=True)



def test_core_api_has_no_gui_dependency(dev, owner):
    from fireforge.api import client as api
    request = owner.client.request
    api.project.new("remote", request=request)
    api.graph.add_node("crop", "crop", {"width": 81}, request=request)
    saved = api.project.save(request=request)
    assert Path(saved["path"]).is_file()
    assert api.compilation.list_library("graphs", request=request)[0]["name"] == "remote.ffg"
    script = "import sys; import fireforge.api.handlers; assert not any(n.startswith(('gui', 'dearpygui')) for n in sys.modules)"
    subprocess.run([sys.executable, "-c", script], check=True)


def test_external_gui_callbacks_use_ipc_without_initializing_local_backend(dev, owner, ff):
    script = r"""
import sys
import dearpygui.dearpygui as dpg
from fireforge import state_manager
from fireforge.api import client as api
from gui.init import configure_connection
from fireforge.ipc.client import FireForgeClient
from gui.engine.neditor import node as editor
from gui.engine.console import console
from gui.engine.graph import compile as compilation
from gui.engine.graph import validate
from gui.filesystem import save, load, organizer
from gui.ui import layout

from fireforge import constants
from gui import constants as gui_constants
from pathlib import Path
gui_constants.USR = str(Path(sys.argv[2]).parent / "gui_usr")
gui_constants.ORGANIZER_CONFIG_DIR = str(Path(gui_constants.USR) / "organizers")
gui_constants.GRAPH_ORGANIZER_CONFIG = str(Path(gui_constants.ORGANIZER_CONFIG_DIR) / "graph_organizer.json")
gui_constants.SUBGRAPH_ORGANIZER_CONFIG = str(Path(gui_constants.ORGANIZER_CONFIG_DIR) / "subgraph_organizer.json")
gui_constants.COMPILED_SUBGRAPH_ORGANIZER_CONFIG = str(Path(gui_constants.ORGANIZER_CONFIG_DIR) / "compiled_subgraph_organizer.json")
gui_constants.CONSOLE_GUI_LOG = Path(sys.argv[2])
client = FireForgeClient(host='127.0.0.1', master_port=int(sys.argv[1]))
client.login('bob', 'test')
configure_connection(client)
assert not state_manager.is_initialized
assert not any(name.startswith('fireforge.api.handlers') for name in sys.modules)
dpg.create_context()
dpg.get_viewport_client_width = lambda: 1280
dpg.get_viewport_client_height = lambda: 900
dpg.set_viewport_title = lambda title: None
dpg.set_primary_window = lambda *args: None
try:
    api.project.new()
    layout.build_main_window()
    console.init_console()
    for kind in ('input_recon', 'ifft2c', 'rss', 'crop', 'output_img'):
        editor.spawn_node(kind)
    for source, output, target, input in [
        ('node_1', 'kspace', 'node_2', 'kspace'),
        ('node_2', 'coil_img', 'node_3', 'coil_img'),
        ('node_3', 'img', 'node_4', 'img'),
        ('node_4', 'img', 'node_5', 'img'),
    ]:
        editor.on_link(None, (f'{source}_out_{output}', f'{target}_in_{input}'))
    dpg.set_value('node_4_width', 73)
    dpg.get_selected_nodes = lambda tag: [dpg.get_alias_id('node_4')]
    editor.copy_selected_nodes()
    dpg.get_mouse_pos = lambda: (400, 240)
    editor.paste_cache()
    assert dpg.does_item_exist('node_6')
    dpg.get_selected_nodes = lambda tag: [dpg.get_alias_id('node_6')]
    editor.delete_selected_nodes()
    assert not dpg.does_item_exist('node_6')
    save.save_as_cb('external_gui')
    organizer.set_category('graph', 'external_gui.ffg', 'Remote')
    assert organizer.get_category('graph', 'external_gui.ffg') == 'Remote'
    assert 'category' not in api.project.read('external_gui')['metadata']
    snapshot = api.graph.read()
    assert snapshot['nodes']['node_4']['parameters']['width'] == 73
    validate.on_validate()
    compilation.on_compile_graph()
    dpg.set_value('select_template', 'template_2d_volume.py')
    dpg.set_value('output_filename', 'external_gui.py')
    compilation.compile_graph_cb()
    console.flush_console_messages()
    assert any('Validation successful' in text for text, level in console.console_messages)
    editor.clear_graph()
    assert not dpg.does_item_exist('node_1')
    load.open_project('external_gui.ffg', root='graphs')
    assert dpg.get_value('node_4_width') == 73
    assert not any(name.startswith('fireforge.api.handlers') for name in sys.modules)
finally:
    dpg.destroy_context()
"""
    result = subprocess.run([sys.executable, "-c", script, str(owner.master_port), str(ff.tmp / "logs" / "external_gui.log")],
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert owner.running
    assert dev.nodes()["node_4"]["parameters"]["width"] == 73
    assert any(Path(path).name == 'external_gui.py' for path in dev.list_modules())
