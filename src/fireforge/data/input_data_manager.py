import os 

import fireforge.constants as constants

from fireforge.filesystem.manager import Manager


class InputDataManager(Manager):
    def __init__(self, directory=constants.INPUT_DATA_PATH):
        super().__init__(directory, suffix=None, condition=None)
        

input_data_manager = InputDataManager()