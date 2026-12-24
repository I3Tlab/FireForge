from fireforge.logger.stdout.init import InitLogger as FireForgeInitLogger
from fireforgekit.init.init import InitException


class InitLogger(FireForgeInitLogger):
    exception_type = InitException

    def __init__(self):
        super().__init__(label="FIREFORGEKIT")


initlogger = InitLogger()
