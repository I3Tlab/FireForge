import os


USR = os.path.join(os.path.dirname(__file__), 'usr')

CONSOLE_GUI_LOG = os.path.join(USR, 'logs', 'console_gui_output.log')
ORGANIZER_CONFIG_DIR = os.path.join(USR, 'organizers')

GRAPH_ORGANIZER_CONFIG = os.path.join(ORGANIZER_CONFIG_DIR, 'graph_organizer.json')
SUBGRAPH_ORGANIZER_CONFIG = os.path.join(ORGANIZER_CONFIG_DIR, 'subgraph_organizer.json')
COMPILED_SUBGRAPH_ORGANIZER_CONFIG = os.path.join(ORGANIZER_CONFIG_DIR, 'compiled_subgraph_organizer.json')
ICON_PATH =  os.path.join(USR, "assets",  "fflogo.ico")