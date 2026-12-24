import argparse
from pathlib import Path
import os
import shlex
import subprocess

from fireforge import constants

from .shell import FireForgeKitShell


def select_account(uid):
    # Without --user, keep an account chosen by FIREFORGE_USER_ROOT; otherwise use the built-in one.
    if uid is None:
        if constants.USR != constants.USER_BASE:
            return
        uid = constants.BUILTIN_UID
    base = Path(constants.USER_BASE).resolve()
    directory = (base / uid).resolve()
    if directory.parent != base or not directory.is_dir():
        raise ValueError(f"No account folder for {uid!r} in {base}")
    constants.MANIFEST_DIR = str(directory / "manifests")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="ffkit", description="Run commands and exit.")
    parser.add_argument("--user", metavar="UID",
                        help=f"Account to change; give it before the command (default: {constants.BUILTIN_UID})")
    batch = parser.add_mutually_exclusive_group()
    batch.add_argument("-c", "--command", action="append", dest="commands",
                       help="Execute a command; repeat for a batch that stops on failure")
    batch.add_argument("-f", "--file", type=Path, help="Read one command per line from a UTF-8 script")
    parser.add_argument("args", nargs=argparse.REMAINDER, help="Command and its arguments")
    options = parser.parse_args(argv)
    if options.args and (options.commands is not None or options.file is not None):
        parser.error("use a direct command, -c, or --file, not a combination")
    if not options.args and options.commands is None and options.file is None:
        parser.print_help()
        return 0
    try:
        select_account(options.user)
        if options.file is not None:
            commands = options.file.read_text(encoding="utf-8-sig").splitlines()
        elif options.commands is not None:
            commands = options.commands
        else:
            args = options.args
            if args[0] == "--":
                args = args[1:]
            commands = [subprocess.list2cmdline(args) if os.name == "nt" else shlex.join(args)]
        return FireForgeKitShell().run_commands(commands)
    except KeyboardInterrupt:
        return 130
    except Exception as error:
        parser.exit(1, f"ffkit: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
