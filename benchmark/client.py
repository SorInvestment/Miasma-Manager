import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

OLLAMA = "http://127.0.0.1:11434"
OWN_PORT = 11439
OPTIONS = {"temperature": 0.2, "num_ctx": 4096, "num_predict": 2048}


def call(path: str, body: dict | None = None, timeout: float = 30) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(OLLAMA + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def ask(model: str, messages: list[dict], seed: int, timeout: float, temperature: float = OPTIONS["temperature"]) -> dict | None:
    """Return Ollama's response, or None if the model ran out of time."""
    body = {"model": model, "messages": messages, "stream": False, "think": False, "options": {**OPTIONS, "seed": seed, "temperature": temperature}}
    try:
        return call("/api/chat", body, timeout)
    except TimeoutError:
        return None


def find_ollama() -> str | None:
    """Ollama's own program. Its installer on Windows doesn't always add it to the PATH."""
    usual = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
    return shutil.which("ollama") or (str(usual) if usual.is_file() else None)


def read_chip(log: str) -> tuple[str | None, str | None]:
    """Which graphics chip Ollama uses, and how much of the last model is on it. Its own answer, size_vram, isn't zero without one."""
    found = re.search(r'msg="inference compute".* library=(?!cpu)\S+.* description=("[^"]*"|\S+)', log)
    layers = re.findall(r"offloaded (\d+/\d+) layers to GPU", log)
    return (found[1].strip('"'), layers[-1] if layers else None) if found else (None, None)


@contextmanager
def own_ollama(log: Path, **settings: str) -> Iterator[None]:
    """Run a second Ollama with its own settings, and send every question to it until this ends. The player's own Ollama stays as it is."""
    global OLLAMA
    usual, address = OLLAMA, f"127.0.0.1:{OWN_PORT}"
    environment = {**os.environ, "OLLAMA_HOST": address, **settings}
    with log.open("w", encoding="utf-8") as output:
        server = subprocess.Popen([find_ollama(), "serve"], env=environment, stdin=subprocess.DEVNULL, stdout=output, stderr=output)
        OLLAMA = f"http://{address}"
        try:
            for _ in range(120):
                try:
                    call("/api/version", timeout=2)
                    break
                except (urllib.error.URLError, TimeoutError):
                    if server.poll() is not None:
                        raise RuntimeError(f"Ollama stopped right away. Its messages are in {log}") from None
                    time.sleep(0.5)
            else:
                raise RuntimeError(f"Ollama did not start. Its messages are in {log}")
            yield
        finally:
            # Ask it to let go of the model first: on Windows, stopping Ollama can leave the part that holds the model running.
            try:
                for loaded in call("/api/ps")["models"]:
                    call("/api/generate", {"model": loaded["name"], "keep_alive": 0}, 60)
                while server.poll() is None and call("/api/ps")["models"]:
                    time.sleep(0.5)
            except (urllib.error.URLError, TimeoutError):
                pass
            OLLAMA = usual
            server.terminate()
            server.wait()
