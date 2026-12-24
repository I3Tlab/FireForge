import sys
from datetime import datetime


class StdoutLogger:
    def __init__(self, label="FIREFORGE", stream=None):
        self.stream = stream
        self.label = label
        self.verbose = True
        self.CLR_RESET = "\033[0m"
        self.CLR_BOLD  = "\033[1m"
        self.CLR_GREEN = "\033[32m"
        self.CLR_RED   = "\033[31m"
        self.CLR_YEL   = "\033[33m"
        self.CLR_CYAN  = "\033[36m"

    def get_timestamp(self):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        return f"[{timestamp}]"

    def __call__(self, message="", status="OK"):
        if message == "":
            self.newln()
            return
        if not self.verbose and status.upper() not in {"WARN", "ERR"}:
            return
        timestamp = self.get_timestamp()

        status_upper = status.upper()
        if status_upper == "OK":
            status_tag = f"[   {self.CLR_GREEN}{self.CLR_BOLD}OK{self.CLR_RESET}   ]"
        elif status_upper == "ERR":
            status_tag = f"[  {self.CLR_RED}{self.CLR_BOLD}ERR{self.CLR_RESET}  ]"
        elif status_upper == "WARN":
            status_tag = f"[  {self.CLR_YEL}{self.CLR_BOLD}WARN{self.CLR_RESET}  ]"
        elif status_upper == "RUN":
            status_tag = f"[  {self.CLR_CYAN}{self.CLR_BOLD}RUN{self.CLR_RESET}   ]"
        elif status_upper == "LOG":
            status_tag = ""
        elif status_upper in {"BOOT", "INFO"}:
            status_tag = f"[  {self.CLR_CYAN}{status_upper}{self.CLR_RESET}  ]"
        elif status_upper == "READY":
            status_tag = f"[ {self.CLR_GREEN}{self.CLR_BOLD}READY{self.CLR_RESET} ]"
        else:
            status_tag = f"[ {status_upper[:6]:^6} ]"

        status_prefix = f"{status_tag} " if status_tag else ""
        stream = sys.stdout if self.stream is None else self.stream
        stream.write(f"{timestamp} {status_prefix}{self.label}: {message}\n")
        stream.flush()


    def detail(self, label, value):
        self(f"  {label:<20} {value}", "INFO")

    def newln(self):
        if not self.verbose:
            return
        stream = sys.stdout if self.stream is None else self.stream
        stream.write("\n")
        stream.flush()

    def activity(self, message):
        """Write activity without a status label."""
        self(message, "LOG")


stdoutlogger = StdoutLogger()
