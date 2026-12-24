registered_syscalls = {}


def syscall(name):
    def register(function):
        registered_syscalls[name] = function
        return function
    return register


def dispatch(operation, arguments=None):
    return registered_syscalls[operation](**(arguments or {}))


def list_calls():
    return sorted(registered_syscalls)
