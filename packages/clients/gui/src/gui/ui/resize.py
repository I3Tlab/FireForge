import dearpygui.dearpygui as dpg

from gui.ui.layout import (
    MAIN_WINDOW,
    PALLETE_PANEL,
    NODE_EDITOR_PANEL,
    GRAPH_MANAGER_PANEL,
    SUBGRAPH_MANAGER_PANEL,
    CONSOLE_CONTENT_PANEL,
    CONSOLE_PANEL,
    SPLITTER_SIZE,
    LAYOUT_GAP,
)

MAIN_WINDOW_TAG = MAIN_WINDOW.tag
PALLETE_PANEL_TAG = PALLETE_PANEL.tag
NODE_EDITOR_PANEL_TAG = NODE_EDITOR_PANEL.tag
GRAPH_MANAGER_PANEL_TAG = GRAPH_MANAGER_PANEL.tag
SUBGRAPH_MANAGER_PANEL_TAG = SUBGRAPH_MANAGER_PANEL.tag
CONSOLE_CONTENT_PANEL_TAG = CONSOLE_CONTENT_PANEL.tag
CONSOLE_PANEL_TAG = CONSOLE_PANEL.tag

TOP_GAP = 80
WINDOW_PADDING = 8
ROW_GAP = LAYOUT_GAP
PANEL_GAP = 2 * WINDOW_PADDING + 4 * LAYOUT_GAP + 2 * SPLITTER_SIZE

DEFAULT_LAYOUT = (0.13, 0.13, 0.185, 0.5)
PALETTE_RATIO, MANAGER_RATIO, CONSOLE_RATIO, GRAPH_MANAGER_RATIO = DEFAULT_LAYOUT

_last_layout = None
_drag_mouse = None


def reset_layout(*args):
    global PALETTE_RATIO, MANAGER_RATIO, CONSOLE_RATIO, GRAPH_MANAGER_RATIO
    global _last_layout, _drag_mouse
    PALETTE_RATIO, MANAGER_RATIO, CONSOLE_RATIO, GRAPH_MANAGER_RATIO = DEFAULT_LAYOUT
    _last_layout = _drag_mouse = None
    resize_callback()


def resize_callback():
    global _last_layout
    vw = dpg.get_viewport_client_width()
    vh = dpg.get_viewport_client_height()
    layout = (vw, vh, PALETTE_RATIO, MANAGER_RATIO, CONSOLE_RATIO, GRAPH_MANAGER_RATIO)
    if layout == _last_layout:
        return
    _last_layout = layout

    available_w = max(1, vw - PANEL_GAP)
    # Minimum sizes apply only to this viewport; shrinking never changes preferences.
    scale = min(1, available_w / 600)
    min_palette, min_manager, min_editor = int(140 * scale), int(160 * scale), int(300 * scale)
    manager_w = min(max(min_manager, int(available_w * MANAGER_RATIO)),
                    available_w - min_palette - min_editor)
    palette_w = min(max(min_palette, int(available_w * PALETTE_RATIO)),
                    available_w - manager_w - min_editor)
    editor_w = available_w - palette_w - manager_w

    available_h = max(1, vh - TOP_GAP - SPLITTER_SIZE - ROW_GAP)
    min_console = min(80, int(available_h / 3))
    min_editor_h = min(200, available_h - min_console)
    console_h = min(max(min_console, int(available_h * CONSOLE_RATIO)), available_h - min_editor_h)
    mid_h = available_h - console_h

    dpg.set_item_width(MAIN_WINDOW_TAG, vw)
    dpg.set_item_height(MAIN_WINDOW_TAG, vh)
    dpg.set_item_width(PALLETE_PANEL_TAG, palette_w)
    dpg.set_item_width(NODE_EDITOR_PANEL_TAG, editor_w)
    dpg.set_item_width(GRAPH_MANAGER_PANEL_TAG, manager_w)
    dpg.set_item_width(SUBGRAPH_MANAGER_PANEL_TAG, manager_w)
    dpg.set_item_width('graph_splitter', manager_w)
    for tag in (PALLETE_PANEL_TAG, NODE_EDITOR_PANEL_TAG, 'palette_splitter', 'manager_splitter'):
        dpg.set_item_height(tag, mid_h)
    dpg.set_item_height(CONSOLE_CONTENT_PANEL_TAG, max(1, console_h - 10))
    dpg.set_item_width(CONSOLE_PANEL_TAG, vw - 2 * WINDOW_PADDING)

    manager_h = max(1, mid_h - 2 * ROW_GAP - SPLITTER_SIZE)
    min_manager_h = min(90, manager_h // 2)
    graph_h = min(max(min_manager_h, int(manager_h * GRAPH_MANAGER_RATIO)), manager_h - min_manager_h)
    dpg.set_item_height(GRAPH_MANAGER_PANEL_TAG, graph_h)
    dpg.set_item_height(SUBGRAPH_MANAGER_PANEL_TAG, manager_h - graph_h)


def update_panel_resize():
    """Store splitter positions as proportions of the available panel space."""
    global _drag_mouse, PALETTE_RATIO, MANAGER_RATIO, CONSOLE_RATIO, GRAPH_MANAGER_RATIO

    active = next((tag for tag in ('palette_splitter', 'manager_splitter',
                                   'console_splitter', 'graph_splitter')
                   if dpg.is_item_active(tag)), None)
    if active:
        mouse = dpg.get_mouse_pos(local=False)
        if _drag_mouse is not None and _drag_mouse[0] == active:
            dx = mouse[0] - _drag_mouse[1][0]
            dy = mouse[1] - _drag_mouse[1][1]
            available_w = max(1, dpg.get_viewport_client_width() - PANEL_GAP)
            available_h = max(1, dpg.get_viewport_client_height() - TOP_GAP - SPLITTER_SIZE - ROW_GAP)
            if active == 'palette_splitter':
                width = dpg.get_item_width(PALLETE_PANEL_TAG) + dx
                maximum = available_w - dpg.get_item_width(GRAPH_MANAGER_PANEL_TAG) - min(300, available_w / 2)
                PALETTE_RATIO = min(max(min(140, available_w / 5), width), maximum) / available_w
            elif active == 'manager_splitter':
                width = dpg.get_item_width(GRAPH_MANAGER_PANEL_TAG) - dx
                maximum = available_w - dpg.get_item_width(PALLETE_PANEL_TAG) - min(300, available_w / 2)
                MANAGER_RATIO = min(max(min(160, available_w / 4), width), maximum) / available_w
            elif active == 'console_splitter':
                console_h = available_h - dpg.get_item_height(NODE_EDITOR_PANEL_TAG) - dy
                CONSOLE_RATIO = min(max(min(80, available_h / 3), console_h),
                                    available_h - min(200, available_h * 2 / 3)) / available_h
            else:
                manager_h = max(1, dpg.get_item_height(NODE_EDITOR_PANEL_TAG) - 2 * ROW_GAP - SPLITTER_SIZE)
                graph_h = dpg.get_item_height(GRAPH_MANAGER_PANEL_TAG) + dy
                minimum = min(90, manager_h / 2)
                GRAPH_MANAGER_RATIO = min(max(minimum, graph_h), manager_h - minimum) / manager_h
        _drag_mouse = (active, mouse)
    else:
        _drag_mouse = None
    resize_callback()
