from datetime import datetime
from pathlib import Path
import re
from threading import Lock


class DaemonLogger:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = Lock()

    def __call__(self, message, status='INFO'):
        timestamp = datetime.now().isoformat(sep=' ', timespec='milliseconds')
        self.write(f'[{timestamp}] [{status}] DAEMON: {message}\n')

    def write(self, text):
        plain_text = re.sub(r'\x1b\[[0-9;]*m', '', text)
        with self.lock, self.path.open('a', encoding='utf-8') as log_file:
            log_file.write(plain_text)
        return len(text)

    def flush(self):
        pass
