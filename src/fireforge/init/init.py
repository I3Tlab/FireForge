from pathlib import Path

from fireforge import constants

class InitException(RuntimeError):
    pass

def init_directories():
    directories = (
        constants.SAVE_PATH,
        constants.OUTPUT_DIR,
        constants.SUBGRAPH_OUTPUT_DIR,
        constants.SUGBRAPH_ENGINE_OUTPUT_DIR,
        constants.INPUT_DATA_PATH,
        constants.OUTPUT_DATA_PATH,
        constants.DEBUG_DIR,
        constants.LOGDUMP_PATH,
        constants.MANIFEST_DIR,
        constants.CUSTOM_DIR,
    )
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)


def init(*, check_port=True):
    init_directories()

    from fireforge.ipc.check import check_session
    from fireforge.logger.stdout.init import initlogger
    from fireforge.init.diagnostics import report_environment
    from fireforge.manifest.init import init_manifest
    from fireforge.init.preflight import check_engines

    initlogger.newln()
    initlogger("Inspect environment", "RUN")
    report_environment(initlogger, constants.ROOT)

    if check_port:
        initlogger.newln()
        with initlogger.handler("Verify environment port", progress=True):
            check_session()
        
    initlogger.newln()
    with initlogger.handler("Discover node library and subgraphs", progress=True):
        from fireforge.nodelib.registry import REGISTRY
        from fireforge.nodelib.palette import PALLETE
        from fireforge.subgraph.update import init_update_registry

        init_update_registry()


    initlogger.newln()
    with initlogger.handler("Reset session log files", progress=True):
        from fireforge.logger.file.init import init_logs

        init_logs()

    initlogger.newln()
    with initlogger.handler("Load custom nodes and palette placements", progress=True):
        init_manifest()

    # initlogger.newln()
    # check_engines(initlogger)
        
    initlogger.newln()
    with initlogger.handler("Start StateManager thread", progress=True):
        from fireforge import state_manager

        state_manager.init()

    return True
