import re
import unittest
from dataclasses import replace

from .agent import keep_rest, task_messages
from .features import one_file, run_features
from .libraries import FOLDER, LIBRARIES, keep_tag, put_in, used
from .page import find_browsers, use_pages
from .project import PAGE, Refused
from .starts import STARTS

BROWSER = next(iter(find_browsers()), None)
# The only internet addresses in all of the library files. None of them is ever opened: they stand in comments, in a message, or are only names.
ADDRESSES = {
    "chart/chart.js": {"www.chartjs.org", "github.com/kurkle/color#readme"},
    "tabulator/tabulator.js": {"www.w3.org/2000/svg"},
    "sql/sql.js": {"github.com/kripken/emscripten/issues/5820", "github.com/sql-js/sql.js/issues/635", "github.com/sql-js/sql.js/pull/647"},
}
MONEY = [20, 50, 100, 200]


class Files(unittest.TestCase):
    def test_nothing_but_the_listed_files_is_there(self) -> None:
        listed = {f"{library.name}/{name}" for library in LIBRARIES.values() for name in [*library.files, "LICENSE", "commands.md"]}
        self.assertEqual({path.relative_to(FOLDER).as_posix() for path in FOLDER.rglob("*") if path.is_file()}, listed)
        self.assertLessEqual(len(LIBRARIES), 5)

    def test_every_file_is_the_one_that_was_chosen(self) -> None:
        for library in LIBRARIES.values():
            self.assertIn("<script>", library.code)

    def test_a_changed_file_is_never_used(self) -> None:
        changed = replace(LIBRARIES["kontra"], files={"kontra.js": "0" * 64})
        with self.assertRaisesRegex(Refused, "not the one that belongs to this app"):
            changed.code

    def test_every_license_is_there_and_allows_this(self) -> None:
        for library in LIBRARIES.values():
            text = (FOLDER / library.name / "LICENSE").read_text(encoding="utf-8")
            self.assertIn("free of charge", text)
            self.assertIn("without limitation the rights", text.replace("\n", " "))
            self.assertIn("Copyright (c)", text)
            self.assertIn("MIT", library.license)

    def test_no_address_but_the_known_ones(self) -> None:
        for path in FOLDER.rglob("*"):
            if path.is_file() and path.name != "LICENSE":
                found = {address.rstrip(".") for address in re.findall(r"""https?://([^\s"'`)\\]+)""", path.read_text(encoding="utf-8"))}
                self.assertEqual(found, ADDRESSES.get(path.relative_to(FOLDER).as_posix(), set()), path.name)

    def test_the_short_pages_are_short(self) -> None:
        for library in LIBRARIES.values():
            self.assertLessEqual(len(library.commands.split()), 400, library.name)


class Pages(unittest.TestCase):
    def files(self, name: str) -> dict[str, str]:
        files = STARTS["tracker"].files
        return files | {"index.html": files["index.html"].replace('<script src="script.js">', f'{LIBRARIES[name].tag}\n  <script src="script.js">')}

    def test_a_page_gets_only_the_library_that_it_asks_for(self) -> None:
        self.assertNotIn("Chart.js", one_file(STARTS["tracker"].files))
        page = one_file(self.files("chart"))
        self.assertIn("Chart.js v4.6.5", page)
        self.assertNotIn('src="chart.js"', page)
        self.assertNotIn("Tabulator", page)
        self.assertEqual(put_in('<script src="//example.com/chart.js"></script>'), '<script src="//example.com/chart.js"></script>')

    def test_an_agent_is_told_about_it(self) -> None:
        task = {"title": "A chart", "goal": "Show a chart.", "files": PAGE, "checks": [], "note": "", "agent": "upgrader"}
        rules, request = (message["content"] for message in task_messages(task, self.files("chart"), [], []))
        self.assertIn("with Chart.js 4.6.5 and nothing else", rules)
        self.assertIn(LIBRARIES["chart"].commands, request)
        rules, request = (message["content"] for message in task_messages(task, STARTS["tracker"].files, [], []))
        self.assertIn("with no libraries and nothing from the internet.", rules)
        self.assertNotIn("Chart.js", request)

    def test_the_line_with_the_library_cannot_get_lost(self) -> None:
        old, new = self.files("sql")["index.html"], STARTS["tracker"].files["index.html"]
        self.assertEqual(used({"index.html": keep_rest(old, new, "index.html")[0]}).name, "sql")
        self.assertEqual(keep_tag(old, old), old)
        self.assertEqual(keep_tag(new, new), new)

    @unittest.skipUnless(BROWSER, "This needs Edge, Chrome, or Chromium.")
    def test_a_mistake_in_the_script_has_the_right_line(self) -> None:
        files = self.files("sql")
        check = {"kind": "own", "steps": [], "saved": {}, "now": 1_767_279_600_000, "shown": True, "words": "My expenses"}
        [result] = run_features(files | {"script.js": files["script.js"] + "\nmissing();\n"}, [check])
        line = len(files["script.js"].splitlines()) + 2
        self.assertIn(f"missing is not defined (script.js, line {line})", result["problem"])


