import dearpygui.dearpygui as dpg

from fireforge.api.client.data import generate_phantom
from gui.api.window import FireForgeWindow
from gui.engine.console.console import log

GENERATE_PHANTOM_WINDOW = FireForgeWindow('generate_phantom_window', height=300, width=400, center=True)

def generate_phantom_cb():
    output = dpg.get_value('phantom_form_output').strip()
    log("Generating phantom...")
    
    if not output.endswith('.h5'):
        output += '.h5'
    
        log("Filename not ended with .h5, adding.", "WARN")
    
    matrix_size = dpg.get_value('phantom_form_matrix_size')
    coils = dpg.get_value('phantom_form_coils')
    oversampling = dpg.get_value('phantom_form_oversampling')
    repetitions = dpg.get_value('phantom_form_repetitions')
    acceleration = dpg.get_value('phantom_form_acceleration')
    noise_level = dpg.get_value('phantom_form_noise_level')
    
    GENERATE_PHANTOM_WINDOW.close()
    
    try:
        generate_phantom(output, matrix_size=matrix_size, coils=coils, oversampling=oversampling,
                         repetitions=repetitions, acceleration=acceleration, noise_level=noise_level)
        msg, lvl = (
            f'Generated phantom with the following params: file={output}, matrix_size={matrix_size}, '
            f'coils={coils}, oversampling={oversampling}, repetitions={repetitions}, '
            f'acceleration={acceleration}, noise_level={noise_level}',
            "OK",
        )
    except (RuntimeError, OSError, ValueError) as error:
        msg, lvl = str(error), "ERR"
    
        
    log(msg, lvl)

def open_generate_phantom():
    with GENERATE_PHANTOM_WINDOW.open(label='Generate Shepp-Logan Phantom', no_resize=True):
        dpg.add_text('Generate Phantom', color=(100, 100, 100))
        dpg.add_separator()
        dpg.add_spacer()
        
        
        with dpg.group(tag='phantom_form'):
            dpg.add_input_text(
                label='File Name',
                default_value='phantom.h5',
                hint='Example: test.h5',
                tag='phantom_form_output'
            )
            
            dpg.add_input_int(
                label='Matrix Size',
                default_value=256,
                tag='phantom_form_matrix_size'
            )

            dpg.add_input_int(
                label='Coils',
                default_value=8,
                tag='phantom_form_coils'
            )
            

            dpg.add_input_int(
                label='Oversampling',
                default_value=2,
                tag='phantom_form_oversampling'
            )

            dpg.add_input_int(
                label='Repetitions',
                default_value=1,
                tag='phantom_form_repetitions'
            )


            dpg.add_input_int(
                label='Acceleration',
                default_value=1,
                tag='phantom_form_acceleration'
            )
            
            dpg.add_input_double(
                label='Noise Level',
                default_value=0.05,
                tag='phantom_form_noise_level'
                
            )
        
        dpg.add_separator()
        dpg.add_spacer()
        
        dpg.add_button(label='Generate Phantom', callback=generate_phantom_cb, width=-1)


