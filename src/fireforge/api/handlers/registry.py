from fireforge.api.handlers.graph import describe_node
from fireforge.api.registry import syscall
from fireforge.nodelib.registry import REGISTRY
from fireforge.state import state_manager
from fireforge.subgraph.update import update_registry


@syscall("registry.read")
@state_manager
def read():
    return {name: describe_node(REGISTRY[name]) for name in sorted(REGISTRY)}


@syscall("registry.refresh")
@state_manager
def refresh():
    update_registry()
    return read()
