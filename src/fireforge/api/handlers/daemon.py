from fireforge.api.registry import syscall


@syscall('daemon.status')
def status():
    return 0


@syscall('daemon.stop')
def stop():
    return 0
