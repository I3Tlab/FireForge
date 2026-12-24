import json
from pathlib import Path
from unittest.mock import Mock, call

import pytest

from fireforge import constants
from fireforge.api import dispatch, list_calls, handlers
from fireforge.api import client as api, transport
from base64 import b64decode
from fireforge.graph.compiler.validator import ValidationError
from fireforge.state import state, state_manager

pytestmark = pytest.mark.core


def build_recon():
    dispatch('project.new', {'name': 'api_recon'})
    for nid, kind in [('source', 'input_recon'), ('inverse', 'ifft2c'), ('combine', 'rss'), ('sink', 'output_img')]:
        dispatch('graph.node.add', {'node_id': nid, 'node_type': kind})
    for source, output, target, input in [('source','kspace','inverse','kspace'),
                                          ('inverse','coil_img','combine','coil_img'),
                                          ('combine','img','sink','img')]:
        dispatch('graph.connection.add', dict(source=source, output=output, target=target, input=input))


def test_graph_operations_return_snapshots_without_live_state_references():
    build_recon()
    dispatch('graph.node.set_position', dict(node_id='source', x=10, y=20))
    original = dispatch('graph.read')
    json.dumps(original)
    original['positions']['source'][0] = 999
    original['nodes'].clear()
    assert dispatch('graph.read')['positions']['source'] == [10, 20]
    assert len(state.graph.nodes) == 4
    assert dispatch('project.validate') == {'valid': True}
    dispatch('graph.connection.remove', dict(source='source', output='kspace', target='inverse', input='kspace'))
    with pytest.raises(ValidationError):
        dispatch('project.validate')
    dispatch('graph.node.remove', {'node_id': 'source'})
    assert 'source' not in state.node_pos
    cleared = dispatch('graph.replace', {'nodes': {}})
    assert cleared['nodes'] == {} and cleared['connections'] == []
    assert cleared['name'] == 'api_recon'


@pytest.mark.parametrize('is_subgraph', [False, True])
def test_project_storage_round_trip_and_detached_read(is_subgraph):
    args = dict(name='stored', is_subgraph=is_subgraph)
    dispatch('project.new', args)
    dispatch('graph.node.add', dict(node_id='crop', node_type='crop', params={'width': 37}))
    dispatch('graph.node.set_position', dict(node_id='crop', x=10, y=-20))
    saved = dispatch('project.save')
    assert Path(saved['path']).suffix == ('.ffsg' if is_subgraph else '.ffg')
    root = 'subgraphs' if is_subgraph else 'graphs'
    suffix = '.ffsg' if is_subgraph else '.ffg'
    assert [e['path'] for e in dispatch('file.list', {'root': root}) if not e['is_dir']] == [saved['path']]
    payload = json.loads(b64decode(dispatch('file.read', {'root': root, 'path': 'stored' + suffix})))
    payload['nodes'].clear()
    assert 'crop' in state.graph.nodes
    dispatch('graph.replace', {'nodes': {}})
    loaded = dispatch('project.open', dict(root=root, path='stored' + suffix))
    assert loaded['nodes']['crop']['parameters']['width'] == 37
    assert loaded['positions']['crop'] == [10, -20]
    renamed = dispatch('file.rename', dict(root=root, path='stored' + suffix, new_path='renamed' + suffix))
    assert state.project_name == 'renamed'
    assert Path(renamed['path']).exists()
    dispatch('file.delete', dict(root=root, path='renamed' + suffix))
    assert not any(not e['is_dir'] for e in dispatch('file.list', {'root': root}))


def test_registry_inspection_and_parameter_mutations_are_structured():
    dispatch('project.new', {'name': 'parameters'})
    assert 'crop' in dispatch('registry.read')
    schema = dispatch('registry.read')['crop']
    assert schema['inputs']['img']['type'] == 'img'
    json.dumps(schema)
    dispatch('graph.node.add', dict(node_id='crop', node_type='crop', params={'width': 91}))
    assert dispatch('graph.read')['nodes']['crop']['parameters']['width'] == 91
    params = dispatch('graph.node.set_parameters', {'node_id': 'crop', 'params': {'width': 73}})
    assert params['width'] == 73
    with pytest.raises(ValueError, match='Unknown parameter'):
        dispatch('graph.node.set_parameters', {'node_id': 'crop', 'params': {'width': 1, 'unknown': 2}})
    assert state.graph.nodes['crop'].width == 73
    assert 'graph.node.add' in list_calls()
    with pytest.raises(KeyError):
        dispatch('not.registered')


def test_graph_compilation_returns_paths_and_uses_existing_compiler():
    build_recon()
    result = dispatch('project.compile', dict(output='api_result.py', debug='capture', verbose=True))
    assert Path(result['path']).is_file()
    assert api.compilation.list_modules(request=dispatch) == [result['path']]
    assert 'Compilation successful' in api.diagnostics.read_log('compilation', request=dispatch)
    with pytest.raises(ValueError, match='subgraph projects'):
        dispatch('project.compile', {'class_name': 'Wrong'})


def test_subgraph_compilation_registers_reusable_node(subgraph):
    dispatch('project.new', dict(name='api_subgraph', is_subgraph=True))
    for nid, node in subgraph.nodes.items():
        dispatch('graph.node.add', dict(node_id=nid, node_type=node.NAME, params=node.get_params()))
    for source, output, target, input in subgraph.connections:
        dispatch('graph.connection.add', dict(source=source, output=output, target=target, input=input))
    result = dispatch('project.compile', dict(class_name='ApiSubgraph', color=[10, 20, 30]))
    assert all(Path(path).is_file() for path in result.values())
    assert dispatch('registry.read')['api_subgraph']['is_subgraph']
    assert api.compilation.list_modules(True, request=dispatch) == [result['node_path']]
    with pytest.raises(ValueError, match='class_name'):
        dispatch('project.compile')


