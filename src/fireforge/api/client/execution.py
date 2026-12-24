from fireforge.api import transport


def reconstruct(module, infile, outfile='output.h5', port=0, in_group=None, out_group=None, verbose=False, *, request=None, on_output=None):
    return transport.request('reconstruction.run', {'module': module, 'infile': infile, 'outfile': outfile, 'port': port, 'in_group': in_group, 'out_group': out_group, 'verbose': verbose}, send=request, on_output=on_output)

def cancel_reconstruction(*, request=None):
    return transport.request('reconstruction.cancel', {}, send=request)

def start_server(port, config=None, *, request=None):
    return transport.request('server.start', {'port': port, 'config': config}, send=request)

def stop_server(*, request=None):
    return transport.request('server.stop', {}, send=request)

def server_status(*, request=None):
    return transport.request('server.status', {}, send=request)
