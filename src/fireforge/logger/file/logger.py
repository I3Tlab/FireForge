class FileLogger:
    def __call__(self, verbose, header, message, log):
        if verbose:
            with open(log, "a") as f:
                f.write(f"{header} {message}\n")

    def clear(self, verbose, log):
        if verbose:
            with open(log, "w"):
                pass

logger = FileLogger()
