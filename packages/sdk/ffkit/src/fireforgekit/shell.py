import cmd
import os
import shlex
from pathlib import Path

from fireforge import constants
from fireforge.manifest.api import read_manifest

from fireforgekit.ff.loader import load_node_module, unload_node_module
from fireforgekit.ff import list_engines, load_engine_module, unload_engine_module


class FireForgeKitShell(cmd.Cmd):
    intro = None

    @staticmethod
    def _split_args(argument):
        lexer = shlex.shlex(argument, posix=os.name != "nt")
        lexer.whitespace_split = True
        lexer.commenters = ""

        args = []
        for token in lexer:
            if (
                len(token) >= 2
                and token[0] == token[-1]
                and token[0] in "\"'"
            ):
                token = token[1:-1]

            args.append(token)

        return args

    def run_commands(self, commands):
        """Reuse the existing handlers, with no prompt and no interactive loop."""
        for command in commands:
            if not command.strip() or command.lstrip().startswith("#"):
                continue
            self._command_failed = False
            try:
                stop = self.onecmd(command)
            except Exception as error:
                self._write_error(str(error))
                stop = False
            if self._command_failed:
                return 1
            if stop:
                break
        return 0

    def _write_error(self, message):
        self._command_failed = True
        self.stdout.write(f"ffkit: {message}\n")

    def _resolve_path(self, path):
        return Path(os.path.expandvars(os.path.expanduser(path))).resolve()

    def emptyline(self):
        pass

    def do_load(self, argument):
        """load node <path> [section]
        load engine <path> <name>

        Register every node in a Python module. The palette section defaults
        to 'Custom'. Quote paths or section names containing spaces.
        """
        try:
            args = self._split_args(argument)
        except ValueError as error:
            self._write_error(str(error))
            return

        if args and args[0].casefold() == "engine":
            self._load_engine(args[1:])
            return

        if not args or args[0].casefold() != "node" or len(args) not in (2, 3):
            self._write_error(
                "usage: load node <path> [section] | load engine <path> <name>"
            )
            return

        args = args[1:]
        node_path = self._resolve_path(args[0])
        section = args[1] if len(args) == 2 else "Custom"

        try:
            node_names = load_node_module(node_path, section)
        except Exception as error:
            self._write_error(
                f"could not load {node_path}: {error}"
            )
            return

        loaded = ", ".join(node_names)

        self.stdout.write(
            f"Registered {loaded} in {section!r}.\n"
        )

    def do_unload(self, argument):
        """unload node <node-name> [section]
        unload engine <name>
        """
        try:
            args = self._split_args(argument)
        except ValueError as error:
            self._write_error(str(error))
            return

        if args and args[0].casefold() == "engine":
            self._unload_engine(args[1:])
            return

        if not args or args[0].casefold() != "node" or len(args) not in (2, 3):
            self._write_error(
                "usage: unload node <node-name> [section] | unload engine <name>"
            )
            return

        args = args[1:]
        node_name = args[0]
        section = args[1] if len(args) == 2 else None

        try:
            removed = unload_node_module(
                node_name,
                section,
            )
        except Exception as error:
            self._write_error(
                f"could not unload {node_name!r}: {error}"
            )
            return

        if removed:
            location = (
                "all palette sections"
                if section is None
                else repr(section)
            )

            self.stdout.write(
                f"Unloaded {node_name!r} from {location}.\n"
            )
        else:
            self.stdout.write(
                f"No manifest record found for {node_name!r}.\n"
            )

    def _load_engine(self, args):
        if len(args) != 2:
            self._write_error(
                "usage: load engine <path> <name>"
            )
            return

        try:
            source = self._resolve_path(args[0])
            load_engine_module(
                source,
                args[1],
            )
        except Exception as error:
            self._write_error(
                f"could not load engine {args[1]!r}: {error}"
            )
            return

        self.stdout.write(
            f"Registered engine {args[1]!r}.\n"
        )

    def _unload_engine(self, args):
        if len(args) != 1:
            self._write_error(
                "usage: unload engine <name>"
            )
            return

        try:
            removed = unload_engine_module(args[0])
        except Exception as error:
            self._write_error(
                f"could not unload engine {args[0]!r}: {error}"
            )
            return

        if removed:
            self.stdout.write(
                f"Unloaded engine {args[0]!r}.\n"
            )
        else:
            self.stdout.write(
                f"No engine registration found for {args[0]!r}.\n"
            )

    def do_list(self, argument):
        """list nodes|engines: Show registered names and source paths."""
        try:
            args = self._split_args(argument)
            if len(args) != 1 or args[0].casefold() not in {"nodes", "engines"}:
                self._write_error("usage: list nodes|engines")
                return

            kind = args[0].casefold()
            if kind == "nodes":
                records = read_manifest(constants.DEF_MNAME, create=False)["registered_nodes"]
            else:
                records = list_engines()
        except Exception as error:
            self._write_error(f"could not list registrations: {error}")
            return

        if not records:
            self.stdout.write(f"No {kind} registered.\n")
        for name, source in sorted(records.items()):
            self.stdout.write(f"{name}: {source}\n")


    def default(self, line):
        command = line.split(maxsplit=1)[0]
        self._write_error(f"unknown command: {command}")
