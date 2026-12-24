from fireforge.api import transport


def status(*, request=None):
    return transport.request('daemon.status', {}, send=request)


def stop(*, request=None):
    return transport.request('daemon.stop', {}, send=request)
