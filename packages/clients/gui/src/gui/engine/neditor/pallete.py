import dearpygui.dearpygui as dpg

from gui.ui.theme import bind_library_theme

from fireforge.api.client import registry as registry_api
from gui.filesystem import organizer

from gui.engine.neditor import node as editor


PALLETE = {
    "Input": [
        {"label": "InputSubgraph", "u": "input_subgraph"},
        {"label": "InputRecon", "u": "input_recon"},
        {"label": "InputImg", "u": "input_img"},
    ],

    "Output": [
        {"label": "OutputKspace", "u": "output_kspace"},
        {"label": "OutputImg", "u": "output_img"},
        {"label": "OutputSubgraph", "u": "output_subgraph"},
    ],

    "Kspace Processing": [
        {"label": "SamplingMaskGenerate", "u": "sampling_mask_generate"},
        {"label": "SamplingMaskApply", "u": "sampling_mask_apply"},
        {"label": "KspaceZeroPad", "u": "kspace_zero_pad"},
        {"label": "KspaceCenterCrop", "u": "kspace_center_crop"},
        {"label": "ACSExtract", "u": "acs_extract"},
        {"label": "HanningFilter", "u": "hanning_filter"},
        {"label": "KspaceMask", "u": "kspace_mask"},
        {"label": "ZeroFill", "u": "zero_fill"},
        {"label": "RemoveROOversampling", "u": "remove_ro_oversampling"},
    ],

    "Preprocessing": [
        {"label": "NoiseCovarianceEstimate", "u": "noise_covariance_estimate"},
        {"label": "Whitening", "u": "whitening"},
    ],

    "Calibration / Coils": [
        {"label": "CoilSensitivityNormalize", "u": "coil_sensitivity_normalize"},
        {"label": "CoilSensitivitySmooth", "u": "coil_sensitivity_smooth"},
        {"label": "AdaptiveCoilCombine", "u": "adaptive_coil_combine"},
        {
            "label": "WalshSensitivityEstimate",
            "u": "walsh_sensitivity_estimate",
        },
        {"label": "CoilCombine", "u": "coil_combine"},
        {"label": "CoilReduction", "u": "coil_reduction"},
        {"label": "CalibrationSelect", "u": "calibration_select"},
        {"label": "CoilCompressSVD", "u": "coil_compress_svd"},
        {"label": "ESPIRiTCalibration", "u": "espirit_calibration"},
    ],

    "Fourier / Encoding": [
        {"label": "NormalOperator", "u": "normal_operator"},
        {"label": "FFT1C", "u": "fft1c"},
        {"label": "FFT2C", "u": "fft2c"},
        {"label": "FFT3C", "u": "fft3c"},
        {"label": "IFFT1C", "u": "ifft1c"},
        {"label": "IFFT2C", "u": "ifft2c"},
        {"label": "IFFT3C", "u": "ifft3c"},
        {"label": "SENSEForward", "u": "sense_forward"},
        {"label": "SENSEAdjoint", "u": "sense_adjoint"},
        {"label": "DataConsistency", "u": "data_consistency"},
    ],
    
    "Recon Algorithms": [
        {"label": "ZeroFilledRecon", "u": "zero_filled_recon"},
        {"label": "SENSE", "u": "sense"},
        {"label": "CompressedSense", "u": "compressed_sensing"},
        {"label": "GRAPPA", "u": "grappa"},
    ],

    "Regularization": [
        {"label": "Threshold", "u": "threshold"},
    ],

    "Multicoil Processing": [
        {"label": "RSS", "u": "rss"},
    ],

    "Complex Data / Math": [
        {"label": "RealPart", "u": "real_part"},
        {"label": "ImagPart", "u": "imag_part"},
        {"label": "ComplexConjugate", "u": "complex_conjugate"},
        {"label": "ToComplex64", "u": "to_complex64"},
        {"label": "ToComplex128", "u": "to_complex128"},
        {"label": "Magnitude", "u": "magnitude"},
        {"label": "Phase", "u": "phase"},
        {"label": "ComplexFromMagPhase", "u": "complex_from_mag_phase"},
        {"label": "ComplexChannelsSplit", "u": "complex_channels_split"},
        {"label": "ComplexChannelsMerge", "u": "complex_channels_merge"},
    ],

    "Image Editing": [
        {"label": "Crop", "u": "crop"},
        {"label": "MinMaxNormalize", "u": "minmax_norm"},
        {"label": "Window/Level", "u": "window_level"},
        {"label": "AutoScale", "u": "auto_scale"},
        {"label": "GaussianBlur", "u": "gaussian_blur"},
        {"label": "ImageThreshold", "u": "image_threshold"},
        {"label": "InvertContrast", "u": "invert_contrast"},
        {"label": "MaskImageCombine", "u": "mask_image_combine"},
    ],

}