@unittest.skipUnless(BROWSER, "This needs Edge, Chrome, or Chromium.")
class Charts(unittest.TestCase):
    """The same chart can be drawn in many ways. The checks must not care which one it is."""

    def problems(self, pages: dict[str, str], *steps: dict) -> dict[str, str | None]:
        results = use_pages([{"page": page, "steps": [{"do": "wait", "seconds": 2}, *steps]} for page in pages.values()], BROWSER)
        return {name: "; ".join(result["errors"]) or result["problem"] for name, result in zip(pages, results)}

    def chart(self, kind: str, data: str, more: str = "", options: str = "") -> str:
        return put_in(f"""<div style="width: 500px; height: 300px"><canvas id="c"></canvas></div><script src="chart.js"></script><script>
            new Chart(document.getElementById('c'), {{ type: '{kind}', data: {{ labels: ['A', 'B', 'C', 'D'], datasets: [{{ data: {data}, {more} }}] }}, options: {{ maintainAspectRatio: false, {options} }} }});
        </script>""")

    def test_lines(self) -> None:
        dots = [(50 * n, 300 - value) for n, value in enumerate(MONEY)]
        right = {
            "Chart.js": self.chart("line", "[20, 50, 100, 200]"),
            "from zero": self.chart("line", "[20, 50, 100, 200]", "", "scales: { y: { beginAtZero: true } }"),
            "curved": self.chart("line", "[20, 50, 100, 200]", "tension: 0.4, fill: true"),
            "polyline": f"<svg width='300' height='300'><polyline points='{' '.join(f'{x},{y}' for x, y in dots)}'/></svg>",
            "path": f"<svg width='300' height='300'><path d='M {' L '.join(f'{x} {y}' for x, y in dots)}'/></svg>",
            "pieces": "<canvas width='300' height='300'></canvas><script>const pen = document.querySelector('canvas').getContext('2d'); "
                      + "".join(f"pen.beginPath(); pen.moveTo({a}, {b}); pen.lineTo({c}, {d}); pen.stroke(); " for (a, b), (c, d) in zip(dots, dots[1:])) + "</script>",
        }
        wrong = {"one is wrong": self.chart("line", "[20, 80, 100, 200]"), "mixed up": self.chart("line", "[50, 20, 100, 200]"), "missing": self.chart("line", "[20, 100, 200]"), "bars": self.chart("bar", "[20, 50, 100, 200]"), "nothing": "<p>20 50 100 200</p>"}
        found = self.problems(right | wrong, {"do": "line", "values": MONEY})
        self.assertEqual({name: found[name] for name in right}, dict.fromkeys(right))
        for name in wrong:
            self.assertIn("There is no line", found[name] or "", name)

    def test_bars(self) -> None:
        right = {
            "Chart.js": self.chart("bar", "[20, 50, 100, 200]"),
            "on their side": self.chart("bar", "[20, 50, 100, 200]", "", "indexAxis: 'y'"),
            "round corners": self.chart("bar", "[20, 50, 100, 200]", "borderRadius: 6"),
            "with a border": self.chart("bar", "[20, 50, 100, 200]", "borderWidth: 1, borderColor: 'black'"),
            "plain": "".join(f"<div style='width: {value}px; height: 9px; margin: 2px; background: blue'></div>" for value in MONEY),
        }
        wrong = {"not from zero": self.chart("bar", "[20, 50, 100, 200]", "", "scales: { y: { min: 10 } }"), "one is wrong": self.chart("bar", "[20, 50, 120, 200]"), "mixed up": self.chart("bar", "[50, 20, 100, 200]")}
        found = self.problems(right | wrong, {"do": "bars", "values": MONEY, "ordered": True})
        self.assertEqual({name: found[name] for name in right}, dict.fromkeys(right))
        for name in wrong:
            self.assertIn("There are no bars", found[name] or "", name)

    def test_round_charts(self) -> None:
        right = {
            "pie": self.chart("pie", "[20, 30, 50]"), "ring": self.chart("doughnut", "[20, 30, 50]"),
            "style": "<div style='width: 99px; height: 99px; background: conic-gradient(rgb(1, 2, 3) 0% 20%, red 20% 50%, blue 50% 100%)'></div>",
            "degrees": "<div style='width: 99px; height: 99px; background: conic-gradient(red 0deg 72deg, blue 72deg 180deg, green 180deg)'></div>",
            "paths": "<svg width='200' height='200'><path d='M100 100 L100 0 A100 100 0 0 1 195.1 69.1 Z'/><path d='M100 100 L195.1 69.1 A 100 100 0 0 1 100 200 Z'/><path d='M100 100 L100 200 A100 100 0 0 1 100 0 Z'/></svg>",
        }
        wrong = {"other parts": self.chart("pie", "[20, 40, 40]"), "a circle": "<div style='width: 99px; height: 99px; border-radius: 50%; background: red'></div>"}
        found = self.problems(right | wrong, {"do": "pie", "parts": [0.2, 0.3, 0.5]})
        self.assertEqual({name: found[name] for name in right}, dict.fromkeys(right))
        for name in wrong:
            self.assertIn("There is no round chart", found[name] or "", name)

    def test_the_numbers_along_the_side_are_no_entries(self) -> None:
        pages = {"side": self.chart("bar", "[20, 50, 100, 200]"), "score": "<canvas></canvas><script>document.querySelector('canvas').getContext('2d').fillText('150', 9, 9)</script>"}
        self.assertEqual(self.problems(pages, {"do": "gone", "text": "150"}), {"side": None, "score": 'The page still shows "150".'})
        self.assertIsNone(self.problems({"names": pages["side"]}, {"do": "see", "text": "B"})["names"])


