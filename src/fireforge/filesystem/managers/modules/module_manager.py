import ast

import fireforge.constants as constants
from fireforge.filesystem.manager import Manager


class ModuleManager(Manager):
    def __init__(self, directory=None):
        super().__init__(
            directory or constants.OUTPUT_DIR,
            suffix=".py",
            condition=self.is_fireforge_module,
        )

    def is_fireforge_module(self, path):
        try:
            with open(path, "r", encoding="utf-8") as file:
                tree = ast.parse(file.read(), filename=path)
        except (OSError, SyntaxError, UnicodeError):
            return False

        detected = None
        for statement in tree.body:
            if isinstance(statement, ast.Assign):
                if not any(
                    isinstance(target, ast.Name) and target.id == "FIREFORGE"
                    for target in statement.targets
                ):
                    continue
                detected = (
                    isinstance(statement.value, ast.Constant)
                    and statement.value.value is True
                )

            elif (
                isinstance(statement, ast.AnnAssign)
                and isinstance(statement.target, ast.Name)
                and statement.target.id == "FIREFORGE"
            ):
                detected = (
                    isinstance(statement.value, ast.Constant)
                    and statement.value.value is True
                )

        return detected is True

    @staticmethod
    def module_name(name):
        return name[:-3] if name.endswith(".py") else name

    def rmv_file(self, name):
        super().rmv_file(self.module_name(name))

    def rename_file(self, old, new):
        super().rename_file(self.module_name(old), self.module_name(new))

module_manager = ModuleManager()
