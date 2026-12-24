#!/usr/bin/env python3
import argparse
import os

from setup_manifest import BUILTIN_USER, user_directory


def main(args=None):
    parser = argparse.ArgumentParser(description="Remove every registration from a user's manifest.")
    parser.add_argument("--user", default=BUILTIN_USER, metavar="UID", help="account to clear (default: %(default)s)")
    uid = parser.parse_args(args).user
    try:
        os.environ["FIREFORGE_USER_ROOT"] = str(user_directory(uid))  # read when fireforge is imported
    except ValueError as error:
        parser.error(str(error))

    from fireforge import constants
    from fireforge.manifest.api import empty_manifest, manifest_path, write_manifest

    write_manifest(constants.DEF_MNAME, empty_manifest(constants.DEF_MNAME))
    print(f"Cleared manifest: {manifest_path()}")


if __name__ == "__main__":
    main()
