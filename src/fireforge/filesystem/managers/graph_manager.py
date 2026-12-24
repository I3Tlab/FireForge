import fireforge.constants as constants
from fireforge.filesystem.manager import Manager


class GraphManager(Manager):
    def __init__(self, directory=constants.SAVE_PATH, suffix=".ffg"):
        super().__init__(directory, suffix=suffix)


graph_manager = GraphManager()
