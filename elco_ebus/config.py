"""Local configuration; no installation-specific addresses are shipped."""
import os
from pathlib import Path
import stat

SOCKET = os.environ.get(
    "ELCO_EBUS_SOCKET", str(Path.home() / ".cache/elco-ebus/gateway.sock")
)
HOST = os.environ.get("ELCO_EBUSD_HOST", "127.0.0.1")
PORT = int(os.environ.get("ELCO_EBUSD_PORT", "8888"))


def prepare_socket_dir():
    parent = Path(SOCKET).parent
    parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    st = parent.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise RuntimeError("Gateway socket directory must be private and user-owned")
