"""Keeps the computer from going to sleep while the team works alone. The screen can still turn off."""
import contextlib
import os
import shutil
import subprocess
import sys
from collections.abc import Iterator

CONTINUOUS, SYSTEM_REQUIRED = 0x80000000, 0x00000001


@contextlib.contextmanager
def awake() -> Iterator[None]:
    """Windows forgets this by itself when the thread ends, and the other two when this program ends."""
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(CONTINUOUS | SYSTEM_REQUIRED)
        try:
            yield
        finally:
            ctypes.windll.kernel32.SetThreadExecutionState(CONTINUOUS)
        return
    command = ["caffeinate", "-i", "-w", str(os.getpid())] if sys.platform == "darwin" else ["systemd-inhibit", "--what=sleep:idle", "--who=Homegrown", "--why=The team is working", "tail", f"--pid={os.getpid()}", "-f", "/dev/null"]
    helper = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) if shutil.which(command[0]) else None
    try:
        yield
    finally:
        if helper:
            helper.terminate()
            helper.wait()
