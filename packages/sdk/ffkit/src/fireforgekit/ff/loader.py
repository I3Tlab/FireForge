import os

from fireforge import (
    add_manifest_node_record,
    add_manifest_pallete_record,
    constants,
    node_name,
    rmv_manifest_node_record,
    rmv_manifest_pallete_record,
)


DEFAULT_PALLETE_SECTION = "Custom"

__all__ = [
    "DEFAULT_PALLETE_SECTION",
    "define_pallete_location",
    "load_node",
    "load_node_module",
    "manifest_name",
    "remove_pallete_location",
    "unload_node",
    "unload_node_module",
]


def manifest_name(mname):
    return constants.DEF_MNAME if mname is None else mname


def define_pallete_location(
    node,
    section=DEFAULT_PALLETE_SECTION,
    *,
    mname=None,
):
    return add_manifest_pallete_record(
        manifest_name(mname),
        section,
        node_name(node),
    )


def remove_pallete_location(
    node,
    section=DEFAULT_PALLETE_SECTION,
    *,
    mname=None,
):
    return rmv_manifest_pallete_record(
        manifest_name(mname),
        section,
        node_name(node),
    )


def load_node_module(
    path,
    section=DEFAULT_PALLETE_SECTION,
    *,
    mname=None,
):
    if section is None:
        raise ValueError("A palette section name is required.")
    node_path = os.path.realpath(os.fspath(path))
    return add_manifest_node_record(manifest_name(mname), node_path, section)


def unload_node_module(
    node,
    section=None,
    *,
    mname=None,
):
    name = node_name(node)
    selected_manifest = manifest_name(mname)

    return rmv_manifest_node_record(selected_manifest, name, remove_palette=True, section=section)


# Concise aliases for callers that treat each module as a single node.
load_node = load_node_module
unload_node = unload_node_module
