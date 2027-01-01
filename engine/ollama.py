"""Talks to Ollama on this computer."""
import http.client
import json
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

ADDRESS = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen3.5:4b"
CONTEXT = 8192
LONGEST_REPLY = 2048
# While a model is loaded, Ollama keeps about 250 MB for each earlier question, up to 8 GB. A laptop with 16 GB doesn't have that much to spare.
MOST_QUESTIONS = 10
# A proxy set for the whole computer would send prompts through another machine, so never use one.
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))
loaded = [None, 0]  # The model that answered last, and how many questions it got since it was loaded.


class ModelError(Exception):
    """The model could not answer. The message is written for the player."""


@dataclass(frozen=True)
class Reply:
    text: str
    cut_off: bool = False


def request(path: str, body: dict | None = None, timeout: float = 600):
    data = json.dumps(body).encode() if body is not None else None
    try:
        return LOCAL.open(urllib.request.Request(ADDRESS + path, data, {"Content-Type": "application/json"}), timeout=timeout)
    except urllib.error.HTTPError as error:
        raise ModelError(f"Ollama could not do that: {json.load(error).get('error', error.code)}") from error
    except OSError as error:
        raise ModelError("Ollama is not answering. Open the Ollama app, then try again.") from error


def installed() -> list[str]:
    with request("/api/tags", timeout=10) as response:
        return sorted(model["name"] for model in json.load(response)["models"])


def check_ready(model: str) -> None:
    if model not in installed():
        raise ModelError(f"Download the AI model first. Type this in a terminal: ollama pull {model}")


def make_room(model: str) -> None:
    """Unload the model before it takes too much memory, and before another one is loaded."""
    last, questions = loaded
    loaded[:] = (model, questions + 1) if last == model and questions < MOST_QUESTIONS else (model, 1)
    if last and loaded[1] == 1:
        with request("/api/generate", {"model": last, "keep_alive": 0}, 60) as response:
            response.read()


def chat(
    model: str, messages: list[dict], *, seed: int = 1, temperature: float = 0.2, longest: int = LONGEST_REPLY,
    schema: dict | None = None, on_text: Callable[[str], None] = lambda text: None,
) -> Reply:
    # Ollama silently drops the start of a prompt that is too long, and the model would then guess.
    if sum(len(message["content"]) for message in messages) / 3 > CONTEXT - LONGEST_REPLY:
        raise ModelError("This is too much code for the model to read at once. Split the project into smaller files.")
    make_room(model)
    body = {
        "model": model, "messages": messages, "think": False,
        "options": {"temperature": temperature, "seed": seed, "num_ctx": CONTEXT, "num_predict": longest},
    }
    if schema:
        body["format"] = schema
    text, last = "", {}
    try:
        with request("/api/chat", body) as response:
            for line in response:
                last = json.loads(line)
                if "error" in last:
                    raise ModelError(f"The model stopped: {last['error']}")
                text += last["message"]["content"]
                on_text(last["message"]["content"])
    except (OSError, http.client.HTTPException) as error:
        raise ModelError("Ollama stopped answering. Open the Ollama app, then try again.") from error
    if not last.get("done"):
        raise ModelError("Ollama closed before the answer was finished. Try again.")
    return Reply(text, last.get("done_reason") == "length")
