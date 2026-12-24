import copy

from .manager import state_manager


class State:
    def __init__(self):
        self._graph = None
        self.project_name = None
        self.project_path = None
        
        self.SERVER_PROCESS = None
        self.PORT = None
        
        self.node_pos = {}

    @property
    def graph(self):
        return self._graph

    @graph.setter
    @state_manager
    def graph(self, value):
        self._graph = value

    @state_manager
    def get_project_name(self):
        return self.project_name

    @state_manager
    def set_project_name(self, name):
        if name != self.project_name:
            self.project_path = None
        self.project_name = name

    @state_manager
    def read(self, name):
        value = self.project_name if name == 'PROJECT_NAME' else getattr(self, name)
        return copy.deepcopy(value) if isinstance(value, (dict, list)) else value


state = State()
