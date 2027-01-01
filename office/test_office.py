import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from . import __main__ as office


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.server = office.make_server(0, "secret", Path(cls.folder.name))
        cls.address = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.folder.cleanup()

    def post(self, path, token="secret", body=b"{}"):
        request = urllib.request.Request(self.address + path, body, {"X-Token": token})
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            with error:
                return error.code, error.read()

    def test_only_this_computer_can_connect(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")

    def test_a_busy_port_is_noticed(self):
        with self.assertRaises(OSError):
            office.make_server(self.server.server_port, "secret", Path(self.folder.name))

    def test_files_have_the_right_type(self):
        for name, kind in (("", "text/html"), ("main.js", "text/javascript"), ("style.css", "text/css"), ("vendor/fonts/jost.woff2", "font/woff2"), ("view/sky.webp", "image/webp")):
            with urllib.request.urlopen(f"{self.address}/{name}") as response:
                self.assertTrue(response.headers["Content-Type"].startswith(kind), name)

    def test_a_page_of_the_ai_cannot_open_other_addresses(self):
        for name in ("", "page.js", "main.js"):
            with urllib.request.urlopen(f"{self.address}/{name}") as response:
                self.assertEqual(response.headers["Content-Security-Policy"], "frame-src 'none'")
                response.read()
        for name in ("page.py", "../engine/page.js", "../engine/page.py", "core.py"):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(f"{self.address}/{name}")
            caught.exception.close()

    def test_office_works_offline(self):
        for path in office.WEB.glob("*.*"):
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"https?://", path.name)

    def test_token_is_required(self):
        with patch.object(office, "call") as call:
            self.assertEqual(self.post("/api/models", token="wrong")[0], 403)
            self.assertEqual(self.post("/api/speed", token="")[0], 403)
            call.assert_not_called()

    def test_quest_over_the_network(self):
        def play(action, **body):
            status, reply = self.post(f"/api/quest/{action}", body=json.dumps({"quest": "quiz", **body}).encode())
            return status, json.loads(reply)

        self.assertEqual(self.post("/api/quest/start", token="wrong", body=b'{"quest": "quiz"}')[0], 403)
        self.assertFalse(json.loads(self.post("/api/progress")[1])["progress"]["quests"][0]["started"])
        self.assertEqual(play("review")[0], 409)
        self.assertEqual(play("start", quest="../quiz")[0], 409)
        self.assertTrue(play("start")[1]["progress"]["quests"][0]["started"])
        self.assertEqual(play("run", typed=[])[0], 409)
        play("allow")
        self.assertTrue(play("run", typed=[])[1]["waiting"])
        self.assertFalse(play("review")[1]["review"]["approved"])
        self.assertEqual(play("predict", guess="1")[0], 409)
        self.assertEqual(play("start", quest="lunch")[0], 409)
        self.assertEqual(play("erase")[0], 409)

    def test_team_over_the_network(self):
        self.assertEqual(self.post("/api/team/look", token="wrong")[0], 403)
        self.assertIsNone(json.loads(self.post("/api/team/look")[1])["team"]["open"])
        self.assertEqual(self.post("/api/team/status")[0], 409)
        idea = json.dumps({"title": "Calc", "text": "a calculator"}).encode()
        with patch("engine.ollama.installed", return_value=["other"]):
            status, body = self.post("/api/team/new", body=idea)
        self.assertEqual(status, 502)
        self.assertIn(b"ollama pull", body)

    def test_models_and_speed(self):
        with patch.object(office, "call", return_value={"models": [{"name": "b"}, {"name": "a"}]}):
            self.assertEqual(self.post("/api/models"), (200, b'{"models": ["a", "b"]}'))
        with patch.object(office, "call", return_value={"eval_count": 120, "eval_duration": 20 * 10**9}):
            self.assertEqual(self.post("/api/speed", body=b'{"model": "a"}'), (200, b'{"tokens": 120, "tokens_per_second": 6.0}'))

    def test_ollama_closed(self):
        with patch.object(office, "call", side_effect=urllib.error.URLError("refused")):
            status, body = self.post("/api/models")
        self.assertEqual(status, 502)
        self.assertIn(b"Open the Ollama app", body)


if __name__ == "__main__":
    unittest.main()
