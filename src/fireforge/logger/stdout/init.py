from contextlib import contextmanager

from fireforge.init.init import InitException
from fireforge.logger.stdout.logger import StdoutLogger


class InitLogger(StdoutLogger):
    exception_type = InitException

    @contextmanager
    def handler(self, message, *, wrap_errors=True, progress=False):
        if progress:
            self(message, "RUN")
        try:
            yield
        except Exception as error:
            if not wrap_errors:
                self(f"{message}: {type(error).__name__}: {error}", "ERR")
                raise
            
            failure = f"{message} failed: {type(error).__name__}: {error}"
            self(failure, "ERR")
            
            raise self.exception_type(failure) from error
        else:
            if not progress:
                self(message, "OK")


initlogger = InitLogger()
