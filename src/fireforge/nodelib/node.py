from fireforge.nodelib.param import ParamMap
from fireforge.nodelib.port.port import PortMap
from fireforge.state import state_manager

class Node:
    NAME = "base"

    INPUTS = PortMap()
    OUTPUTS = PortMap()
    
    PARAMS = ParamMap()

    OPERATION = None

    def __init__(self):
        for name, field in self.PARAMS.items():
            self.set_param(name, field.default)

    def get_params(self):
        return {name: getattr(self, name) for name in self.PARAMS}

    @state_manager
    def set_param(self, name, value):
        if name not in self.PARAMS:
            raise ValueError(f"Unknown parameter {name!r} for node {self.NAME!r}.")
        setattr(self, name, value)

    @state_manager
    def set_params(self, **values):
        for name in values:
            if name not in self.PARAMS:
                raise ValueError(f"Unknown parameter {name!r} for node {self.NAME!r}.")
        for name, value in values.items():
            self.set_param(name, value)

    def compile(self, input_vars, output_vars):
        return self.OPERATION.compile(
            input_vars,
            output_vars,
            self.get_params()
        )
