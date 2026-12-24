from pathlib import Path
import platform
import sys

from fireforge.manifest.api import manifest_path


def report_environment(logger, package_root):
    logger.detail("Python", platform.python_version())
    logger.detail("Interpreter", sys.executable)
    logger.detail("Platform", f"{platform.system()} / {platform.machine()}")
    logger.detail("Package root", package_root)
    logger.detail("Working directory", Path.cwd())


def report_manifest(logger, manifest, mname):
    path = Path(manifest_path(mname))
    logger.detail("Manifest", path)

    for field, label in (("registered_nodes", "Node"), ("registered_engines", "Engine")):
        records = manifest[field]
        logger.detail(f"Registered {label.lower()}s", len(records))
        for name, value in sorted(records.items()):
            if not isinstance(value, str) or not value:
                logger(f"  {label} {name!r}: invalid source path {value!r}", "WARN")
                continue
            source = Path(value)
            if not source.is_absolute():
                source = path.parent / source
            try:
                present = source.is_file() if label == "Node" else source.exists()
            except OSError:
                present = False
            if not present:
                logger(f"  {label} {name} -> {source} [source missing]", "WARN")
            else:
                state = "registered; imported on demand" if label == "Engine" else "registered"
                logger(f"  {label} {name} -> {source} [{state}]", "INFO")

    sections = manifest["pallete_positions"]
    for section, nodes in sorted(sections.items()):
        if not isinstance(nodes, list):
            logger(f"  Palette / {section}: invalid node list", "WARN")
        else:
            logger.detail(f"Palette / {section}", f"{len(nodes)} nodes")
