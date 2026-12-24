from importlib import import_module
from pkgutil import iter_modules
from time import perf_counter

from fireforge.nodelib import engine

def check_engines(logger):
    logger("Check built-in engine imports", "RUN")
    
    modules = sorted(module.name for module in iter_modules(
        engine.__path__, prefix=engine.__name__ + ".",
    ))
    
    warnings = []
    
    for name in modules:
        check_started = perf_counter()
        try:
            import_module(name)
        except Exception as error:
            message = f"{name} not imported: {type(error).__name__}: {error}"
            warnings.append(message)
            logger(message, "WARN")
        else:
            logger(f"{name} imported ({perf_counter() - check_started:.2f}s)", "OK")

    return warnings
