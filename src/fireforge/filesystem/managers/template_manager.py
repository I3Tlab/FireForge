import os
import fireforge.constants as constants
from fireforge.filesystem.manager import Manager


class TemplateManager(Manager):
    def __init__(self, directory=None):
        super().__init__(directory, suffix=".py")


global_template_manager = TemplateManager(directory=constants.GLOBAL_TEMPLATE_PATH)
template_manager = TemplateManager(directory=constants.TEMPLATE_PATH)
sg_template_manager = TemplateManager(directory=constants.SUBGRAPH_TEMPLATE_PATH)
