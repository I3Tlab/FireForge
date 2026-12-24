import importlib
from unittest.mock import Mock, call

import dearpygui.dearpygui as dpg
import pytest


pytestmark = pytest.mark.core


@pytest.fixture
def dialog(monkeypatch):
    module = importlib.import_module('gui.init.login')
    dpg.create_context()
    monkeypatch.setattr(dpg, 'get_viewport_client_width', lambda: 1200)
    monkeypatch.setattr(dpg, 'get_viewport_client_height', lambda: 800)
    monkeypatch.setattr(dpg, 'is_dearpygui_running', lambda: True)
    monkeypatch.setattr(dpg, 'set_primary_window', Mock())
    connection = Mock()
    factory = Mock(return_value=connection)
    monkeypatch.setattr(module, 'FireForgeClient', factory)
    yield module, connection, factory
    dpg.destroy_context()


def test_dialog_logs_in_with_masked_password(dialog, monkeypatch):
    module, connection, factory = dialog

    def frame():
        assert dpg.get_item_configuration('login_pwd')['password'] is True
        dpg.set_value('login_uid', 'bob')
        dpg.set_value('login_pwd', 'test')
        dpg.get_item_callback('login_submit')()
        assert dpg.get_value('login_pwd') == ''

    monkeypatch.setattr(dpg, 'render_dearpygui_frame', frame)
    assert module.login('127.0.0.1', 65431) is connection
    factory.assert_called_once_with(host='127.0.0.1', master_port=65431)
    connection.login.assert_called_once_with('bob', 'test')
    assert not dpg.does_item_exist('login_window')


def test_dialog_shows_error_and_allows_retry(dialog, monkeypatch):
    module, connection, _ = dialog
    connection.login.side_effect = [RuntimeError('Invalid UID or password.'), None]
    attempts = []

    def frame():
        dpg.set_value('login_uid', 'bob')
        dpg.set_value('login_pwd', 'wrong' if not attempts else 'correct')
        dpg.get_item_callback('login_submit')()
        if not attempts:
            assert dpg.get_value('login_status') == 'Invalid UID or password.'
            assert dpg.get_item_configuration('login_submit')['enabled'] is True
        attempts.append(True)

    monkeypatch.setattr(dpg, 'render_dearpygui_frame', frame)
    assert module.login('127.0.0.1', 65431) is connection
    assert connection.login.call_args_list == [call('bob', 'wrong'), call('bob', 'correct')]


def test_closing_application_does_not_configure_a_connection(dialog, monkeypatch):
    module, connection, _ = dialog
    monkeypatch.setattr(dpg, 'is_dearpygui_running', lambda: False)
    assert module.login('127.0.0.1', 65431) is None
    connection.login.assert_not_called()


def test_cancelled_login_does_not_load_editor(monkeypatch):
    from gui import main

    monkeypatch.setattr(main, 'login', Mock(return_value=None))
    initialize = Mock()
    monkeypatch.setattr(main, 'init', initialize)
    monkeypatch.setattr(main, 'apply_global_theme', Mock())
    for name in ('create_viewport', 'setup_dearpygui', 'show_viewport'):
        monkeypatch.setattr(dpg, name, Mock())
    main.run()
    initialize.assert_not_called()
