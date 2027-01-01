import json
import secrets
import sys
import urllib.error
import webbrowser
from collections.abc import Callable
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from benchmark.__main__ import call
from engine import ollama
from engine.core import claim
from engine.project import Refused

from .game import QUESTS, Game
from .team import Team

WEB = Path(__file__).parent / "web"
PAGE_SCRIPT = Path(__file__).parent.parent / "engine" / "page.js"  # It locks a page in, for the checks and for the player.
PLAYER_FOLDER = Path(__file__).parent.parent / "my_office"
PORT = 8765
SPEED_PROMPT = "Write a long text adventure game in Python with at least ten rooms. Reply with code only."
SPEED_TOKENS = 120


class Handler(SimpleHTTPRequestHandler):
    # Windows can report .js files as plain text, which browsers refuse to run.
    extensions_map = {
        ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8", ".woff2": "font/woff2", ".webp": "image/webp", "": "application/octet-stream",
    }

    def __init__(self, *args, token: str, game: Game, team: Team, **kwargs) -> None:
        self.token = token
        self.game = game
        self.team = team
        super().__init__(*args, directory=str(WEB), **kwargs)

    def log_message(self, *args) -> None:
        pass

    def translate_path(self, path: str) -> str:
        return str(PAGE_SCRIPT) if path == "/page.js" else super().translate_path(path)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        # A page that the AI wrote stands in a frame, and this keeps it from opening any address there.
        self.send_header("Content-Security-Policy", "frame-src 'none'")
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
            elif self.path == "/api/progress":
                self.reply(200, {"progress": self.game.status()})
            elif self.path.startswith("/api/quest/"):
                answer = self.play(self.path.removeprefix("/api/quest/"), body)
                self.reply(200, {**(answer or {}), "progress": self.game.status()})
            elif self.path.startswith("/api/team/"):
                answer = self.team.do(self.path.removeprefix("/api/team/"), body)
                self.reply(200, {**(answer or {}), "team": self.team.status()})
            else:
                self.reply(404, {"error": "Not found"})
        except Refused as error:
            self.reply(409, {"error": str(error)})
        except ollama.ModelError as error:
            self.reply(502, {"error": str(error)})
        except urllib.error.HTTPError as error:
            self.reply(502, {"error": f"Ollama could not run that model ({error.code})."})
        except (urllib.error.URLError, TimeoutError):
            self.reply(502, {"error": "Ollama is not answering. Open the Ollama app, then try again."})
        except OSError as error:
            self.reply(500, {"error": f"Your work could not be saved: {error}"})

    def play(self, action: str, body: dict) -> dict | None:
        quest, code = body.get("quest"), body.get("code")
        if quest not in QUESTS:
            raise Refused("There is no quest with that name.")
        if action == "start":
            return self.game.start(quest)
        self.game.save(quest, code)
        if action == "allow":
            return self.game.change(quest, "allowed = 1")
        if action == "predict":
            return self.game.predict(quest, body["guess"])
        if action == "prove":
            return self.game.prove(quest, body["typed"])
        if action == "explain":
            return self.game.explain(quest, body["why"])
        if action == "run":
            return self.game.run(quest, code, body["typed"])
        if action == "review":
            return self.game.review(quest, code)
        if action == "show":
            return self.game.show(quest)
        if action != "save":
            raise Refused("There is nothing by that name.")


def measure_speed(model: str) -> dict:
    """Ask for the same text every time, so only the speed can differ."""
    response = call("/api/chat", {
        "model": model, "stream": False, "think": False,
        "messages": [{"role": "user", "content": SPEED_PROMPT}],
        "options": {"temperature": 0, "seed": 1, "num_ctx": 4096, "num_predict": SPEED_TOKENS},
    }, 600)
    return {"tokens": response["eval_count"], "tokens_per_second": response["eval_count"] / response["eval_duration"] * 1e9}


class Server(ThreadingHTTPServer):
    # On Windows, this would let two programs share the port, and the page could reach the wrong one.
    allow_reuse_address = sys.platform != "win32"


def make_server(port: int, token: str, folder: Path = PLAYER_FOLDER, chat: Callable = ollama.chat) -> Server:
    return Server(("127.0.0.1", port), partial(Handler, token=token, game=Game(folder), team=Team(folder, chat)))


def main() -> None:
    token = secrets.token_urlsafe(16)
    try:
        only_one = claim(PLAYER_FOLDER)
        server = make_server(PORT, token)
    except Refused as error:
        sys.exit(str(error))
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
    only_one.close()


if __name__ == "__main__":
    main()