SG_PALLETE = {"SubGraphs": []}

SECTION_COLORS = {
    "Input": (45, 105, 75),
    "Output": (130, 65, 65),
    "Kspace Processing": (45, 85, 130),
    "Preprocessing": (110, 90, 45),
    "Calibration / Coils": (100, 65, 130),
    "Fourier / Encoding": (40, 105, 120),
    "Recon Algorithms": (135, 80, 40),
    "Regularization": (120, 65, 100),
    "Multicoil Processing": (75, 105, 45),
    "Complex Data / Math": (65, 70, 135),
    "Image Editing": (125, 100, 45),
}


def add_to_pallete(pallete_positions, registry=None, pallete=None):
    if registry is None:
        registry = registry_api.read()
    if pallete is None:
        pallete = PALLETE

    additions = []
    for section, node_names in pallete_positions.items():
        for node_name in node_names:
            if node_name not in registry:
                raise ValueError(
                    f"Palette section {section!r} references unregistered node "
                    f"{node_name!r}."
                )
            additions.append(
                (section, {"label": registry[node_name]["class_name"], "u": node_name})
            )

    for section, entry in additions:
        section_nodes = pallete.setdefault(section, [])
        existing_entry = next(
            (node for node in section_nodes if node.get("u") == entry["u"]),
            None,
        )
        if existing_entry is None:
            section_nodes.append(entry)
        else:
            existing_entry["label"] = entry["label"]

    return pallete


def clear_pallete_section(section, pallete=None):
    if pallete is None:
        pallete = PALLETE
    pallete[section] = []
    return pallete


def render_subgraph_groups(search_query=""):
    entries = [entry for values in SG_PALLETE.values() for entry in values
               if not search_query or search_query in entry["label"].lower().replace(" ", "")]
    organized, unorganized = organizer.group_items("compiled_subgraph", {entry["u"]: entry for entry in entries})
    groups = [(section, members) for section, members in organized.items()]
    if unorganized:
        groups.append(("Unorganized", unorganized))
    for section, members in groups:
        with dpg.collapsing_header(label=section, default_open=bool(search_query) or section == "Unorganized") as header:
            for node in members:
                dpg.add_button(label=node["label"], user_data=node["u"],
                               callback=lambda s, a, u: editor.spawn_node(u), width=-1, height=28)
        bind_library_theme(header)


def rebuild_sg_pallete():
    dpg.delete_item('sg_pallete_content')
    with dpg.group(parent='pallete_content', tag='sg_pallete_content'):
        dpg.add_text("SubGraphs", color=(255, 255, 255))
        dpg.add_separator()
        render_subgraph_groups()


def rebuild_pallete():
    registry = registry_api.read()
    SG_PALLETE["SubGraphs"] = [{"label": node["class_name"], "u": name}
                               for name, node in registry.items() if node["is_subgraph"]]
    dpg.delete_item('pallete_content')
    
    with dpg.group(parent='pallete_panel', tag='pallete_content'):
        search_query = dpg.get_value('pallete_search').lower().strip().replace(' ', '')
        
        if search_query:
            for section, entries in PALLETE.items():
                filtered_nodes = [node for node in entries if search_query in node['label'].lower()]
                
                if filtered_nodes:
                    with dpg.collapsing_header(label=section, default_open=True):
                        for node in filtered_nodes:
                            dpg.add_button(
                                label=node['label'],
                                user_data=node['u'],
                                callback=lambda s, a, u: editor.spawn_node(u),
                                width=-1
                            )
            if any(search_query in entry["label"].lower().replace(" ", "")
                   for entries in SG_PALLETE.values() for entry in entries):
                with dpg.collapsing_header(label="SubGraphs", default_open=True):
                    render_subgraph_groups(search_query)
            return
        
        for section in PALLETE:
            with dpg.theme() as btn_theme:
                color = (17, 19, 22)
                
                with dpg.theme_component(dpg.mvAll):
                    dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, 2)
                    dpg.add_theme_color(dpg.mvThemeCol_Button, tuple(min(c, 255) for c in color))
                    dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, tuple(min(c + 30, 255) for c in color))
                    dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, tuple(min(c + 50, 255) for c in color))
                
            with dpg.collapsing_header(label=section) as btn:
                for node in PALLETE[section]:
                    btn = dpg.add_button(
                        label=node['label'],
                        user_data=node['u'],
                        callback=lambda s, a,u: editor.spawn_node(u),
                        width=-1
                    )
            
                    dpg.bind_item_theme(btn, btn_theme)

        rebuild_sg_pallete()
