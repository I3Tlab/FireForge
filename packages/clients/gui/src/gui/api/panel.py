from contextlib import contextmanager

import dearpygui.dearpygui as dpg

class FireForgePanel:
    def __init__(self, tag, height, width):
        self.tag = tag
        self.height = height
        self.width = width
            
    @contextmanager
    def open(self, **kwargs):
        
        params = {
            "tag": self.tag,
            "height": self.height,
            "width": self.width,
        }
        
        params.update(kwargs)
                   
        with dpg.child_window(**params,):
            yield self