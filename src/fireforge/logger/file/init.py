from fireforge import constants
from fireforge.logger.stdout.init import initlogger


LOGS = [
    constants.SERVER_LOG,
    constants.CLIENT_LOG,
    constants.COMPILATION_LOG,
    constants.SUBGRAPH_COMPILATION_LOG,
    constants.VALIDATION_LOG
]


def init_logs():
    for log in LOGS:
        with initlogger.handler(f"Init log: {log}", wrap_errors=False):
            with open(log, "w"):
                pass
