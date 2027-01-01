"""Watches how much memory Ollama takes while it works."""
import csv
import re
import subprocess
import threading
from pathlib import Path

NAMES = ("ollama", "llama")
SECONDS = 5


def read_tasklist(text: str) -> int:
    """The bytes that Ollama's programs take, from Windows' own list. Depending on the language, it writes 4,512,300 K or 4.512.300 K."""
    return sum(int(re.sub(r"\D", "", row[4])) * 1024 for row in csv.reader(text.splitlines()) if len(row) > 4 and row[0].lower().startswith(NAMES))


def taken() -> int:
    """What Ollama's programs take right now, in bytes. 0 if this computer doesn't say."""
    if Path("/proc/self/status").exists():
        total = 0
        for folder in Path("/proc").glob("[0-9]*"):
            try:
                status = (folder / "status").read_text()
            except OSError:  # It ended in the meantime.
                continue
            size = re.search(r"^VmRSS:\s+(\d+)", status, re.MULTILINE)
            total += int(size[1]) * 1024 if size and status.split()[1].startswith(NAMES) else 0
        return total
    try:
        return read_tasklist(subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace").stdout)
    except FileNotFoundError:
        return 0


class Peak:
    """The most that Ollama took while this was open, in GB."""
    def __enter__(self) -> "Peak":
        self.most, self.over = taken(), threading.Event()
        self.watcher = threading.Thread(target=self.watch, daemon=True)
        self.watcher.start()
        return self

    def watch(self) -> None:
        while not self.over.wait(SECONDS):
            self.most = max(self.most, taken())

    def __exit__(self, *error) -> None:
        self.over.set()
        self.watcher.join()
        self.gb = round(max(self.most, taken()) / 1e9, 1)
