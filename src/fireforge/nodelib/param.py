from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

@dataclass
class Field(Mapping):
    name: str
    ptype: str
    default: Any
    options: Sequence[Any] | None = None
    
    def __repr__(self):
        return self.name

    def __getitem__(self, key):
        if key == "type":
            return self.ptype
        if key == "default":
            return self.default
        if key == "options" and self.options is not None:
            return self.options
        raise KeyError(key)

    def __iter__(self):
        yield "type"
        yield "default"
        if self.options is not None:
            yield "options"

    def __len__(self):
        return 2 + (self.options is not None)
    
class ParamMap(Mapping):
    def __init__(self, *_params: Field):
        self._params = _params
        
        self.params = {}
        
        for param in _params:
            self.params[param.name] = param
    
    def __repr__(self):
        return repr({name: dict(param) for name, param in self.items()})

    def __getitem__(self, name):
        return self.params[name]

    def __iter__(self):
        return iter(self.params)

    def __len__(self):
        return len(self.params)
