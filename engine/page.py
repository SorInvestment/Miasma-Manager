"""Uses a page the way a person does, in the browser that is already installed. No AI is involved."""
import contextlib
import json
import os
import queue
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from collections.abc import Iterator
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PureWindowsPath

from .project import Refused

SCRIPT = Path(__file__).with_name("page.js")
LIMIT = 8
PATIENCE = 30  # The first start can be slow.
OUTER = """<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Homegrown</title>
<p>Homegrown is trying out a page here. Please leave this in front until it is finished.</p>
<script type="module">import { work } from './page.js'; work();</script></html>"""
# A frame can't open any address. Otherwise, a locked page could still leave, and take what it knows along in the address.
RULES = "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; media-src data: blob:; font-src data:; connect-src 'self'; form-action 'none'; base-uri 'none'"
OPTIONS = [
    "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions", "--mute-audio", "--window-size=1000,800", "--enable-logging=stderr", "--log-level=2",
    "--disable-backgrounding-occluded-windows",  # On Windows, a browser can stop drawing when nobody sees it.
    "--edge-skip-compat-layer-relaunch",  # Otherwise, Edge can close and start again by itself.
    # Every other computer counts as not found. That also keeps the browser itself from sending anything.
    "--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
]
# Where Windows keeps each browser, and the setting its owner can use to forbid it without a window.
WINDOWS = {"msedge.exe": (r"Microsoft\Edge", "HeadlessModeEnabled", 0), "chrome.exe": (r"Google\Chrome", "HeadlessMode", 2)}
MAC = ["Google Chrome", "Microsoft Edge", "Chromium"]
LINUX = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "microsoft-edge-stable"]


class NoAnswer(Exception):
    """The browser could not be used, and why."""


def find_browsers() -> list[str]:
    if sys.platform == "win32":
        import winreg
        places = []
        for file, (folder, *_) in WINDOWS.items():
            for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                with contextlib.suppress(OSError):
                    places.append(winreg.QueryValue(root, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{file}").strip('"'))
            places += [rf"{os.environ[base]}\{folder}\Application\{file}" for base in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA") if base in os.environ]
    elif sys.platform == "darwin":
        places = [f"/Applications/{name}.app/Contents/MacOS/{name}" for name in MAC]
    else:
        places = [path for name in LINUX if (path := shutil.which(name))]
    return list(dict.fromkeys(place for place in places if Path(place).is_file()))


def is_forbidden(browser: str) -> bool:
    """Whether the owner of a Windows computer doesn't allow this browser without a window."""
    if sys.platform != "win32":
        return False
    import winreg
    folder, setting, off = WINDOWS[PureWindowsPath(browser).name.lower()]
    for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        with contextlib.suppress(OSError), winreg.OpenKey(root, rf"SOFTWARE\Policies\{folder}") as key:
            return winreg.QueryValueEx(key, setting)[0] == off
    return False


class Handler(BaseHTTPRequestHandler):
    """Hands out the work and takes the results, but only at an address with a secret in it."""

    def __init__(self, *args, secret: str, work: dict, results: queue.Queue, **kwargs) -> None:
        self.pages = {
            f"/{secret}/": ("text/html", OUTER),
            f"/{secret}/page.js": ("text/javascript", SCRIPT.read_text(encoding="utf-8")),
            f"/{secret}/work": ("application/json", json.dumps(work)),
        }
        self.inbox = f"/{secret}/result"
        self.results = results
        super().__init__(*args, **kwargs)

    def log_message(self, *args) -> None:
        pass

    def reply(self, status: int, kind: str = "text/plain", body: str = "") -> None:
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Security-Policy", RULES)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path in self.pages:
            self.reply(200, *self.pages[self.path])
        else:
            self.reply(404)

    def do_POST(self) -> None:
        if self.path == self.inbox:
            self.results.put(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.reply(200)
        else:
            self.reply(404)


def stop(process: subprocess.Popen) -> None:
    """Stop the program and anything it started."""
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
    else:
        with contextlib.suppress(ProcessLookupError):  # It may have ended by itself.
            os.killpg(process.pid, signal.SIGKILL)
    process.wait()


@contextlib.contextmanager
def without_window(browser: str, address: str) -> Iterator[tuple[subprocess.Popen, Path]]:
    """Start a browser with an empty profile of its own, and remove both afterwards."""
    if is_forbidden(browser):
        raise NoAnswer("The owner of this computer doesn't allow this browser without a window.")
    profile = Path(tempfile.mkdtemp(prefix=f"homegrown-{os.getpid()}-"))
    process, log = None, profile / "log.txt"
    try:
        with open(log, "wb") as file:
            process = subprocess.Popen([browser, *OPTIONS, f"--user-data-dir={profile}", address], stdin=subprocess.DEVNULL, stdout=file, stderr=file, start_new_session=True)
        yield process, log
    finally:
        if process:
            stop(process)
        for _ in range(30):  # Windows can hold on to the files for a moment.
            shutil.rmtree(profile, ignore_errors=True)
            if not profile.exists():
                break
            time.sleep(0.1)


def wait_for(results: queue.Queue, count: int, limit: float, process: subprocess.Popen | None = None, log: Path | None = None) -> Iterator[dict]:
    late = time.monotonic() + PATIENCE
    for number in range(count):
        while results.empty():
            closed = process and process.poll() is not None
            if closed and not number:  # To finish an update, a browser closes and starts again by itself.
                late = min(late, time.monotonic() + 10)
            if time.monotonic() > late:
                ending = f"It closed by itself (code {process.returncode})." if closed else "It did not answer."
                raise NoAnswer("\n".join([ending, *(log.read_text(encoding="utf-8", errors="replace").splitlines()[-3:] if log else [])]))
            time.sleep(0.05)
        yield results.get()
        late = time.monotonic() + limit + 5


def use_pages(uses: list[dict], browser: str | None, limit: float = LIMIT) -> Iterator[dict]:
    """Do the steps of every use on its page, and give each result as soon as it is there. Without a browser, this happens in a normal window of the player's own."""
    done = 0
    while done < len(uses):
        results, secret = queue.Queue(), secrets.token_urlsafe(16)
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, secret=secret, work={"uses": uses[done:], "limit": limit}, results=results)) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            address = f"http://127.0.0.1:{server.server_port}/{secret}/"
            if not browser:
                webbrowser.open(address)
            try:
                with without_window(browser, address) if browser else contextlib.nullcontext((None, None)) as started:
                    for result in wait_for(results, len(uses) - done, limit, *started):
                        done += 1
                        yield result
                        if result.get("stopped"):  # Its program can still be busy and hold up the next page, so that one gets a new browser.
                            break
            except OSError as error:
                raise NoAnswer(f"It could not be started: {error}") from error
            finally:
                server.shutdown()


works = []  # The browser that did it last time.


def use_anywhere(uses: list[dict], limit: float = LIMIT) -> Iterator[dict]:
    """Use pages in the first browser that can do it. If none can without a window, a normal window opens."""
    done = 0
    for browser in sorted([*find_browsers(), None], key=lambda browser: browser not in works):
        with contextlib.suppress(NoAnswer):
            for result in use_pages(uses[done:], browser, limit):
                works[:], done = [browser], done + 1
                yield result
            return
    raise Refused("No browser on this computer could try out the page. This shows why: python -m engine.try_browser")