def test_failed_save_does_not_change_active_name(monkeypatch):
    import fireforge.api.handlers.project as project
    dispatch('project.new', {'name': 'original'})
    monkeypatch.setattr(project, 'save_graph', Mock(side_effect=OSError('disk full')))
    with pytest.raises(OSError):
        dispatch('project.save', {'name': 'replacement'})
    assert state.project_name == 'original'
    with pytest.raises(ValueError):
        dispatch('project.new', {'name': '../outside'})


def test_calls_run_on_existing_worker(monkeypatch):
    import threading
    from fireforge.graph.graph import Graph
    worker = state_manager(threading.get_ident)()
    original = Graph.add
    observed = []

    def add(graph, *args, **kwargs):
        observed.append(threading.get_ident())
        return original(graph, *args, **kwargs)

    monkeypatch.setattr(Graph, 'add', add)
    dispatch('project.new', {'name': 'worker'})
    dispatch('graph.node.add', dict(node_id='crop', node_type='crop'))
    assert observed == [worker]
    assert worker != threading.get_ident()
    state_manager.shutdown()
    try:
        with pytest.raises(RuntimeError, match='not initialized'):
            dispatch('graph.read')
    finally:
        state_manager.init()


def test_reconstruction_syscall_delegates_on_caller_thread_and_restricts_paths(ff, monkeypatch):
    import threading
    from fireforge.api.handlers import execution
    caller = threading.get_ident()
    output = Path(constants.OUTPUT_DATA_PATH) / 'result.h5'
    source = Path(constants.INPUT_DATA_PATH) / 'input.h5'
    source.touch()

    def reconstruct(*args, **kwargs):
        assert threading.get_ident() == caller
        return {'passed': True, 'output': output, 'server_log': 'server', 'client_log': 'client'}

    run = Mock(side_effect=reconstruct)
    monkeypatch.setattr(execution, 'run_simulation', run)
    result = dispatch('reconstruction.run', dict(module='pipeline.py', infile='input.h5', outfile='result.h5',
                                               port=9010, in_group='raw', out_group='images'))
    assert result['passed'] and result['output'] == str(output)
    json.dumps(result)
    run.assert_called_once_with('pipeline.py', str(source), str(output), port=9010,
                                in_group='raw', out_group='images', cancel=run.call_args.kwargs['cancel'])
    assert not run.call_args.kwargs['cancel'].is_set()
    with pytest.raises(ValueError, match='escapes managed'):
        dispatch('reconstruction.run', dict(module='pipeline.py', infile='../outside.h5'))
    run.assert_called_once()



def test_server_syscalls_share_process_state_and_stop_it(monkeypatch):
    from fireforge.server import server
    monkeypatch.setattr(state, "SERVER_PROCESS", None)
    monkeypatch.setattr(state, "PORT", None)
    process = Mock()
    process.poll.return_value = None
    launch = Mock(return_value=process)
    stop = Mock()
    monkeypatch.setattr(server, "open_server", launch)
    monkeypatch.setattr(server, "kill_server", stop)
    assert dispatch("server.start", {"port": 9011}) == {"port": 9011}
    launch.assert_called_once_with(9011, background=True, multiprocessing=True)
    assert state.SERVER_PROCESS is process and state.PORT == 9011
    with pytest.raises(ValueError, match="already running"):
        dispatch("server.start", {"port": 9012})
    assert dispatch("server.stop") == {"stopped": True}
    stop.assert_called_once_with(process)
    assert state.SERVER_PROCESS is None and state.PORT is None
    assert dispatch("server.stop") == {"stopped": False}


def test_graph_replacement_validates_first_and_keeps_the_project():
    dispatch('project.new', {'name': 'original'})
    dispatch('graph.node.add', {'node_id': 'crop', 'node_type': 'crop'})
    original = dispatch('graph.read')
    assert set(original) == {'name', 'is_subgraph', 'path', 'saved', 'nodes', 'connections', 'positions'}
    assert set(original['nodes']['crop']) == {'type', 'parameters'}
    with pytest.raises(Exception):
        dispatch('graph.replace', {'nodes': {'bad': {'type': 'missing-type'}}})
    assert dispatch('graph.read') == original
    result = dispatch('graph.replace', {'nodes': {'other': {'type': 'crop', 'parameters': {'width': 81}}},
                                        'positions': {'other': [12, 24]}})
    assert result['name'] == 'original'
    assert set(result['nodes']) == {'other'}
    assert result['nodes']['other']['parameters']['width'] == 81
    assert result['positions'] == {'other': [12.0, 24.0]}
    assert result['path'] is None and not result['saved']


def test_configured_sender_is_reused_without_per_call_arguments():
    send = Mock(side_effect=[{"name": "configured"}, {"node_id": "crop"}])
    transport.configure(send)
    assert api.project.new("configured") == {"name": "configured"}
    assert api.graph.add_node("crop", "crop") == {"node_id": "crop"}
    assert send.call_args_list == [
        call("project.new", {"name": "configured", "is_subgraph": False}),
        call("graph.node.add", {"node_id": "crop", "node_type": "crop", "params": None}),
    ]
