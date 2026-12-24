from fireforge.ipc.client import FireForgeClient


sender = None


def configure(send):
    global sender
    sender = send

def request(operation, arguments, send=None, on_output=None):
    if send is None:
        if sender is None:
            configure(FireForgeClient().request)
        send = sender
        
    if on_output is not None:
        return send(operation, arguments, on_output=on_output)
    
    return send(operation, arguments)
