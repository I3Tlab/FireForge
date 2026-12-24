import pytest

from fireforge.logger.stdout.init import InitLogger
from fireforge.init.init import InitException
from fireforge.logger.stdout.logger import StdoutLogger

pytestmark = pytest.mark.core


def test_quiet_initialization_preserves_errors_and_does_not_silence_other_loggers(capsys):
    logger = InitLogger()
    logger.verbose = False
    logger("hidden diagnostic")
    logger.newln()
    logger("visible warning", "WARN")
    logger("visible error", "ERR")
    InitLogger()("other logger diagnostic")
    output = capsys.readouterr().out
    assert "hidden diagnostic" not in output
    assert "visible warning" in output
    assert "visible error" in output
    assert "other logger diagnostic" in output


def test_terminal_output_and_blank_lines(capsys):
    logger = StdoutLogger(label="TEST")
    logger()
    logger("ready", "READY")
    logger.activity("compiling")
    output = capsys.readouterr().out
    assert output.startswith("\n")
    assert "TEST: ready\n" in output
    assert "READY" in output
    assert "TEST: compiling\n" in output
    assert "LOG" not in output


def test_initialization_wraps_errors_with_original_cause(capsys):
    logger = InitLogger()
    error = ValueError("invalid input")
    with pytest.raises(InitException, match="Load failed: ValueError: invalid input") as caught:
        with logger.handler("Load"):
            raise error
    assert caught.value.__cause__ is error
    assert "Load failed: ValueError: invalid input" in capsys.readouterr().out


def test_initialization_can_preserve_original_error(capsys):
    error = ValueError("invalid input")
    with pytest.raises(ValueError) as caught:
        with InitLogger().handler("Load", wrap_errors=False):
            raise error
    assert caught.value is error
    assert "Load: ValueError: invalid input" in capsys.readouterr().out


def test_initialization_handler_reports_progress_and_success(capsys):
    logger = InitLogger()
    with logger.handler("Load"):
        pass
    with logger.handler("Start", progress=True):
        pass
    output = capsys.readouterr().out
    assert "OK" in output
    assert "RUN" in output
    assert output.count("FIREFORGE: Load") == 1
    assert output.count("FIREFORGE: Start") == 1
