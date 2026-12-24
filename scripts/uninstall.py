#!/usr/bin/env python3

import subprocess
import sys


def main():
    return subprocess.call([
        sys.executable, "-m", "pip", "uninstall", "-y",
        "gui", "fireforgedev", "fireforgekit", "fireforge", "fireforgeserver",
    ])


if __name__ == "__main__":
    raise SystemExit(main())
