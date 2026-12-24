import fireforge.constants as constants
from fireforge.filesystem.managers.graph_manager import GraphManager


class SubgraphManager(GraphManager):
    def __init__(self, directory=constants.SAVE_SUBGRAPH_PATH):
        super().__init__(directory, suffix=".ffsg")


subgraph_manager = SubgraphManager()
