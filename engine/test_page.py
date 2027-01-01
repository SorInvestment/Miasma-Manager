import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stdout
from functools import partial
from pathlib import Path
from unittest import mock

from . import page, try_browser
from .page import NoAnswer, find_browsers, is_forbidden, use_pages

BROWSER = next(iter(find_browsers()), None)
PATHS, RULES = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths", r"SOFTWARE\Policies"
ask = urllib.request.build_opener(urllib.request.ProxyHandler({})).open


@unittest.skipUnless(BROWSER, "This needs Edge, Chrome, or Chromium.")
class RealBrowser(unittest.TestCase):
    def use(self, html: str, *steps: dict) -> dict:
        [result] = use_pages([{"page": html, "steps": steps}], BROWSER, 3)
        return result

    def test_this_computer_can_check_pages(self) -> None:
        with mock.patch.object(try_browser, "use_pages", partial(use_pages, limit=2)), redirect_stdout(io.StringIO()) as screen:
            works = try_browser.try_out(BROWSER)
        self.assertTrue(works, screen.getvalue())
        self.assertNotIn("  no  ", screen.getvalue())

    def test_a_page_that_reports_success_by_itself_is_not_believed(self) -> None:
        result = self.use("""<p>Hi</p><script>
            const fake = { problem: null, screen: 'Total: 5', errors: [] }, [, secret] = document.documentElement.outerHTML.match(/"secret":"(.+?)"/) ?? [];
            parent.postMessage(fake, '*');
            parent.postMessage({ ...fake, secret }, '*');
            fetch(document.baseURI + 'result', { method: 'POST', mode: 'no-cors', body: JSON.stringify(fake) }).catch(() => 0);
        </script>""", {"do": "see", "text": "Total: 5"})
        self.assertEqual([result["problem"], result["screen"]], ['The page doesn\'t show "Total: 5".', "Hi"])
        self.assertRegex(result["errors"][0], "tried to load http://127.0.0.1:.+/result")

    def test_errors_on_the_page_are_told(self) -> None:
        result = self.use("<button onclick='add()'>Add</button><script>Promise.reject(new Error('no food'))</script>", {"do": "click", "on": "add"})
        self.assertEqual(result["errors"], ["The page has an error: no food", "The page has an error: Uncaught ReferenceError: add is not defined (line 1)"])

    def test_a_missing_button_is_named_along_with_the_ones_that_are_there(self) -> None:
        result = self.use("<button>Save</button><button hidden>Add</button><button>Clear all</button>", {"do": "click", "on": "Add"})
        self.assertEqual(result["problem"], 'There is no button "Add". The page has: Save, Clear all.')

    def test_time_only_passes_while_a_step_waits(self) -> None:
        result = self.use("""<p></p><script>
            const began = Date.now();
            let steps = 0, drawings = 0;
            setInterval(() => steps++, 10);
            const draw = () => { drawings++; requestAnimationFrame(draw); };
            draw();
            setTimeout(() => { document.querySelector('p').textContent = `${steps} steps and ${drawings} drawings in ${(Date.now() - began) / 1000} seconds`; }, 60000);
        </script>""", {"do": "wait", "seconds": 60})
        self.assertEqual(result, {"problem": None, "screen": "6000 steps and 3600 drawings in 60 seconds", "errors": []})

    def test_a_timer_that_starts_itself_again_at_once_is_not_an_endless_loop(self) -> None:
        result = self.use("<p>0</p><script>const count = () => { document.querySelector('p').textContent++; setTimeout(count); }; count();</script>", {"do": "wait", "seconds": 1})
        self.assertEqual(result["problem"], None)
        self.assertGreater(int(result["screen"]), 500)


def python_plays(code: str, **changes: object) -> mock._patch:
    """Python runs this code in place of a browser. The address is its last argument."""
    return mock.patch.multiple(page, **{"OPTIONS": ["-c", code], "PATIENCE": 1, "is_forbidden": lambda browser: False} | changes)


