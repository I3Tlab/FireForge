from fireforge.api.client import project as project_api

from gui.engine.console.console import log
from gui.engine.neditor.render import refresh_node_params, rebuild_node_editor


def on_validate():
    project_name = project_api.info()["name"]
    if not project_name:
        log("No project loaded. Please load / save your project before validating.", "ERR")
        return
    
    rebuild_node_editor()
    refresh_node_params()
    
    project_api.validate(verbose=True)

    log(f"Graph '{project_name}' successfully validated. View validation logs in logviewer", "OK")

