from contextlib import contextmanager

import dearpygui.dearpygui as dpg

class FireForgeWindow:
    def __init__(self, tag, height, width, center):
        self.tag = tag
        self.height = height
        self.width = width
        self.center = center
    
    def exists(self):
        return dpg.does_item_exist(self.tag)
    
    def close(self, *args):
        if self.exists():
            dpg.delete_item(self.tag)
            
    @contextmanager
    def open(self, **kwargs):
        self.close()
        
        params = {
            "tag": self.tag,
            "height": self.height,
            "width": self.width,
        }
        
        if self.center:
            x, y = (dpg.get_viewport_client_width() - self.width) // 2, (dpg.get_viewport_client_height() - self.height) // 2

            params["pos"] = (x, y)
        
        params.update(kwargs)
                   
        with dpg.window(**params,):
            yield self
        
    