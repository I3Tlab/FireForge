import dearpygui.dearpygui as dpg

from fireforge.api.client import graph as graph_api
from fireforge.api.client import registry as registry_api
from gui.engine.neditor import pallete


def _graph_snapshot():
    return graph_api.read(), registry_api.read()


def get_in_tag(nid, inp):
    return f'{nid}_in_{inp}'


def get_out_tag(nid, output):
    return f'{nid}_out_{output}'


def get_link_tag(src, src_port, dst, dst_port):
    return f'connection_{src}_{src_port}_{dst}_{dst_port}'


def refresh_node_params():
    if not dpg.does_item_exist("node_editor_interface"):
        return
    parameters = {}
    for nid, node in graph_api.current_nodes().items():
        params = {}
        for param in node["parameters"]:
            tag = f'{nid}_{param}'
            if dpg.does_item_exist(tag):
                value = dpg.get_value(tag)
                if value is not None:
                    params[param] = value
        if params:
            parameters[nid] = params
    if parameters:
        graph_api.set_parameters_batch(parameters)


def flush_internal_node_registry():
    dpg.clear_selected_nodes("node_editor_interface")
    dpg.clear_selected_links("node_editor_interface")
    for child in dpg.get_item_children("node_editor_interface", slot=0) or []:
        if dpg.does_item_exist(child):
            dpg.delete_item(child)

    for child in dpg.get_item_children("node_editor_interface", slot=1) or []:
        if dpg.does_item_exist(child):
            dpg.delete_item(child)


def refresh_node_pos():
    if not dpg.does_item_exist("node_editor_interface"):
        return
    positions = {}
    for item in dpg.get_item_children("node_editor_interface", slot=1) or []:
        nid = dpg.get_item_alias(item)
        positions[nid] = dpg.get_item_pos(item)
    if positions:
        graph_api.set_positions(positions)


def build_node_themes(graph=None, registry=None):
    if graph is None or registry is None:
        graph, registry = _graph_snapshot()

    node_themes = {}
    for section, color in pallete.SECTION_COLORS.items():
        theme_tag = f'node_section_theme_{section}'
        if not dpg.does_item_exist(theme_tag):
            with dpg.theme(tag=theme_tag):
                with dpg.theme_component(dpg.mvNode):
                    dpg.add_theme_color(dpg.mvNodeCol_TitleBar, color, category=dpg.mvThemeCat_Nodes)
                    dpg.add_theme_color(dpg.mvNodeCol_TitleBarHovered, tuple(c + 30 for c in color), category=dpg.mvThemeCat_Nodes)
                    dpg.add_theme_color(dpg.mvNodeCol_TitleBarSelected, tuple(c + 50 for c in color), category=dpg.mvThemeCat_Nodes)
        for entry in pallete.PALLETE.get(section, []):
            if entry['u'] in registry and not registry[entry['u']]["is_subgraph"]:
                node_themes[entry['u']] = theme_tag

    for node_type in {node["type"] for node in graph["nodes"].values()}:
        schema = registry[node_type]
        color = schema["color"]
        if not schema["is_subgraph"] or color is None:
            continue
        theme_tag = f'subgraph_color_{tuple(color)}'
        if not dpg.does_item_exist(theme_tag):
            with dpg.theme(tag=theme_tag):
                with dpg.theme_component(dpg.mvNode):
                    dpg.add_theme_color(dpg.mvNodeCol_TitleBar, color, category=dpg.mvThemeCat_Nodes)
                    dpg.add_theme_color(dpg.mvNodeCol_TitleBarHovered, tuple(min(c + 30, 255) for c in color), category=dpg.mvThemeCat_Nodes)
                    dpg.add_theme_color(dpg.mvNodeCol_TitleBarSelected, tuple(min(c + 50, 255) for c in color), category=dpg.mvThemeCat_Nodes)
        node_themes[node_type] = theme_tag
    return node_themes


def build_parameter_widget(nid, param, schema, current_value):
    param_type = schema.get("type", "str")
    if param_type == "int":
        dpg.add_input_int(
            label=param,
            default_value=current_value,
            width=150,
            tag=f'{nid}_{param}',
        )
    elif param_type == "float":
        dpg.add_input_double(
            label=param,
            default_value=current_value,
            width=150,
            tag=f'{nid}_{param}',
            format="%.2e",
            step=0
        )
    elif param_type == "bool":
        dpg.add_checkbox(
            label=param,
            default_value=current_value,
            tag=f'{nid}_{param}',
        )
    elif param_type == "choice":
        dpg.add_combo(
            items=schema["options"],
            label=param,
            default_value=current_value,
            width=150,
            tag=f'{nid}_{param}',
        )
    elif param_type in {"str", "path"}:
        dpg.add_input_text(
            default_value=current_value,
            hint=param,
            width=150,
            tag=f'{nid}_{param}',
        )


def build_node(nid, node_themes, graph=None, positions=None, registry=None):
    if graph is None:
        graph, registry = _graph_snapshot()
        positions = graph["positions"]
    pos = positions.get(nid, [250, 250])

    node_type = graph["nodes"][nid]["type"]
    n_cl = registry[node_type]
    with dpg.node(parent='node_editor_interface', tag=nid, label=n_cl["type"], pos=pos) as n:
        params = n_cl["parameters"]

        inputs = n_cl["inputs"]
        outputs = n_cl["outputs"]

        for param, schema in params.items():
            with dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Static):
                with dpg.group(horizontal=True):
                    build_parameter_widget(nid, param, schema, graph["nodes"][nid]["parameters"][param])

        for inp in inputs:
            with dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Input, tag=get_in_tag(nid, inp)):
                dpg.add_text(inp)

        SPACING = max(max(map(len, inputs), default=0) * 10, max(map(len, outputs), default=0) * 10, len(n_cl["type"]) * 7) + (20 if not params else 150)

        if not inputs or not outputs:
            SPACING = 0

        for output in outputs:
            with dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Output, tag=get_out_tag(nid, output)):
                with dpg.group(horizontal=True):
                    dpg.add_spacer(width=SPACING)
                    dpg.add_text(output)


        if node_type in node_themes:
            dpg.bind_item_theme(n, node_themes[node_type])


def build_links(graph=None):
    if graph is None:
        graph, _ = _graph_snapshot()
    for connection in graph["connections"]:
        src, src_port, dst, dst_port = connection
        a1 = get_out_tag(src, src_port)
        a2 = get_in_tag(dst, dst_port)
        tag = get_link_tag(src, src_port, dst, dst_port)
        if dpg.does_item_exist(a1) and dpg.does_item_exist(a2):
            dpg.add_node_link(a1, a2, parent='node_editor_interface', tag=tag)


def rebuild_node_editor(flush=True):
    if flush:
        refresh_node_pos()
        refresh_node_params()
    graph, registry = _graph_snapshot()
    node_themes = build_node_themes(graph, registry)
    flush_internal_node_registry()
    for nid in graph["nodes"]:
        build_node(nid, node_themes, graph, graph["positions"], registry)
    build_links(graph)
