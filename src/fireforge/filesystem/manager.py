import os

from fireforge.state import state_manager


class Manager:
    def __init__(self, directory, suffix, condition=None):
        self.directory = directory
        self.suffix = suffix
        self.condition = condition

    @state_manager
    def path(self, name):
        root = os.path.realpath(self.directory)
        path = os.path.join(root, name)
        
        if self.suffix:
            path = path + self.suffix

        path = os.path.realpath(path)
        try:
            contained = os.path.commonpath((root, path)) == root
        except ValueError:
            contained = False
        if not contained:
            raise ValueError(f"Path escapes managed root: {name!r}")

        return path

    @state_manager
    def get_files(self):
        files = []
        for root, _, filenames in os.walk(self.directory):
            for filename in filenames:
                full_path = os.path.join(root, filename)
                
                _, suffix = os.path.splitext(filename)
                
                if self.suffix is not None and suffix != self.suffix:
                    continue
                             
                if self.condition is not None and not self.condition(full_path):
                    continue
                    
                rel_path = os.path.relpath(full_path, self.directory)
                files.append(rel_path)

        return sorted(files)

    @state_manager
    def rmv_file(self, name):
        os.remove(self.path(name))

    @state_manager
    def rename_file(self, old, new):
        old_path = self.path(old)
        new_path = self.path(new)
        
        os.rename(old_path, new_path)
