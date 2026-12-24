from fireforge import state_manager
from fireforge.init.init import init
from fireforge.ipc.daemon import init_daemon
from fireforge.ipc.master import MasterDaemon


def start():
    return MasterDaemon().run()

def start_daemon(*, host=None, port=None, on_ready=None, uid=None, master_port=None):
    try:
        init(check_port=False)
        return init_daemon(host=host, port=port, on_ready=on_ready,
                           uid=uid, master_port=master_port)
    finally:
        state_manager.shutdown()
