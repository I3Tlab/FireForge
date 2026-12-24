from collections.abc import Mapping
from dataclasses import dataclass


@dataclass
class PortType:
    name: str
    dtype: str
    shape: tuple[int | None, ...] | None

    def __repr__(self):
        return f"{self.name}({self.dtype}, {self.shape})"

@dataclass
class Port:
    alias: str
    ptype: PortType | str
    
    def __repr__(self):
        return self.alias
    
class PortMap(Mapping):
    def __init__(self, *_ports: Port):
        self._ports = _ports
        self.ports = {}
        
        for port in _ports:
            self.ports[port.alias] = port
    
    def __repr__(self):
        return repr({alias: port.ptype for alias, port in self.items()})

    def __getitem__(self, alias):
        return self.ports[alias]

    def __iter__(self):
        return iter(self.ports)

    def __len__(self):
        return len(self.ports)


def port_type_name(ptype):
    return ptype.name if isinstance(ptype, PortType) else ptype
