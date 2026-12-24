#!/usr/bin/env python3

import subprocess
import sys
from pathlib import Path


def main():
    root_dir = Path(__file__).resolve().parent.parent
    package_dirs = [root_dir / path for path in (
        "packages/core/server", ".", "packages/sdk/ffkit", "packages/sdk/ffdev",
        "packages/clients/gui",
    )]

    for package in package_dirs:
        if not (package / "pyproject.toml").is_file():
            print(f"Package definition not found: {package}")
            return 1

    print("Installing FireForgeServer, FireForge, FireForgeKit, FireForgeDev, and GUI ...")
    for package in package_dirs:
        print(f"Installing: {package.relative_to(root_dir)}")
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "-e", str(package), "--no-deps"],
                           check=True)
        except subprocess.CalledProcessError:
            print(f"Error: Failed to install {package.name}")
            return 1

    print("Registering the bundled nodes for the built-in account")
    setup = root_dir / "scripts" / "manifest" / "setup_manifest.py"
    try:
        subprocess.run([sys.executable, str(setup)], check=True)
    except subprocess.CalledProcessError:
        print("Error: Failed to write the node manifest")
        return 1

    print("Installation finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
