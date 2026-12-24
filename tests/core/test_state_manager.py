import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from fireforge.state import State, StateManager, state_manager


pytestmark = pytest.mark.core


def test_operations_run_in_order_on_one_independent_thread():
    manager = StateManager(State())
    manager.init()
    entered = threading.Event()
    release = threading.Event()
    calls = []

    def first(value, *, label):
        entered.set()
        assert release.wait(5)
        calls.append((value, label, threading.get_ident()))
        return value

    try:
        with ThreadPoolExecutor(max_workers=2) as callers:
            one = callers.submit(manager(first), 1, label="first")
            assert entered.wait(5)
            two = callers.submit(manager(first), 2, label="second")
            assert not two.done()
            release.set()
            assert one.result(timeout=5) == 1
            assert two.result(timeout=5) == 2
        assert [call[:2] for call in calls] == [(1, "first"), (2, "second")]
        assert calls[0][2] == calls[1][2] != threading.get_ident()
    finally:
        release.set()
        manager.shutdown()


def test_failed_operation_preserves_exception_and_worker_continues():
    manager = StateManager(State())
    manager.init()

    def fail():
        raise ValueError("invalid graph operation")

    try:
        with pytest.raises(ValueError, match="invalid graph operation"):
            manager(fail)()
        values = []
        manager(values.append)("node")
        assert values == ["node"]
        with pytest.raises(TypeError, match="callable"):
            manager(None)()
    finally:
        manager.shutdown()


def test_operations_finish_before_return_and_shutdown_rejects_new_operations():
    manager = StateManager(State())
    manager.init()
    values = []
    results = [manager(values.append)(value) for value in range(10)]
    manager.shutdown()
    assert values == list(range(10))
    assert results == [None] * 10
    with pytest.raises(RuntimeError, match="not initialized"):
        manager(values.append)(10)


def test_init_starts_worker_once_and_can_restart_after_shutdown():
    manager = StateManager(State())
    existing_threads = set(threading.enumerate())
    with pytest.raises(RuntimeError, match="call init"):
        manager(threading.get_ident)()
    manager.shutdown()
    try:
        manager.init()
        workers = set(threading.enumerate()) - existing_threads
        assert len(workers) == 1
        worker, = workers
        assert worker.is_alive()
        assert worker.name.startswith("fireforge-state")
        manager.init()
        assert manager(threading.get_ident)() == worker.ident
        manager.shutdown()
        assert not worker.is_alive()
        manager.init()
        assert manager(lambda: "restarted")() == "restarted"
    finally:
        manager.shutdown()


@pytest.mark.parametrize("fails", [False, True])
def test_daemon_start_shuts_down_worker_on_exit(monkeypatch, fails):
    from fireforge.init import start

    manager = StateManager(State())
    monkeypatch.setattr(start, "state_manager", manager)
    def initialize(*, check_port):
        assert check_port is False
        manager.init()

    monkeypatch.setattr(start, "init", initialize)

    def run_daemon(**options):
        assert manager(lambda: "ready")() == "ready"
        if fails:
            raise ValueError("daemon failed")
        return 0

    monkeypatch.setattr(start, "init_daemon", run_daemon)
    if fails:
        with pytest.raises(ValueError, match="daemon failed"):
            start.start_daemon()
    else:
        assert start.start_daemon() == 0
    with pytest.raises(RuntimeError, match="not initialized"):
        manager(lambda: None)()


def test_nested_operations_do_not_deadlock():
    manager = StateManager(State())
    manager.init()
    try:
        worker = manager(threading.get_ident)()
        assert manager(lambda: manager(threading.get_ident)())() == worker
    finally:
        manager.shutdown()


def test_graph_assignment_runs_on_shared_worker():
    assignments = []

    class TrackedState(State):
        def __setattr__(self, name, value):
            if name == "_graph":
                assignments.append(threading.get_ident())
            super().__setattr__(name, value)

    session = TrackedState()
    assignments.clear()
    graph = object()
    session.graph = graph
    worker = state_manager(threading.get_ident)()
    assert session.graph is graph
    assert assignments == [worker]
    assert worker != threading.get_ident()
