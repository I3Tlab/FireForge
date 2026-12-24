import importlib.util
import os

from pathlib import Path

import fireforge.constants as constants
from fireforge.filesystem.manager import Manager
from fireforge.subgraph.update import update_registry


class SubgraphModuleManager(Manager):
    def __init__(self, directory=None):
        super().__init__(directory or constants.SUBGRAPH_OUTPUT_DIR, suffix=".py")

    def get_files(self):
        modules = {}
        
        files = super().get_files()

        for nodefile in files:
            path = Path(os.path.join(self.directory, nodefile))

            spec = importlib.util.spec_from_file_location(path.stem, path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            
            for obj in vars(module).values():
                if isinstance(obj, type):
                    if getattr(obj, 'NAME', None) == 'base' or not hasattr(obj, 'SUBGRAPH'):
                        continue
                    
                    modules[nodefile] = (obj.__name__, getattr(obj, 'NAME', None))
        
        return modules

    @staticmethod
    def module_name(name):
        return name[:-3] if name.endswith(".py") else name
                
    def rmv_file(self, module_path):
        super().rmv_file(self.module_name(module_path))
        update_registry()

    def rename_file(self, old, new):
        super().rename_file(self.module_name(old), self.module_name(new))
        update_registry()


subgraph_module_manager = SubgraphModuleManager()
