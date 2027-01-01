"""Shows whether Homegrown can check web pages on this computer, and if not, why. Run it with: python -m engine.try_browser"""
import os
import re
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .page import NoAnswer, find_browsers, use_pages

GUESTS = """<h1>Guests</h1><label>Name <input></label><button>Add</button><ul></ul><p></p>
<script>
  const names = JSON.parse(localStorage.getItem('names') ?? '[]');
  const show = () => { document.querySelector('ul').innerHTML = names.map((name, n) => `<li>${n + 1}. ${name}</li>`).join(''); };
  document.querySelector('button').onclick = () => {
    names.push(document.querySelector('input').value);
    localStorage.setItem('names', JSON.stringify(names));
    show();
  };
  setTimeout(() => { document.querySelector('p').textContent = 'Time is up'; }, 20000);
  show();
</script>"""
SENDS = """<script>
  fetch('ADDRESS').catch(() => 0);
  navigator.sendBeacon('ADDRESS');
  new Image().src = 'ADDRESS';
  location.href = 'ADDRESS';
</script>"""
ADD = [{"do": "type", "into": "Name", "text": "Ada"}, {"do": "click", "on": "Add"}]
ADDED = {"do": "see", "text": "1. Ada"}
# What the browser has to do, a page, the steps to take on it, and the problem they have to end with.
TESTS = [
    ("starts", "<script>document.write(navigator.userAgent)</script>", [], ""),
    ("types, clicks, and reads", GUESTS, [*ADD, ADDED], ""),
    ("still has saved data when a page is opened again", GUESTS, [*ADD, {"do": "reload"}, ADDED], ""),
    ("skips 20 seconds of waiting", GUESTS, [{"do": "wait", "seconds": 20}, {"do": "see", "text": "Time is up"}], ""),
    ("keeps a page from sending anything out", SENDS, [], "tried to open another address"),
    ("stops a page that never finishes", "<button onclick='while (true) {}'>Go</button>", [{"do": "click", "on": "Go"}], "still busy"),
    ("goes on with the next page after that", GUESTS, [*ADD, ADDED], ""),
]


class Outside(BaseHTTPRequestHandler):
    """Plays the rest of the world. Nothing should ever arrive here."""

    def log_message(self, *args) -> None:
        pass

    def do_GET(self) -> None:
        self.server.arrived += 1
        self.send_response(200)
        self.end_headers()

    do_POST = do_GET


def show(works: bool, words: str, problem: str) -> bool:
    print(f"  ok  {words}" if works else f"  no  {words}: " + problem.replace("\n", "\n      "), flush=True)
    return works


def try_out(browser: str | None) -> bool:
    """Show line by line what a browser can do on this computer."""
    good, last = [], time.monotonic()
    with ThreadingHTTPServer(("127.0.0.1", 0), Outside) as outside:
        outside.arrived = 0
        threading.Thread(target=outside.serve_forever, daemon=True).start()
        uses = [{"page": page.replace("ADDRESS", f"http://127.0.0.1:{outside.server_port}/"), "steps": steps} for _, page, steps, _ in TESTS]
        try:
            for (words, page, _, ending), result in zip(TESTS, use_pages(uses, browser)):
                now = time.monotonic()
                problem = "; ".join(filter(None, [result["problem"], *result["errors"]]))
                if page == SENDS:
                    time.sleep(0.2)  # Whatever gets out has arrived by then.
                    problem = "Something got out." if outside.arrived else problem
                if not good and (version := re.search(r"(?:Chrome|Firefox)/(\d+)", result["screen"])):
                    words += f", version {version[1]}"
                good.append(show(ending in problem if ending else not problem, f"{words} ({now - last:.1f} s)", problem or "Nothing stopped it."))
                last = now
        except NoAnswer as error:
            good.append(show(False, TESTS[len(good)][0], str(error)))
        outside.shutdown()
    if browser:
        left = [str(folder) for folder in Path(tempfile.gettempdir()).glob(f"homegrown-{os.getpid()}-*")]
        show(not left, "leaves nothing behind", f"Still there: {', '.join(left)}")
    return len(good) == len(TESTS) and all(good)


def main() -> None:
    print("This tries out whether Homegrown can check web pages here. It takes about 15 seconds, or up to two minutes if a browser doesn't answer.")
    browsers = find_browsers()
    for browser in browsers:
        print(f"\nWithout a window: {browser}", flush=True)
        if try_out(browser):
            print("\nThis computer can check web pages.")
            return
    if not browsers:
        print("\nEdge and Chrome were not found.")
    print("\nIn a normal window. Please leave it in front until it is finished.", flush=True)
    if not try_out(None):
        sys.exit("\nThis computer can't check web pages yet.")
    print("\nThis computer can check web pages, but only while a browser window is open.")


if __name__ == "__main__":
    main()
