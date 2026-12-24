import dearpygui.dearpygui as dpg

from fireforge.api.client import file as file_api
from fireforge.api.client import registry as registry_api
from gui.filesystem import organizer
from gui.engine.neditor.pallete import rebuild_pallete
from gui.api.window import FireForgeWindow
from gui.engine.console.console import log
from gui.engine.managers.graph_manager import rebuild_graph_manager_panel
from gui.engine.managers.subgraph_manager import rebuild_subgraph_manager_panel


ORGANIZER_WINDOW = FireForgeWindow("organizer_window", height=560, width=850, center=True)
INPUT_THEME = "organizer_input_theme"
FILE_ROOTS = {"graph": "graphs", "subgraph": "subgraphs"}


def on_add_section(sender, app_data, kind):
    try:
        organizer.add_section(kind, dpg.get_value(f"organizer_{kind}_section_name"))
    except (OSError, ValueError) as error:
        log(f"Could not add section: {error}", "ERR")
        return
    dpg.set_value(f"organizer_{kind}_section_name", "")
    rebuild_organizer_tab(kind)


def on_rename_section(sender, app_data, target):
    kind, section, input_item = target
    try:
        organizer.rename_section(kind, section, dpg.get_value(input_item))
    except (OSError, ValueError) as error:
        log(f"Could not rename section: {error}", "ERR")
        return
    refresh_organizer(kind)


def on_delete_section(sender, app_data, target):
    kind, section = target
    try:
        organizer.delete_section(kind, section)
    except (OSError, ValueError) as error:
        log(f"Could not delete section: {error}", "ERR")
        return
    refresh_organizer(kind)


def drop_graph_callback(kind, section):
    def callback(sender, graph, drop_data):
        on_drop_graph(sender, graph, target=(kind, section))
        
    return callback


def on_drop_graph(sender, graph, user_data=None, *, target):
    kind, section = target
    try:
        organizer.set_category(kind, graph, section)
    except (OSError, ValueError) as error:
        log(f"Could not organize graph: {error}", "ERR")
        return
    refresh_organizer(kind)


def refresh_organizer(kind):
    rebuild_organizer_tab(kind)
    if kind == "compiled_subgraph":
        if dpg.does_item_exist("pallete_panel"):
            rebuild_pallete()
        return
    panel = f"{kind}_manager_panel"
    if dpg.does_item_exist(panel):
        rebuild = rebuild_graph_manager_panel if kind == "graph" else rebuild_subgraph_manager_panel
        rebuild()


def add_draggable_graph(kind, graph):
    name = registry_api.read()[graph]["class_name"] if kind == "compiled_subgraph" else graph.rsplit(".", 1)[0]
    with dpg.group():
        button = dpg.add_button(label=name, width=-1, height=32)
        with dpg.drag_payload(parent=button, drag_data=graph, payload_type=f"organizer_{kind}"):
            dpg.add_text(name)


def rebuild_organizer_tab(kind):
    content = f"organizer_{kind}_content"
    if dpg.does_item_exist(content):
        dpg.delete_item(content)
    if kind == "compiled_subgraph":
        names = [name for name, node in registry_api.read().items() if node["is_subgraph"]]
    else:
        suffix = ".ffg" if kind == "graph" else ".ffsg"
        names = [entry["name"] for entry in file_api.list_files(FILE_ROOTS[kind])
                 if not entry["is_dir"] and entry["name"].endswith(suffix)]
    organized, unorganized = organizer.group_items(kind, {name: name for name in names})
    sections = organizer.get_sections(kind)
    with dpg.group(tag=content, parent=f"organizer_{kind}_tab", horizontal=True):
        with dpg.child_window(width=390, height=-1):
            dpg.add_text("Sections")
            with dpg.group(horizontal=True):
                dpg.add_input_text(tag=f"organizer_{kind}_section_name", hint="New section",
                                   width=255, on_enter=True, callback=on_add_section, user_data=kind)
                dpg.add_button(label="Add Section", callback=on_add_section, user_data=kind)
            dpg.add_separator()
            if not sections:
                dpg.add_text("Add a section, then drag items into it.")
            for section in sections:
                with dpg.collapsing_header(label=section, default_open=True,
                                           payload_type=f"organizer_{kind}",
                                           drop_callback=drop_graph_callback(kind, section)):
                    with dpg.group(horizontal=True):
                        name_input = dpg.add_input_text(default_value=section, width=205)
                        dpg.add_button(label="Rename", callback=on_rename_section,
                                       user_data=(kind, section, name_input))
                        dpg.add_button(label="Delete", callback=on_delete_section,
                                       user_data=(kind, section))
                    with dpg.child_window(height=max(65, 40 * len(organized.get(section, []))),
                                          payload_type=f"organizer_{kind}",
                                          drop_callback=drop_graph_callback(kind, section)):
                        for graph in organized.get(section, []):
                            add_draggable_graph(kind, graph)
                        if not organized.get(section):
                            dpg.add_text("Drop here")
        with dpg.child_window(width=-1, height=-1, payload_type=f"organizer_{kind}",
                              drop_callback=drop_graph_callback(kind, "")):
            dpg.add_text("Unorganized " + dict(graph="Graphs", subgraph="Subgraphs", compiled_subgraph="Compiled Subgraphs")[kind])
            dpg.add_text("Drop here to remove from a section.", color=(160, 160, 160))
            dpg.add_separator()
            for graph in unorganized:
                add_draggable_graph(kind, graph)
            if not unorganized:
                dpg.add_text("No unorganized items.")


def apply_organizer_theme():
    if not dpg.does_item_exist(INPUT_THEME):
        with dpg.theme(tag=INPUT_THEME):
            with dpg.theme_component(dpg.mvInputText):
                dpg.add_theme_color(dpg.mvThemeCol_FrameBg, (43, 48, 56, 255))
                dpg.add_theme_color(dpg.mvThemeCol_FrameBgHovered, (53, 60, 70, 255))
                dpg.add_theme_color(dpg.mvThemeCol_FrameBgActive, (62, 70, 82, 255))
                dpg.add_theme_color(dpg.mvThemeCol_Border, (100, 111, 126, 255))
                dpg.add_theme_style(dpg.mvStyleVar_FrameBorderSize, 1)
    dpg.bind_item_theme(ORGANIZER_WINDOW.tag, INPUT_THEME)


def open_organizer():
    with ORGANIZER_WINDOW.open(label="Organizer", on_close=ORGANIZER_WINDOW.close, no_resize=True):
        with dpg.tab_bar():
            for kind, label in (("graph", "Graphs"), ("subgraph", "Subgraphs"),
                                ("compiled_subgraph", "Compiled Subgraphs")):
                with dpg.tab(label=label, tag=f"organizer_{kind}_tab"):
                    rebuild_organizer_tab(kind)
    apply_organizer_theme()
