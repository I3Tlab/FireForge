from .state import State, state
from .manager import StateManager, state_manager

state_manager.state = state

__all__ = ["State", "StateManager", "state", "state_manager"]
