from fireforge.api import transport


def read(*, request=None):
    return transport.request("registry.read", {}, send=request)


def refresh(*, request=None):
    return transport.request("registry.refresh", {}, send=request)
