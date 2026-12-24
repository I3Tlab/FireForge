import json
import os
from uuid import uuid4

from gui import constants


def config_path(kind):
    paths = {"graph": constants.GRAPH_ORGANIZER_CONFIG,
             "subgraph": constants.SUBGRAPH_ORGANIZER_CONFIG,
             "compiled_subgraph": constants.COMPILED_SUBGRAPH_ORGANIZER_CONFIG}
    if kind not in paths:
        raise ValueError(f"Unknown organizer kind: {kind}")
    return paths[kind]


def read_config(kind):
    path = config_path(kind)
    if not os.path.exists(path):
        return {"sections": [], "assignments": {}}
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def save_config(kind, config):
    path = config_path(kind)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temporary = os.path.splitext(path)[0] + f".{uuid4().hex}.tmp"
    try:
        with open(temporary, "w", encoding="utf-8") as file:
            json.dump(config, file, indent=4)
            file.write("\n")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)


def get_sections(kind):
    config = read_config(kind)
    return sorted(set(config["sections"]) | set(config["assignments"].values()))


def get_category(kind, name):
    return read_config(kind)["assignments"].get(name)


def add_section(kind, section):
    section = section.strip()
    if not section:
        raise ValueError("Enter a section name.")
    config = read_config(kind)
    config["sections"] = sorted(set(get_sections(kind)) | {section})
    save_config(kind, config)
    return section


def rename_section(kind, old, new):
    new = new.strip()
    sections = get_sections(kind)
    if old not in sections:
        raise ValueError("Section no longer exists.")
    if not new:
        raise ValueError("Enter a section name.")
    if new == old:
        return
    if new in sections:
        raise ValueError("A section with that name already exists.")
    config = read_config(kind)
    config["sections"] = sorted(new if section == old else section for section in sections)
    config["assignments"] = {name: new if section == old else section
                             for name, section in config["assignments"].items()}
    save_config(kind, config)


def delete_section(kind, section):
    sections = get_sections(kind)
    if section not in sections:
        raise ValueError("Section no longer exists.")
    config = read_config(kind)
    config["sections"] = [name for name in sections if name != section]
    config["assignments"] = {name: category for name, category in config["assignments"].items()
                             if category != section}
    save_config(kind, config)


def set_category(kind, name, section):
    section = section.strip()
    config = read_config(kind)
    sections = set(get_sections(kind))
    if section:
        config["assignments"][name] = section
        sections.add(section)
    else:
        config["assignments"].pop(name, None)
    config["sections"] = sorted(sections)
    save_config(kind, config)


def rename_item(kind, old, new):
    config = read_config(kind)
    if old in config["assignments"]:
        config["assignments"][new] = config["assignments"].pop(old)
        save_config(kind, config)


def remove_item(kind, name):
    config = read_config(kind)
    if name in config["assignments"]:
        config["assignments"].pop(name)
        save_config(kind, config)


def group_items(kind, items):
    assignments = read_config(kind)["assignments"]
    groups = {}
    unorganized = []
    for name, item in items.items():
        section = assignments.get(name)
        if section:
            groups.setdefault(section, []).append(item)
        else:
            unorganized.append(item)
    return dict(sorted(groups.items())), unorganized
