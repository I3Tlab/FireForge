import fireforge.constants as constants

from fireforge.filesystem.manager import Manager


class OutputDataManager(Manager):
    def __init__(self, directory=constants.OUTPUT_DATA_PATH):
        super().__init__(directory, suffix=None, condition=None)
        

output_data_manager = OutputDataManager()