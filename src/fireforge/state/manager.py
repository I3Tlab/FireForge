from concurrent.futures import ThreadPoolExecutor
from functools import wraps
import threading

class StateManager:
    def __init__(self, state=None):
        self.state = state
        self._executor = None
        self._thread_id = None

    def __call__(self, method):
        if not callable(method):
            raise TypeError("StateManager requires a callable")

        @wraps(method)
        def run(*args, **kwargs):
            if self._executor is None:
                raise RuntimeError("StateManager is not initialized; call init() first")
            if threading.get_ident() == self._thread_id:
                return method(*args, **kwargs)
            return self._executor.submit(method, *args, **kwargs).result()
        return run

    @property
    def is_initialized(self):
        return self._executor is not None

    def init(self):
        if self._executor is not None:
            return
        self._executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="fireforge-state"
        )
        self._thread_id = self._executor.submit(threading.get_ident).result()

    def shutdown(self):
        if self._executor is not None:
            self._executor.shutdown(wait=True)
            self._executor = None
            self._thread_id = None

    def set_project_name(self, name):
        @self
        def apply():
            self.state.set_project_name(name)
        apply()

    def set_subgraph_mode(self, enabled):
        @self
        def apply():
            if self.state.graph is not None and self.state.graph.is_subgraph != bool(enabled):
                self.state.graph.is_subgraph = bool(enabled)
                self.state.project_path = None
        apply()

    def set_project(self, graph, project_name=None, node_pos=None, project_path=None):
        @self
        def apply():
            self.state.graph = graph
            self.set_project_name(project_name)
            self.state.node_pos = {} if node_pos is None else node_pos
            self.state.project_path = project_path
        apply()


state_manager = StateManager()
