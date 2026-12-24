import dearpygui.dearpygui as dpg


BACKGROUND = (17, 19, 22, 255)
SURFACE = (24, 27, 31, 255)
SURFACE_HOVERED = (37, 41, 47, 255)
BORDER = (54, 59, 66, 255)
TEXT = (225, 228, 232, 255)
TEXT_MUTED = (128, 135, 145, 255)
EMBER = (235, 112, 45, 255)
EMBER_HOVERED = (247, 132, 62, 255)
EMBER_ACTIVE = (207, 82, 29, 255)


LIBRARY_THEME = "graph_library_theme"


def bind_library_theme(item):
    if not dpg.does_item_exist(LIBRARY_THEME):
        with dpg.theme(tag=LIBRARY_THEME):
            with dpg.theme_component(dpg.mvAll):
                dpg.add_theme_color(dpg.mvThemeCol_ChildBg, SURFACE)
                dpg.add_theme_style(dpg.mvStyleVar_ItemSpacing, 4, 4)
                dpg.add_theme_style(dpg.mvStyleVar_FramePadding, 6, 5)
            with dpg.theme_component(dpg.mvButton):
                dpg.add_theme_style(dpg.mvStyleVar_ButtonTextAlign, 0, 0.5)
                dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, 3)
                dpg.add_theme_color(dpg.mvThemeCol_Button, (39, 44, 51, 255))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, (49, 56, 65, 255))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, (59, 67, 78, 255))
    dpg.bind_item_theme(item, LIBRARY_THEME)


def apply_global_theme():
    with dpg.theme() as global_theme:
        with dpg.theme_component(dpg.mvAll):
            dpg.add_theme_color(dpg.mvThemeCol_Text, TEXT)
            dpg.add_theme_color(dpg.mvThemeCol_TextDisabled, TEXT_MUTED)
            dpg.add_theme_color(dpg.mvThemeCol_WindowBg, BACKGROUND)
            dpg.add_theme_color(dpg.mvThemeCol_ChildBg, SURFACE)

            dpg.add_theme_color(dpg.mvThemeCol_PopupBg, BACKGROUND)
            dpg.add_theme_color(dpg.mvThemeCol_Border, BORDER)
            dpg.add_theme_color(dpg.mvThemeCol_Separator, BORDER)

            dpg.add_theme_color(dpg.mvThemeCol_FrameBg, SURFACE)
            dpg.add_theme_color(dpg.mvThemeCol_FrameBgHovered, SURFACE_HOVERED)
            dpg.add_theme_color(dpg.mvThemeCol_FrameBgActive, BORDER)
            dpg.add_theme_color(dpg.mvThemeCol_TitleBg, BACKGROUND)
            dpg.add_theme_color(dpg.mvThemeCol_TitleBgActive, EMBER_HOVERED)
            dpg.add_theme_color(dpg.mvThemeCol_MenuBarBg, BACKGROUND)

            dpg.add_theme_color(dpg.mvThemeCol_Button, SURFACE_HOVERED)
            dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, EMBER_HOVERED)
            dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, EMBER_ACTIVE)
            dpg.add_theme_color(dpg.mvThemeCol_Header, SURFACE_HOVERED)
            dpg.add_theme_color(dpg.mvThemeCol_HeaderHovered, EMBER)
            dpg.add_theme_color(dpg.mvThemeCol_HeaderActive, EMBER_ACTIVE)
            dpg.add_theme_color(dpg.mvThemeCol_CheckMark, EMBER)
            dpg.add_theme_color(dpg.mvThemeCol_SliderGrab, EMBER)
            dpg.add_theme_color(dpg.mvThemeCol_SliderGrabActive, EMBER_HOVERED)
            
            dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, 4)

        with dpg.theme_component(dpg.mvCombo):
            dpg.add_theme_color(dpg.mvThemeCol_PopupBg, SURFACE)

        with dpg.theme_component(dpg.mvNode):
            dpg.add_theme_color(
                dpg.mvNodeCol_NodeBackground,
                (45, 45, 45, 255),
                category=dpg.mvThemeCat_Nodes,
            )
            dpg.add_theme_color(
                dpg.mvNodeCol_NodeBackgroundHovered,
                SURFACE_HOVERED,
                category=dpg.mvThemeCat_Nodes,
            )
            dpg.add_theme_color(
                dpg.mvNodeCol_NodeBackgroundSelected,
                SURFACE_HOVERED,
                category=dpg.mvThemeCat_Nodes,
            )
            dpg.add_theme_color(
                dpg.mvNodeCol_NodeOutline,
                BORDER,
                category=dpg.mvThemeCat_Nodes,
            )

            dpg.add_theme_color(
                dpg.mvNodeCol_TitleBar,
                EMBER,
                category=dpg.mvThemeCat_Nodes,
            )
            dpg.add_theme_color(
                dpg.mvNodeCol_TitleBarHovered,
                EMBER_HOVERED,
                category=dpg.mvThemeCat_Nodes,
            )
            dpg.add_theme_color(
                dpg.mvNodeCol_TitleBarSelected,
                EMBER_ACTIVE,
                category=dpg.mvThemeCat_Nodes,
            )

            dpg.add_theme_color(
                dpg.mvNodeCol_Pin,
                TEXT_MUTED,
                category=dpg.mvThemeCat_Nodes,
            )
            dpg.add_theme_color(
                dpg.mvNodeCol_PinHovered,
                EMBER_HOVERED,
                category=dpg.mvThemeCat_Nodes,
            )

            dpg.add_theme_style(
                dpg.mvNodeStyleVar_NodePadding,
                10,
                8,
                category=dpg.mvThemeCat_Nodes,
            )

        with dpg.theme_component(dpg.mvNodeEditor):
            dpg.add_theme_color(
                dpg.mvNodeCol_GridBackground,
                BACKGROUND,
                category=dpg.mvThemeCat_Nodes,
            )
            dpg.add_theme_color(
                dpg.mvNodeCol_GridLine,
                (31, 34, 39, 255),
                category=dpg.mvThemeCat_Nodes,
            )
            dpg.add_theme_color(
                dpg.mvNodeCol_Link,
                TEXT_MUTED,
                category=dpg.mvThemeCat_Nodes,
            )
            dpg.add_theme_color(
                dpg.mvNodeCol_LinkHovered,
                EMBER_HOVERED,
                category=dpg.mvThemeCat_Nodes,
            )
            dpg.add_theme_color(
                dpg.mvNodeCol_LinkSelected,
                EMBER,
                category=dpg.mvThemeCat_Nodes,
            )

    dpg.bind_theme(global_theme)
