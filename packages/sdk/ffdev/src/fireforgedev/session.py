from fireforgedev import config as sconfig
from fireforge.ipc.client import FireForgeClient


class Session:
    def __init__(self, port=0):
        self.master_port = port or sconfig.port
        self.port = None
        self.host = sconfig.host
        self.client = None
        self._closed = False

    @property
    def running(self):
        return self.client is not None and not self._closed

    def start(self, uid, pwd):
        try:
            self.client = FireForgeClient(host=self.host, master_port=self.master_port)
            self.client.login(uid, pwd)
            self.port = self.client.port
            return self
        except BaseException:
            self.close()
            raise

    def close(self):
        self._closed = True

    def __enter__(self): return self
    def __exit__(self, *args): self.close()


_session = None


def start_session(uid, pwd, *, port=0):
    global _session
    if _session is None or not _session.running:
        _session = Session(port).start(uid, pwd)
    elif port not in (0, _session.master_port) or _session.client.credentials != {'uid': uid, 'pwd': pwd}:
        raise ValueError('A session is already connected. Stop it before changing credentials or master port.')
    return _session


def stop_session():
    global _session
    if _session is not None:
        _session.close()
        _session = None


def get_session():
    if _session is None or not _session.running:
        raise RuntimeError('Call fireforgedev.start_session(uid, pwd) first.')
    return _session
