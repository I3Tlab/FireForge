import pytest

from fireforge.logger.file.daemon import DaemonLogger


pytestmark = pytest.mark.core


def test_daemon_logger_appends_plain_text_and_keeps_stdout_silent(tmp_path, capsys):
    path = tmp_path / 'logs' / 'daemon.log'
    logger = DaemonLogger(path)
    logger('graph.read | duration=1.0ms', 'OK')
    logger.write('[   \x1b[32m\x1b[1mOK\x1b[0m   ] initialization\n')
    DaemonLogger(path)('failure', 'ERR')
    text = path.read_text(encoding='utf-8')
    assert '[OK] DAEMON: graph.read' in text
    assert '[   OK   ] initialization' in text
    assert '[ERR] DAEMON: failure' in text
    assert '\x1b' not in text
    assert capsys.readouterr().out == ''
