import dearpygui.dearpygui as dpg

from fireforge.ipc.client import FireForgeClient


def login(host, master_port):
    connection = FireForgeClient(host=host, master_port=master_port)
    authenticated = []

    def submit():
        dpg.configure_item('login_submit', enabled=False)
        dpg.set_value('login_status', 'Signing in...')
        try:
            connection.login(dpg.get_value('login_uid'), dpg.get_value('login_pwd'))
        except (OSError, RuntimeError, ValueError) as error:
            dpg.set_value('login_status', str(error))
            dpg.configure_item('login_submit', enabled=True)
        else:
            dpg.set_value('login_pwd', '')
            authenticated.append(connection)

    with dpg.window(tag='login_window', no_title_bar=True, no_move=True, no_resize=True):
        dpg.add_text('Sign in to FireForge')
        dpg.add_spacer(height=8)
        dpg.add_input_text(label='Username', tag='login_uid')
        dpg.add_input_text(label='Password', tag='login_pwd', password=True,
                           on_enter=True, callback=submit)
        dpg.add_button(label='Sign in', tag='login_submit', callback=submit)
        dpg.add_button(label='Cancel', callback=dpg.stop_dearpygui)
        dpg.add_text('', tag='login_status', wrap=370)

    dpg.set_primary_window('login_window', True)
    while dpg.is_dearpygui_running() and not authenticated:
        dpg.render_dearpygui_frame()

    dpg.set_primary_window('login_window', False)
    dpg.delete_item('login_window')
    
    return authenticated[0] if authenticated else None
