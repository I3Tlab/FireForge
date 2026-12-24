from pathlib import Path

import pytest

from fireforge.api import dispatch, handlers
from fireforge.runtime.volume.processing import debug_folder


pytestmark = pytest.mark.core


@pytest.mark.parametrize('external_root', ['external', 'output'])
def test_copy_cannot_overwrite_other_users_or_accounts(ff, external_root):
    source = Path(ff.constants.INPUT_DATA_PATH) / 'source.txt'
    source.write_text('replacement')
    for target in (ff.tmp / 'alice' / 'project.ffg', ff.tmp / 'accounts.json'):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('original')
        with pytest.raises(ValueError):
            dispatch('file.copy', {'root': 'input', 'path': source.name,
                                  'destination_root': external_root, 'destination': str(target)})
        assert target.read_text() == 'original'


@pytest.mark.parametrize('path', ['../accounts.json', '../../alice/project.ffg'])
def test_copy_rejects_relative_escape(ff, path):
    (Path(ff.constants.INPUT_DATA_PATH) / 'source.txt').write_text('replacement')
    with pytest.raises(ValueError, match='escapes'):
        dispatch('file.copy', {'root': 'input', 'path': 'source.txt',
                              'destination_root': 'output', 'destination': path})


def test_rejected_project_opens_leave_active_project_unchanged(ff):
    dispatch('project.new', {'name': 'current'})
    before = dispatch('graph.read')
    outside = ff.tmp / 'alice' / 'project.ffg'
    for root, path in (('external', str(outside)), ('graphs', str(outside)),
                       ('graphs', '../../alice/project.ffg')):
        with pytest.raises(ValueError):
            dispatch('project.open', {'root': root, 'path': path})
        assert dispatch('graph.read') == before


@pytest.mark.parametrize('parameter', ['module', 'infile', 'outfile'])
@pytest.mark.parametrize('absolute', [False, True])
def test_reconstruction_rejects_unmanaged_paths(ff, parameter, absolute):
    arguments = {'module': 'test.py', 'infile': 'input.h5', 'outfile': 'output.h5'}
    arguments[parameter] = str(ff.tmp / 'alice' / 'file') if absolute else '../../alice/file'
    with pytest.raises(ValueError):
        dispatch('reconstruction.run', arguments)


def test_removed_managed_argument_cannot_restore_bypass():
    with pytest.raises(TypeError, match='managed'):
        dispatch('reconstruction.run', {'module': 'test', 'infile': 'input.h5', 'managed': False})


@pytest.mark.parametrize('parameter', ['output', 'template', 'debug'])
@pytest.mark.parametrize('absolute', [False, True])
def test_compilation_rejects_path_escapes(ff, parameter, absolute):
    dispatch('project.new', {'name': 'test'})
    outside = ff.tmp / 'accounts.json'
    outside.write_text('original')
    path = str(outside) if absolute else '../../accounts.json'
    with pytest.raises(ValueError):
        dispatch('project.compile', {parameter: path})
    assert outside.read_text() == 'original'


@pytest.mark.parametrize('absolute', [False, True])
def test_runtime_rejects_unsafe_capture_paths_from_existing_graphs(ff, absolute):
    outside = ff.tmp / 'alice' / 'captures'
    path = str(outside) if absolute else '../alice/captures'
    with pytest.raises(ValueError):
        debug_folder('existing_pipeline.py', path)
    assert not outside.exists()


@pytest.mark.parametrize('operation, arguments', [
    ('data.metrics', {'reference': '../private.h5', 'target': 'output.h5'}),
    ('data.phantom.generate', {'name': '../private.h5'}),
    ('capture.inspect', {'name': '../private'}),
    ('capture.save', {'infile': '../private.npy', 'capture': 'test', 'variable': 'x'}),
    ('capture.save', {'infile': 'input.npy', 'capture': '../private', 'variable': 'x'}),
])
def test_data_and_capture_operations_reject_path_escapes(ff, operation, arguments):
    with pytest.raises(ValueError, match='escapes'):
        dispatch(operation, arguments)


def test_subgraph_compilation_rejects_output_escape(ff):
    dispatch('project.new', {'name': 'test', 'is_subgraph': True})
    with pytest.raises(ValueError, match='escapes'):
        dispatch('project.compile', {'output': '../../private.py', 'class_name': 'Test'})


def test_managed_roots_reject_symlink_escape(ff):
    outside = ff.tmp / 'alice'
    outside.mkdir()
    (outside / 'private.ffg').write_text('private')
    link = Path(ff.constants.SAVE_PATH) / 'other'
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip('Creating symlinks is unavailable on this host')
    with pytest.raises(ValueError, match='escapes'):
        dispatch('file.read', {'root': 'graphs', 'path': 'other/private.ffg'})


@pytest.mark.parametrize('root', ['input', 'captures'])
@pytest.mark.parametrize('operation, options', [
    ('file.read', {}), ('file.stat', {}), ('file.delete', {}), ('file.delete', {'recursive': True}),
])
def test_file_operations_reject_path_escapes(ff, root, operation, options):
    outside = ff.tmp / ('escape' if root == 'input' else 'debug_escape')
    outside.write_text('private')
    with pytest.raises(ValueError, match='escapes'):
        dispatch(operation, {'root': root, 'path': f'../{outside.name}', **options})
    assert outside.read_text() == 'private'


def test_unknown_root_is_rejected():
    with pytest.raises(ValueError):
        dispatch('file.read', {'root': 'unknown', 'path': 'file'})


def test_file_delete_cannot_remove_a_managed_root():
    with pytest.raises(ValueError, match="managed root"):
        dispatch("file.delete", {"root": "captures", "path": "", "recursive": True})
