#!/usr/bin/env python3
import argparse
import os
from pathlib import Path

USERS = Path(__file__).resolve().parents[2] / "src" / "fireforge" / "usr"
BUILTIN_USER = "master"


def user_directory(uid):
    directory = (USERS / uid).resolve()
    if not uid or directory.parent != USERS.resolve():
        raise ValueError(f"Invalid user: {uid!r}")
    return directory


def custom_projects(uid):
    # Projects bundled with the built-in account, then the user's own; a user's project replaces a bundled
    # one of the same name.
    projects = {}
    for owner in dict.fromkeys((BUILTIN_USER, uid)):
        for engine in sorted((USERS / owner / "custom").glob("*/engine")):
            projects[engine.parent.name] = engine.parent
    return projects


def register(projects):
    from fireforge import constants
    from fireforge.manifest.api import read_manifest, write_manifest
    from fireforgekit import load_engine_module, load_node_module

    # Forget earlier registrations of these projects, wherever they pointed; keep all others.
    manifest = read_manifest(constants.DEF_MNAME)
    aliases = {name: name.lower().replace("-", "_") for name in projects}
    nodes = {node: path for node, path in manifest["registered_nodes"].items()
             if Path(path.replace("\\", "/")).parent.name not in projects}
    dropped = set(manifest["registered_nodes"]) - set(nodes)
    manifest["registered_nodes"] = nodes
    manifest["registered_engines"] = {alias: path for alias, path in manifest["registered_engines"].items()
                                      if alias not in aliases.values()}
    sections = {section: [node for node in entries if node not in dropped]
                for section, entries in manifest["pallete_positions"].items()}
    manifest["pallete_positions"] = {section: entries for section, entries in sections.items() if entries}
    write_manifest(constants.DEF_MNAME, manifest)

    for name, project in sorted(projects.items()):
        load_engine_module(project / "engine", aliases[name])
        for path in sorted(project.glob("*.py")):
            if path.name != "__init__.py":
                load_node_module(path, name.replace("_", "-"))


def main(args=None):
    parser = argparse.ArgumentParser(
        description="Write a user's manifest: the bundled nodes plus the projects in that user's custom/ folder. "
                    "Paths are absolute, so run it once per user after installing or moving FireForge.")
    parser.add_argument("--user", default=BUILTIN_USER, metavar="UID", help="account to set up (default: %(default)s)")
    uid = parser.parse_args(args).user
    try:
        directory = user_directory(uid)
    except ValueError as error:
        parser.error(str(error))

    os.environ["FIREFORGE_USER_ROOT"] = str(directory)  # read when fireforge is imported
    projects = custom_projects(uid)
    register(projects)
    print(f"Registered {', '.join(sorted(projects))} for {uid}: {directory / 'manifests' / 'manifest.ffm'}")


if __name__ == "__main__":
    main()
