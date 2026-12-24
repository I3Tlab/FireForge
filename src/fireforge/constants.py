import os

IPC_HOST = '127.0.0.1'
IPC_PORT = 65432
MASTER_PORT = 65431

ROOT = os.path.dirname(__file__)
USER_BASE = os.path.join(ROOT, 'usr')
ACCOUNTS_PATH = os.path.join(USER_BASE, 'accounts.json')
BUILTIN_UID = 'master'
BUILTIN_PASSWORD = 'master'
USR = os.path.abspath(os.environ.get("FIREFORGE_USER_ROOT", USER_BASE))

def set_project_name(name):
    from fireforge.state import state
    state.set_project_name(name)

VERSION = "1.0.0"


INPUT_DATA_PATH = os.path.join(USR, 'data', 'input')
OUTPUT_DATA_PATH = os.path.join(USR, 'data', 'output')

OUTPUT_DIR = os.path.join(USR, 'compiled')

NODE_DIR = os.path.abspath(os.path.join(ROOT, 'nodelib'))
CUSTOM_DIR = os.path.join(USR, 'custom')

SAVE_SUBGRAPH_PATH = os.path.join(USR, 'subgraphs')
SUBGRAPH_OUTPUT_DIR = os.path.join(SAVE_SUBGRAPH_PATH, 'compiled')
SUGBRAPH_ENGINE_OUTPUT_DIR = os.path.join(SAVE_SUBGRAPH_PATH, 'engines')

GLOBAL_TEMPLATE_PATH = os.path.join(ROOT, 'templates')
TEMPLATE_PATH = os.path.join(ROOT, 'templates', 'templates')
DEFAULT_TEMPLATE = 'template_2d_volume.py'
SUBGRAPH_TEMPLATE_PATH = os.path.join(ROOT, 'templates', 'sgtemplates')

SAVE_PATH = os.path.join(USR, 'graphs')

DEBUG_DIR = os.path.abspath(os.path.join(USR, 'debug'))
LOG_PATH = os.path.join(USR, 'logs')
DAEMON_LOG = os.path.join(LOG_PATH, 'daemon.log')

SERVER_LOG = os.path.join(LOG_PATH, 'server_output.log')
CLIENT_LOG = os.path.join(LOG_PATH, 'client_output.log')
COMPILATION_LOG = os.path.join(LOG_PATH, 'graph_compilation.log')
SUBGRAPH_COMPILATION_LOG = os.path.join(LOG_PATH, 'subgraph_compilation.log')
VALIDATION_LOG = os.path.join(LOG_PATH, 'validation.log')

LOGDUMP_PATH = os.path.join(LOG_PATH, 'logdumps')

MANIFEST_DIR = os.path.join(USR, 'manifests')
DEF_MNAME = 'manifest.ffm'

KITABBREV = '($kit)'