@unittest.skipUnless(BROWSER, "This needs Edge, Chrome, or Chromium.")
class Loading(unittest.TestCase):
    def test_each_one_runs_in_the_locked_frame(self) -> None:
        """Nothing is loosened for it, and nothing is fetched. The frame would report any try as an error."""
        uses = {
            "chart": "new Chart(Object.assign(document.body.appendChild(document.createElement('canvas'))), { type: 'bar', data: { labels: ['A'], datasets: [{ data: [1] }] } }); say('ready')",
            "tabulator": "new Tabulator('#a', { data: [{ name: 'Rent' }], columns: [{ title: 'Name', field: 'name' }] }).on('tableBuilt', () => say('ready'))",
            "sql": "initSqlJs().then((SQL) => say(new SQL.Database().exec(\"SELECT 'ready'\")[0].values[0][0]))",
            "kontra": "kontra.init(document.querySelector('canvas')); const one = kontra.Sprite({ name: 'one', x: 5, y: 5, width: 9, height: 9, color: 'red' }); kontra.GameLoop({ update() { one.x++; }, render() { one.render(); } }).start(); say('ready')",
        }
        self.assertEqual(set(uses), set(LIBRARIES))
        pages = [put_in(f"<p></p><div id='a'></div><canvas></canvas>{LIBRARIES[name].tag}<script>const say = (text) => {{ document.querySelector('p').textContent = text; }}; {code};</script>") for name, code in uses.items()]
        for name, result in zip(uses, use_pages([{"page": page, "steps": [{"do": "wait", "seconds": 1}, {"do": "see", "text": "ready"}]} for page in pages], BROWSER)):
            self.assertEqual((result["problem"], result["errors"]), (None, []), name)

    def test_the_parts_of_a_game_have_their_place(self) -> None:
        page = put_in("""<canvas width="600" height="400"></canvas><script src="kontra.js"></script><script>
            kontra.init(document.querySelector('canvas'));
            const star = kontra.Sprite({ name: 'star', x: 100, y: 50, width: 20, height: 20, color: 'red', dy: 1 });
            kontra.GameLoop({ update() { star.update(); }, render() { star.render(); } }).start();
        </script>""")
        [wrong, plain] = use_pages([{"page": one, "steps": [{"do": "wait", "seconds": 0.2}, {"do": "drawn", "part": "moon"}]} for one in (page, "<canvas></canvas>")], BROWSER)
        self.assertIn("It draws: star. Make it with kontra.Sprite({ name: 'moon', ... }), and call its render() in render().", wrong["problem"])
        self.assertIn("Draw it with box('moon', ...).", plain["problem"])
        [result] = use_pages([{"page": page, "steps": [{"do": "wait", "seconds": 0.2}, {"do": "mark"}, {"do": "wait", "seconds": 0.5}, {"do": "moved", "part": "star", "way": "down", "why": "By itself"}]}], BROWSER)
        self.assertEqual((result["problem"], result["errors"]), (None, []))


if __name__ == "__main__":
    unittest.main()