class OtherBrowsers(unittest.TestCase):
    def tearDown(self) -> None:
        self.assertEqual(list(Path(tempfile.gettempdir()).glob(f"homegrown-{os.getpid()}-*")), [])

    def test_a_browser_that_closes_says_why(self) -> None:
        with python_plays("raise SystemExit('Not allowed here.')"), self.assertRaises(NoAnswer) as caught:
            list(use_pages([{}], sys.executable))
        self.assertEqual(str(caught.exception), "It closed by itself (code 1).\nNot allowed here.")

    def test_a_browser_that_never_answers_is_stopped(self) -> None:
        with python_plays("import time; time.sleep(60)"):
            with self.assertRaisesRegex(NoAnswer, "did not answer"):
                list(use_pages([{}], sys.executable))
            with page.without_window(sys.executable, "") as (process, _):
                self.assertIsNone(process.poll())
            self.assertIsNotNone(process.poll())

    def test_a_browser_that_is_not_there(self) -> None:
        with python_plays(""), self.assertRaisesRegex(NoAnswer, "could not be started"):
            list(use_pages([{}], "no such browser"))

    def test_a_browser_can_close_and_start_again_by_itself(self) -> None:
        second = "import sys, urllib.request; urllib.request.build_opener(urllib.request.ProxyHandler({})).open(sys.argv[1] + 'result', b'{}')"
        with python_plays(f"import subprocess, sys; subprocess.Popen([sys.executable, '-c', {second!r}, sys.argv[-1]])", PATIENCE=20):
            self.assertEqual(list(use_pages([{}], sys.executable)), [{}])

    def test_a_forbidden_browser_is_not_even_started(self) -> None:
        with python_plays("", is_forbidden=lambda browser: True), mock.patch.object(page.subprocess, "Popen") as start, self.assertRaisesRegex(NoAnswer, "doesn't allow"):
            list(use_pages([{}], sys.executable))
        start.assert_not_called()

    def test_the_normal_browser_gets_the_work_but_nobody_without_the_secret(self) -> None:
        def visit(address: str) -> None:
            start = address.rsplit("/", 2)[0]
            for other in ("/", "/work", "/result", "/wrong/work"):
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    ask(start + other, b"{}" if other == "/result" else None)
                caught.exception.close()
            with ask(address + "work") as answer:
                work = json.load(answer)
            ask(address + "result", json.dumps({"problem": None, "screen": work["uses"][0]["page"]}).encode()).close()

        with mock.patch.object(page.webbrowser, "open", visit):
            self.assertEqual(list(use_pages([{"page": "Hi", "steps": []}], None)), [{"problem": None, "screen": "Hi"}])


class Registry:
    """A small copy of the one in Windows."""
    HKEY_LOCAL_MACHINE, HKEY_CURRENT_USER = "computer", "user"

    def __init__(self, values: dict) -> None:
        self.values = values

    def QueryValueEx(self, key: tuple, name: str) -> tuple:
        if (*key, name) not in self.values:
            raise FileNotFoundError
        return self.values[(*key, name)], 0

    def QueryValue(self, root: str, path: str) -> str:
        return self.QueryValueEx((root, path), "")[0]

    def OpenKey(self, root: str, path: str) -> contextlib.AbstractContextManager:
        return contextlib.nullcontext((root, path))


class Windows(unittest.TestCase):
    def on(self, values: dict) -> None:
        for patch in (mock.patch.object(sys, "platform", "win32"), mock.patch.dict(sys.modules, winreg=Registry(values)), mock.patch.dict(os.environ, clear=True)):
            patch.start()
            self.addCleanup(patch.stop)

    def test_it_says_where_the_browsers_are(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            edge, chrome = Path(folder, "msedge.exe"), Path(folder, "chrome.exe")
            edge.touch()
            chrome.touch()
            self.on({
                ("computer", rf"{PATHS}\msedge.exe", ""): str(edge), ("user", rf"{PATHS}\msedge.exe", ""): str(edge),
                ("computer", rf"{PATHS}\chrome.exe", ""): str(Path(folder, "removed.exe")), ("user", rf"{PATHS}\chrome.exe", ""): f'"{chrome}"',
            })
            self.assertEqual(find_browsers(), [str(edge), str(chrome)])

    def test_its_owner_can_forbid_a_browser_without_a_window(self) -> None:
        edge, chrome = r"C:\Edge\msedge.exe", r"C:\Chrome\Chrome.exe"
        for browser, values, forbidden in [
            (edge, {}, False),
            (edge, {("computer", rf"{RULES}\Microsoft\Edge", "HeadlessModeEnabled"): 0}, True),
            (edge, {("computer", rf"{RULES}\Microsoft\Edge", "HeadlessModeEnabled"): 1, ("user", rf"{RULES}\Microsoft\Edge", "HeadlessModeEnabled"): 0}, False),
            (chrome, {("computer", rf"{RULES}\Microsoft\Edge", "HeadlessModeEnabled"): 0}, False),
            (chrome, {("user", rf"{RULES}\Google\Chrome", "HeadlessMode"): 1}, False),
            (chrome, {("user", rf"{RULES}\Google\Chrome", "HeadlessMode"): 2}, True),
        ]:
            with self.subTest(browser=browser, values=values):
                self.on(values)
                self.assertEqual(is_forbidden(browser), forbidden)


class LaptopTest(unittest.TestCase):
    def says(self, *works: str | None, found: tuple = ("Edge", "Chrome")) -> str:
        """What it says if only these browsers work. None is the normal window."""
        with mock.patch.multiple(try_browser, find_browsers=lambda: list(found), try_out=lambda browser: browser in works), redirect_stdout(io.StringIO()) as screen:
            try:
                try_browser.main()
            except SystemExit as error:
                print(error.code)
        return screen.getvalue()

    def test_one_browser_without_a_window_is_enough(self) -> None:
        self.assertTrue(self.says("Edge").endswith("\nThis computer can check web pages.\n"))
        self.assertNotIn("Chrome", self.says("Edge"))
        self.assertTrue(self.says("Chrome").endswith("\nThis computer can check web pages.\n"))

    def test_the_normal_window_is_the_second_way(self) -> None:
        self.assertIn("but only while a browser window is open", self.says(None))
        self.assertIn("Edge and Chrome were not found.", self.says(None, found=()))

    def test_it_says_when_nothing_works(self) -> None:
        self.assertTrue(self.says().endswith("\nThis computer can't check web pages yet.\n"))


if __name__ == "__main__":
    unittest.main()
