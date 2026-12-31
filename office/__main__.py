import json
import secrets
import sys
import urllib.error
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from benchmark.__main__ import call

WEB = Path(__file__).parent / "web"
PORT = 8765
SPEED_PROMPT = "Write a long text adventure game in Python with at least ten rooms. Reply with code only."
SPEED_TOKENS = 120


class Handler(SimpleHTTPRequestHandler):
    # Windows can report .js files as plain text, which browsers refuse to run.
    extensions_map = {
        ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8", ".woff2": "font/woff2", "": "application/octet-stream",
    }

    def __init__(self, *args, token: str, **kwargs) -> None:
        self.token = token
        super().__init__(*args, directory=str(WEB), **kwargs)

    def log_message(self, *args) -> None:
        pass

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def reply(self, status: int, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:
        if not secrets.compare_digest(self.headers.get("X-Token", ""), self.token):
            self.reply(403, {"error": "Open the office from the link in the terminal."})
            return
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        try:
            if self.path == "/api/models":
                self.reply(200, {"models": sorted(item["name"] for item in call("/api/tags")["models"])})
            elif self.path == "/api/speed":
                self.reply(200, measure_speed(body["model"]))
            else:
                self.reply(404, {"error": "Not found"})
        except urllib.error.HTTPError as error:
            self.reply(502, {"error": f"Ollama could not run that model ({error.code})."})
        except (urllib.error.URLError, TimeoutError):
            self.reply(502, {"error": "Ollama is not answering. Open the Ollama app, then try again."})


def measure_speed(model: str) -> dict:
    """Ask for the same text every time, so only the speed can differ."""
    response = call("/api/chat", {
        "model": model, "stream": False, "think": False,
        "messages": [{"role": "user", "content": SPEED_PROMPT}],
        "options": {"temperature": 0, "seed": 1, "num_ctx": 4096, "num_predict": SPEED_TOKENS},
    }, 600)
    return {"tokens": response["eval_count"], "tokens_per_second": response["eval_count"] / response["eval_duration"] * 1e9}


def make_server(port: int, token: str) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, token=token))


def main() -> None:
    token = secrets.token_urlsafe(16)
    try:
        server = make_server(PORT, token)
    except OSError:
        sys.exit(f"Port {PORT} is busy. The office may already be open in another window.")
    # The part after # stays in the browser and is never sent over the network.
    address = f"http://127.0.0.1:{PORT}/#{token}"
    print(f"The office is open at {address}\nPress Ctrl+C here to close it.", flush=True)
    webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nOffice closed.")


if __name__ == "__main__":
    main()
