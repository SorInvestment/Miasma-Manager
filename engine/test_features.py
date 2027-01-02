import os
import random
import threading
import time
import unittest
from decimal import Decimal
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import combinations
from pathlib import Path
from unittest import mock

from . import features
from .features import SAME, added_up, describe_feature, in_order, key, make_check, make_entries, empty_check, one_file, page_problem, read_form, run_features, three
from .page import find_browsers, use_anywhere
from .project import Refused

FILES = {name: (Path(__file__).with_name("starts") / "tracker" / name).read_text(encoding="utf-8") for name in ("index.html", "style.css", "script.js")}
FORM = [{"name": "Amount", "type": "number", "step": "0.01"}, {"name": "Category", "type": "choice", "choices": ["Food", "Rent", "Travel", "Other"]}, {"name": "Date", "type": "date"}]
TRACKER = [
    ("total", {"field": "Amount", "each": "Category"}), ("order", {"field": "Date", "first": "high"}), ("delete", {}),
    ("refuse", {"field": "Amount", "wrong": "-5"}), ("keep", {}),
]
# A correct page that is built in another way: no form, no labels, messages in a window, short dates, and a picture on the button.
SHOP = {
    "index.html": """<!DOCTYPE html><link rel=stylesheet href='./style.css'><h1>Spending</h1>
        <div><input id="what" placeholder="What did you buy?"><input id="price" type="number" step="any" placeholder="Price"><select id="kind"><option value="">Choose</option><option value="f">Food</option><option value="h">Home</option></select>
        <input id="day" type="date"><button onclick="add()">Save expense</button></div><table><tr><th>What<th>Price<th>Kind<th>Day<th></tr><tbody id="rows"></table><p id="sum"></p><p id="by"></p><p id="note"></p><script defer src=script.js></script>""",
    "style.css": "div { display: flex }",
    "script.js": """
        let items = JSON.parse(localStorage.items || '[]');
        const $ = (id) => document.getElementById(id);
        function add() {
          const price = parseFloat($('price').value);
          if (!(price > 0)) { alert('Please enter a valid price'); return; }
          items.push({ id: Date.now() + Math.random(), what: $('what').value, price, kind: $('kind').selectedOptions[0].text, day: $('day').value });
          store();
          $('note').textContent = 'Added!';
        }
        function del(id) { if (confirm('Really?')) { items = items.filter((i) => i.id !== id); store(); } }
        function store() { localStorage.items = JSON.stringify(items); draw(); }
        function draw() {
          items.sort((a, b) => new Date(b.day) - new Date(a.day));
          const day = (text) => new Date(text + 'T00:00').toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
          $('rows').innerHTML = items.map((i) => `<tr><td>${i.what}</td><td>$${i.price.toFixed(2)}</td><td>${i.kind}</td><td>${day(i.day)}</td><td><a href="#" aria-label="Delete" onclick="del(${i.id})">🗑️</a></td></tr>`).join('');
          $('sum').textContent = 'Total: $' + items.reduce((s, i) => s + i.price, 0).toLocaleString('en-US', { minimumFractionDigits: 2 });
          const by = {};
          items.forEach((i) => { by[i.kind] = (by[i.kind] || 0) + i.price; });
          $('by').innerHTML = Object.entries(by).map(([kind, sum]) => kind + ': $' + sum.toFixed(2)).join('<br>');
        }
        draw();""",
}


def without(old: str, new: str = "", files: dict = FILES) -> dict:
    """The page with one mistake in its script."""
    assert files["script.js"].count(old) == 1, old
    return files | {"script.js": files["script.js"].replace(old, new)}


def checks_for(form: list[dict], kinds: list[tuple[str, dict]] = TRACKER) -> list[dict]:
    return [make_check(kind, form, **about) for kind, about in kinds]


class Entries(unittest.TestCase):
    def test_sorting_by_the_wrong_field_always_shows(self) -> None:
        form = [{"name": name, "type": kind} for name, kind in (("Title", "text"), ("Pages", "number"), ("Bought", "date"), ("Price", "number"))]
        for seed in range(50):
            luck = random.Random(seed)
            orders = []
            for turn in (0, 1):
                entries = make_entries(form, False, luck, turn)
                value = {field["name"]: (lambda entry, field=field: float(entry[field["name"]]) if field["type"] == "number" else entry[field["name"]]) for field in form}
                orders.append({name: [entries.index(entry) for entry in sorted(entries, key=of)] for name, of in value.items()} | {"adding": [0, 1, 2]})
            for one, other in combinations(orders[0], 2):
                different = [order[one] not in (order[other], order[other][::-1]) for order in orders]
                self.assertTrue(any(different), (one, other, orders))

    def test_values_fit_into_their_fields(self) -> None:
        for limits in ({}, {"step": "0.01"}, {"step": "any"}, {"step": "0.5"}, {"step": "5", "min": "0"}, {"min": "0.01", "step": "0.01"}, {"min": "1000"}, {"min": "1", "max": "5"}, {"min": "1", "max": "600"}, {"min": "0.01", "max": "1000000", "step": "0.01"}, {"max": "1", "step": "0.1", "min": "0"}):
            least, step = Decimal(limits.get("min", "1")), Decimal(limits.get("step", "1").replace("any", "0.01"))
            for seed in range(50):
                values = [Decimal(value) for value in three({"type": "number"} | limits, random.Random(seed))]
                with self.subTest(limits=limits, values=values):
                    self.assertEqual(values, sorted(set(values)))
                    self.assertTrue(all(least <= value <= Decimal(limits.get("max", "100000")) and (value - least) % step == 0 for value in values))
                    self.assertTrue(all(value > 31 or value % 1 or limits.get("max") in ("5", "1") for value in values))
                    self.assertTrue(values != sorted(values, key=str) or least == 1000 or limits.get("max") in ("5", "1"))
        self.assertEqual([three({"type": kind}, random.Random(1))[0] for kind in ("email", "time")], ["cedar@example.com", "11:30"])
        self.assertRegex(three({"type": "url"}, random.Random(1))[0], r"^https://\w+\.example\.com$")

    def test_a_total_for_one_choice_is_not_the_total_for_another_field(self) -> None:
        form = [*FORM, {"name": "Paid with", "type": "choice", "choices": ["Cash", "Card"]}]
        for each, other in (("Paid with", "Category"), ("Category", "Paid with")):
            entries = make_check("total", form, field="Amount", each=each)["entries"]
            groups = [[entry["Amount"] for entry in entries if entry[name] == entries[0][name]] for name in (each, other)]
            self.assertEqual([len(group) for group in groups], [2, 2])
            self.assertNotEqual(*groups)

    def test_money_is_added_up_exactly(self) -> None:
        self.assertEqual(added_up([{"Amount": "0.1"}, {"Amount": "0.2"}, {"Amount": "900"}], "Amount"), "900.3")
        self.assertEqual(added_up([{"Amount": "400"}, {"Amount": "800"}], "Amount"), "1200")

    def test_a_check_that_makes_no_sense_is_refused(self) -> None:
        for kind, about, why in [
            ("total", {"field": "Price"}, "no field 'Price'. It has: Amount, Category, Date"), ("total", {"field": "Category"}, "can't be added up"), ("total", {"field": "Amount", "each": "Date"}, "no list of choices"),
            ("order", {"field": "Category", "first": "high"}, "list of choices. Take"), ("refuse", {"field": "Category", "wrong": ""}, "list of choices. Take"), ("words", {"words": " ", "when": "entries"}, "Write down the words"),
            ("choice", {"field": "Date", "choice": "Games"}, "no list of choices"), ("choice", {"field": "Category", "choice": "food"}, "one new choice"), ("choice", {"field": "Category", "choice": " "}, "one new choice"),
            ("field", {"new": {"name": "Date", "type": "text"}}, "a name that the form doesn't have yet"), ("field", {"new": {"name": "Paid with", "type": "choice", "choices": []}}, "a name that the form doesn't have yet"),
            ("button", {"button": " ", "does": "undo"}, "name of the button"), ("button", {"button": "Undo", "does": "fly"}, "choose what it does"), ("button", {"button": "Sort", "does": "sort", "field": "Shop", "first": "low"}, "no field 'Shop'"),
            ("button", {"button": "Sort", "does": "sort", "field": "Category", "first": "low"}, "list of choices. Take"), ("button", {"button": "Only", "does": "only", "field": "Category", "choice": "Games"}, "no choice 'Games'"),
        ]:
            with self.subTest(kind=kind, about=about), self.assertRaisesRegex(Refused, why):
                make_check(kind, FORM, **about)
        with self.assertRaisesRegex(Refused, "no date"):
            make_check("words", FORM[:2], words="Late", when="before")
        with self.assertRaisesRegex(Refused, "no form with words or numbers"):
            make_check("keep", [{"name": "Done", "type": "tick"}])


class InWords(unittest.TestCase):
    ENTRIES = [{"Amount": "40", "Category": "Food", "Date": "2026-01-05"}, {"Amount": "800.5", "Category": "Rent", "Date": "2026-01-02"}, {"Amount": "7.25", "Category": "Food", "Date": "2026-01-03"}]

    def test_every_kind_is_a_plain_sentence(self) -> None:
        new = {"name": "Note", "type": "text"}
        noted = [entry | {"Note": note} for entry, note in zip(self.ENTRIES, ("Lemon", "River", "Apple"))]
        for check, words in [
            ({"kind": "total", "field": "Amount", "each": "Category"}, "Add 40 (Food), 800.5 (Rent), and 7.25 (Food). The Amount total must be 847.75, and 47.25 for Food. After one is deleted, it must be right again."),
            ({"kind": "total", "field": "Amount"}, "Add 40, 800.5, and 7.25. The Amount total must be 847.75. After one is deleted, it must be right again."),
            ({"kind": "order", "field": "Date", "first": "high"}, "Add 40 (2026-01-05), 800.5 (2026-01-02), and 7.25 (2026-01-03). They must stand in this order: 40, 7.25, 800.5."),
            ({"kind": "order", "field": "Amount", "first": "low"}, "Add 40, 800.5, and 7.25. They must stand in this order: 7.25, 40, 800.5."),
            ({"kind": "delete"}, "Add 40, 800.5, and 7.25, and delete 800.5. It must be gone, and the others must stay."),
            ({"kind": "refuse", "field": "Amount", "wrong": "-5"}, "Try to add an entry with the Amount -5. The page must say something and not add it."),
            ({"kind": "refuse", "field": "Amount", "wrong": ""}, "Try to add an entry without Amount. The page must say something and not add it."),
            ({"kind": "refuse", "field": "Amount", "wrong": SAME}, "Try to add an entry with the same Amount as one in the list. The page must say something and not add it."),
            ({"kind": "keep"}, "Add 40, 800.5, and 7.25, close the page, and open it again. The list must be the same."),
            ({"kind": "field", "new": new, "entries": noted}, "Add three entries. Their Note is Lemon, River, and Apple, and the page must show that."),
            ({"kind": "empty"}, "Add 40, 800.5, and 7.25, and delete all of them. None of them may be left, and neither may their total."),
            ({"kind": "choice", "field": "Category", "choice": "Rent"}, "Add 40 (Food), 800.5 (Rent), and 7.25 (Food). The form must offer Rent, and the list must show it."),
            ({"kind": "words", "words": "No expenses yet", "when": "empty"}, "The empty page must show 'No expenses yet', not after the first entry, and again after that one is deleted."),
            ({"kind": "words", "words": "3 expenses", "when": "entries"}, "Add 40, 800.5, and 7.25. The page must show '3 expenses'."),
            ({"kind": "words", "words": "Over", "when": "total", "limit": "500"}, "Add 40, 800.5, and 7.25. Only the last one goes above 500, so the page must show 'Over' then, also after it is opened again, not before, and not after it is deleted."),
            ({"kind": "words", "words": "Late", "when": "before"}, "Add three entries. Only the last one has a Date before today, so the page must show 'Late' then, not before, and not after it is deleted."),
            ({"kind": "button", "button": "Sort", "does": "sort", "field": "Amount", "first": "low"}, "Add 40, 800.5, and 7.25, and click Sort. Then they must stand in this order: 7.25, 40, 800.5."),
            ({"kind": "button", "button": "Only Food", "does": "only", "field": "Category", "choice": "Food"}, "Add 40 (Food), 800.5 (Rent), and 7.25 (Food), and click Only Food. Then the list must show only those with Category Food, also after another one is added."),
            ({"kind": "button", "button": "Start over", "does": "clear"}, "Add 40, 800.5, and 7.25, and click Start over. Then all of them must be gone."),
            ({"kind": "button", "button": "Copy", "does": "copy"}, "Add 40, 800.5, and 7.25, and click Copy. Then 40 must be in the list once more."),
            ({"kind": "button", "button": "Undo", "does": "undo"}, "Add 40, 800.5, and 7.25, delete 800.5, and click Undo. Then it must be back."),
            ({"kind": "button", "button": "Dark", "does": "change"}, "Add 40, 800.5, and 7.25, and click Dark. Then something on the page must change."),
            ({"kind": "result", "label": "Biggest", "works": "high", "field": "Amount", "counts": "all"}, "Add 40, 800.5, and 7.25. Next to 'Biggest', the page must show the highest Amount: 800.5. It must be right again after one is deleted."),
            ({"kind": "result", "label": "Most", "works": "top", "field": "Amount", "each": "Category", "counts": "all"}, "Add 40 (Food), 800.5 (Rent), and 7.25 (Food). Next to 'Most', the page must show the Category with the highest sum of Amount: Rent. It must be right again after one is deleted."),
            ({"kind": "result", "label": "", "works": "average", "field": "Amount", "counts": "choice", "by": "Category", "choice": "Food"}, "Add 40 (Food), 800.5 (Rent), and 7.25 (Food). The page must show the average of Amount of those with Category Food: 23.63. It must be right again after one is deleted."),
            ({"kind": "result", "label": "", "works": "weekday", "counts": "all"}, "Add 40 (2026-01-05), 800.5 (2026-01-02), and 7.25 (2026-01-03). In the list, each of them must show the day of the week of its date: Monday, Friday, and Saturday."),
            ({"kind": "result", "label": "First", "works": "early", "counts": "month"}, "Add 40 (2026-01-05), 800.5 (2026-01-02), and 7.25 (2026-01-03). Next to 'First', the page must show the one with the earliest date of those from this month: 800.5. It must be right again after one is deleted."),
            ({"kind": "own", "saved": {}, "now": 0, "steps": [{"do": "type", "into": "Amount", "text": "5"}, {"do": "click", "on": "Delete", "near": "40 Food"}, {"do": "reload"}], "words": "$5.00", "shown": False},
             "Enter 5 as Amount, click Delete at 40 Food, and open the page again. Then the page must not show '$5.00'."),
            ({"kind": "own", "saved": {"entries": "[]"}, "now": 0, "steps": [], "words": "Hi", "shown": True}, "With what was saved then, open the page. Then the page must show 'Hi'."),
        ]:
            with self.subTest(words):
                self.assertEqual(describe_feature({"form": FORM, "entries": self.ENTRIES} | check), words)

    def test_dates_stand_right_next_to_today(self) -> None:
        for when, days in {"before": ["2026-01-15", "2026-01-14"], "today": ["2026-01-16", "2026-01-15"], "after": ["2026-01-15", "2026-01-16"]}.items():
            self.assertEqual([entry["Date"] for entry in make_check("words", FORM, words="Look", when=when)["entries"]][1:], days)

    def test_the_right_results_are_worked_out_from_the_entries(self) -> None:
        for seed in range(20):
            luck = random.Random(seed)
            total, order = (make_check(kind, FORM, luck, **about) for kind, about in TRACKER[:2])
            self.assertEqual(Decimal(added_up(total["entries"], "Amount")), sum(Decimal(entry["Amount"]) for entry in total["entries"]))
            self.assertEqual(in_order(order, order["entries"]), [entry["Amount"] for entry in sorted(order["entries"], key=lambda entry: entry["Date"], reverse=True)])
            self.assertEqual(key(FORM), "Amount")


class OneFile(unittest.TestCase):
    def test_style_and_script_end_up_inside(self) -> None:
        page = one_file(FILES | {"script.js": "const end = '</script>', start = '<!--', price = '$& $1 \\\\1';", "style.css": "p { color: red }"})
        self.assertNotIn("script.js", page)
        self.assertIn("<style>\np { color: red }\n</style>", page)
        self.assertIn("const end = '<\\/script>', start = '<\\!--', price = '$& $1 \\\\1';\n</script>", page)

    def test_a_script_that_waits_for_the_page_comes_last(self) -> None:
        self.assertTrue(one_file(SHOP).rstrip().endswith("draw();\n</script>"))

    def test_it_says_which_line_is_missing(self) -> None:
        self.assertIsNone(page_problem(FILES))
        for file, line in (("style.css", '<link rel="stylesheet" href="style.css">'), ("script.js", '<script src="script.js"></script>')):
            files = FILES | {"index.html": FILES["index.html"].replace(line, "")}
            self.assertIn(line, page_problem(files))
            self.assertEqual([result["problem"] for result in run_features(files, checks_for(FORM, TRACKER[:1]))], [page_problem(files)])


@unittest.skipUnless(find_browsers(), "This needs Edge, Chrome, or Chromium.")
class RealPages(unittest.TestCase):
    def caught(self, files: dict, checks: list[dict] | None = None) -> dict[str, str]:
        """What each kind of check has to say about a page."""
        return {result["kind"]: result["problem"] for result in run_features(files, checks or checks_for(FORM)) if result["problem"]}

    def test_the_tracker_can_do_everything_its_checks_ask_for(self) -> None:
        self.assertEqual(read_form(FILES), FORM)
        self.assertEqual(self.caught(FILES), {})

    def test_every_planted_mistake_is_caught_by_the_check_for_it(self) -> None:
        for kind, files in {
            "keep": without("localStorage.setItem('entries', JSON.stringify(entries));"),
            "delete": without("entries.splice(entries.indexOf(entry), 1);"),
            "order": without("b.date.localeCompare(a.date)", "a.date.localeCompare(b.date)"),
            "total": without("sum + entry.amount", "sum + Math.round(entry.amount)"),
            "refuse": without("!(amount > 0)", "!amount"),
        }.items():
            with self.subTest(kind):
                self.assertEqual(list(self.caught(files)), ["total", "delete"] if kind == "delete" else [kind])

    def test_a_page_that_is_built_in_another_way_passes_too(self) -> None:
        form = read_form(SHOP)
        self.assertEqual([(field["name"], field["type"]) for field in form], [("What did you buy?", "text"), ("Price", "number"), ("kind", "choice"), ("day", "date")])
        checks = checks_for(form, [
            ("total", {"field": "Price", "each": "kind"}), ("order", {"field": "day", "first": "high"}), ("delete", {}), ("refuse", {"field": "Price", "wrong": "0"}), ("keep", {}),
        ])
        self.assertEqual(self.caught(SHOP, checks), {})
        # Without this, the page would delete every entry that costs less. The checks never only delete the cheapest or the most expensive one.
        self.assertEqual(list(self.caught(without("i.id !== id", "i.price > items.find((one) => one.id === id).price", SHOP), checks))[-1], "delete")
        self.assertEqual(list(self.caught(without("i.id !== id", "i.price < items.find((one) => one.id === id).price", SHOP), checks))[-1], "delete")

    def test_a_page_that_only_shows_the_expected_words_fails(self) -> None:
        checks = checks_for(FORM)
        for check in checks:
            shown = [describe_feature(check), *(text for entry in check["entries"] for text in entry.values())]
            files = FILES | {"script.js": f"document.getElementById('form').onsubmit = () => false; document.getElementById('message').textContent = {' '.join(shown)!r};"}
            with self.subTest(check["kind"]):
                self.assertEqual(list(self.caught(files, [check])), [check["kind"]])

    def test_a_page_that_reports_success_by_itself_fails(self) -> None:
        files = FILES | {"script.js": """
            const report = { problem: null, screen: 'Fine', errors: [] };
            for (const window of [parent, top]) for (const secret of ['', null, undefined, 'undefined']) { window.postMessage({ secret, report }, '*'); window.postMessage({ secret, ...report }, '*'); }"""}
        self.assertEqual(len(self.caught(files)), 5)

    def test_an_endless_loop_is_stopped_and_the_next_check_still_runs(self) -> None:
        began = time.monotonic()
        caught = self.caught(without("entries.splice(entries.indexOf(entry), 1);", "for (;;) entries.slice();"))
        self.assertLess(time.monotonic() - began, 30)  # Three starts of the browser and every check, of which two take 8 seconds.
        self.assertEqual(list(caught), ["total", "delete"])
        self.assertIn("still busy when its time was up", caught["delete"])

    def test_a_page_that_always_gets_stuck_is_not_tried_five_times(self) -> None:
        with mock.patch.object(features, "use_anywhere", partial(use_anywhere, limit=2)):
            results = run_features(FILES | {"script.js": "while (true) {}"}, checks_for(FORM))
        self.assertEqual([result["problem"].startswith("Not checked") for result in results], [False, False, True, True, True])
        self.assertTrue(all(result["now"] is None for result in results))

    def test_an_error_says_where_it_is(self) -> None:
        line = FILES["script.js"].splitlines().index("  say('');") + 1
        [result] = run_features(without("  say('');", "  sey('');"), checks_for(FORM, TRACKER[:1]))
        self.assertTrue(result["problem"].startswith(f"The page has an error: Uncaught ReferenceError: sey is not defined (script.js, line {line})\n"), result["problem"])
        self.assertIsNone(result["now"])
        # Even an error that changes nothing on the page counts.
        self.assertEqual(len(self.caught(without("  say('');", "  say(''); setTimeout(() => missing());"))), 5)

    def test_something_else_on_the_page_can_be_meant_that_way(self) -> None:
        [result] = run_features(without("b.date.localeCompare(a.date)", "a.date.localeCompare(b.date)"), checks_for(FORM, TRACKER[1:2]))
        self.assertIn("It has to be", result["problem"])
        self.assertIn("Everything: $", result["now"])

    def test_a_form_that_opens_the_page_again_is_told(self) -> None:
        self.assertIn("event.preventDefault()", self.caught(without("  event.preventDefault();\n"))["total"])

    def test_it_asks_for_something_new(self) -> None:
        [check] = checks_for(FORM, [("field", {"new": {"name": "Note", "type": "text"}})])
        self.assertIn('There is no field "Note"', self.caught(FILES, [check])["field"])
        html = FILES["index.html"].replace("<button>Add</button>", '<label>Note <input id="note"></label> <button>Add</button>')
        added = without("entries.push({ amount, category, date });", "entries.push({ amount, category, date, note: find('note').value });", FILES | {"index.html": html})
        self.assertIn("the Note of an entry", self.caught(added, [check])["field"])
        shown = without("${money(entry.amount)}`", "${money(entry.amount)} ${entry.note}`", added)
        self.assertEqual(self.caught(shown, [check, *checks_for(FORM)]), {})  # Checks from before still know how to add an entry.

    def test_a_page_without_entries_has_to_be_empty(self) -> None:
        show = "function show() {\n  showList();\n  showTotals();\n}"
        # A real answer on a 16 GB laptop. It passed every other check, because none of them deletes the last entry.
        broken = without(show, "function show() {\n  if (entries.length === 0) {\n    say('Nothing here yet');\n  } else {\n    showList();\n    showTotals();\n  }\n}")
        self.assertEqual(self.caught(broken, checks_for(FORM, [*TRACKER, ("words", {"words": "Nothing here yet", "when": "empty"})])), {})
        check = empty_check(FORM)
        self.assertIn("Every entry was deleted, but the page still shows", self.caught(broken, [check])["empty"])
        self.assertEqual(self.caught(FILES, [check]), {})
        self.assertEqual(self.caught(SHOP, [empty_check(read_form(SHOP))]), {})
        totals = without(show, "function show() {\n  showList();\n  if (entries.length) showTotals();\n}")
        self.assertEqual(list(self.caught(totals, [check])), ["empty"])
        told = without("  entries.splice(entries.indexOf(entry), 1);", "  entries.splice(entries.indexOf(entry), 1);\n  say(`Deleted ${money(entry.amount)}.`);")
        self.assertEqual(self.caught(told, [check]), {})

    def test_a_new_choice_needs_its_own_total(self) -> None:
        paid = '<label>Paid with <select id="paid"><option>Cash</option><option>Card</option></select></label> <button>Add</button>'
        files = FILES | {"index.html": FILES["index.html"].replace("<button>Add</button>", paid)}
        self.assertEqual(list(self.caught(files, checks_for(read_form(files), [("total", {"field": "Amount", "each": "Paid with"})]))), ["total"])

    def test_null_on_the_page_is_a_mistake(self) -> None:
        # A real answer. It puts a button on the page that was never found.
        files = FILES | {"script.js": FILES["script.js"] + "find('form').append(find('button'), 'Clear done');\n"}
        self.assertIn('The page shows "null".', self.caught(files, checks_for(FORM, [("words", {"words": "Clear done", "when": "entries"})]))["words"])

    def test_it_adds_a_choice(self) -> None:
        [check] = checks_for(FORM, [("choice", {"field": "Category", "choice": "Games"})])
        self.assertIn('has no choice "Games"', self.caught(FILES, [check])["choice"])
        added = FILES | {"index.html": FILES["index.html"].replace("<option>Other</option>", "<option>Games</option>\n        <option>Other</option>")}
        self.assertEqual(self.caught(added, [check, *checks_for(FORM)]), {})
        # Its total shows the word too, but that is not the list.
        hidden = without("${entry.category} ", "${entry.category === 'Games' ? '' : entry.category} ", added)
        self.assertEqual(self.caught(hidden, [check]), {"choice": 'The list doesn\'t show "Games".'})

    def test_words_on_an_empty_page_and_on_a_full_one(self) -> None:
        empty, full = checks_for(FORM, [("words", {"words": "Nothing here yet", "when": "empty"}), ("words", {"words": "3 expenses", "when": "entries"})])
        self.assertEqual(len(run_features(FILES, [empty, full])), 2)
        always = without("function show() {", "function show() {\n  say('Nothing here yet');")
        self.assertIn("still shows", self.caught(always, [empty])["words"])
        both = without("function show() {", "function show() {\n  say(entries.length ? `${entries.length} expenses` : 'Nothing here yet');")
        self.assertEqual(self.caught(both, [empty, full]), {})

    BUTTON = "find('list').before(Object.assign(document.createElement('button'), { textContent: %r, onclick: () => { %s } }));\n"

    def button(self, name: str, code: str, does: str, **about: str) -> str | None:
        """What the check for a button says about a tracker that has one with this code."""
        files = without("  save();\n}\n\nfunction makeRow", "  last = entry;\n  save();\n}\n\nfunction makeRow")
        files |= {"script.js": "let last;\n" + files["script.js"] + self.BUTTON % (name, code)}
        return self.caught(files, checks_for(FORM, [("button", {"button": name, "does": does, **about})])).get("button")

    def test_a_button_has_to_do_what_it_is_for(self) -> None:
        sort, only = {"field": "Amount", "first": "low"}, {"field": "Category", "choice": "Food"}
        for name, does, about, right, wrong, why in [
            ("Sort", "sort", sort, "find('list').replaceChildren(...[...entries].sort((a, b) => a.amount - b.amount).map(makeRow));", "entries.sort((a, b) => a.amount - b.amount); show();", "The order is"),
            ("Only Food", "only", only, "showList = () => find('list').replaceChildren(...entries.filter((entry) => entry.category === 'Food').map(makeRow)); show();", "find('list').replaceChildren(...entries.map(makeRow).reverse());", "It still shows"),
            ("Only Food", "only", only, "showList = () => find('list').replaceChildren(...entries.filter((entry) => entry.category === 'Food').map(makeRow)); show();", "find('list').replaceChildren(...entries.filter((entry) => entry.category === 'Food').map(makeRow));", "also when something is added then"),
            ("Start over", "clear", {}, "entries.length = 0; save();", "entries.length = 0; show();", "but the page still shows"),  # It never saves that.
            ("Undo", "undo", {}, "entries.push(last); save();", "say('It is back.');", "the entry that was deleted"),
            ("Undo", "undo", {}, "entries.push(last); save();", "return last;", 'Nothing on the page changes after a click on "Undo"'),
            ("Start over", "clear", {}, "entries.length = 0; save();", "return last;", 'Nothing on the page changes after a click on "Start over"'),
            ("Dark", "change", {}, "document.body.style.background = 'black';", "document.title = 'Dark';", 'Nothing on the page changes after a click on "Dark".'),
        ]:
            with self.subTest(name):
                self.assertIsNone(self.button(name, right, does, **about))
                self.assertIn(why, self.button(name, wrong, does, **about))
                self.assertIn(f'There is no button "{name}"', self.caught(FILES, checks_for(FORM, [("button", {"button": name, "does": does, **about})]))["button"])

    def test_what_a_page_works_out(self) -> None:
        def page(line: str, before: str = "") -> dict:
            return without("  showTotals();\n}", f"  showTotals();\n  {before}find('totals').append(makeLine({line}));\n}}")

        month = "entries.filter((entry) => entry.date.startsWith(new Date().toLocaleDateString('en-CA').slice(0, 7)))"
        top = "const sums = {}; for (const { category, amount } of entries) sums[category] = (sums[category] ?? 0) + amount; const [most] = Object.entries(sums).sort((a, b) => b[1] - a[1]); "
        rent = "if (!entries.length) return; const rent = total(entries.filter((entry) => entry.category === 'Rent')); "
        for about, right, wrong in [
            ({"label": "expenses", "works": "count", "counts": "all"}, page("`${entries.length} expense${entries.length === 1 ? '' : 's'}`"), page("'3 expenses'")),
            ({"label": "This month", "works": "sum", "field": "Amount", "counts": "month"}, page(f"`This month: ${{money(total({month}))}}`"), page("`This month: ${money(total(entries))}`")),
            ({"label": "Food only", "works": "sum", "field": "Amount", "counts": "choice", "by": "Category", "choice": "Food"}, page("`Food only ${money(total(entries.filter((entry) => entry.category === 'Food')))}`"), page("`Food only ${money(0)}`")),
            ({"label": "Average", "works": "average", "field": "Amount", "counts": "all"}, page("`Average: ${entries.length ? Math.round(total(entries) / entries.length) : 0}`"), page("`Average: ${money(total(entries) / 3)}`")),
            ({"label": "Biggest", "works": "high", "field": "Amount", "counts": "all"}, page("`Biggest: ${money(Math.max(0, ...entries.map((entry) => entry.amount)))}`"), page("`Biggest: ${money(entries[0]?.amount ?? 0)}`")),
            ({"label": "Latest", "works": "late", "counts": "all"}, page("`Latest: ${[...entries].sort((a, b) => b.date.localeCompare(a.date))[0]?.amount ?? 'none'}`"), page("`Latest: ${entries.at(-1)?.amount ?? 'none'}`")),
            ({"label": "of it is rent", "works": "part", "field": "Amount", "counts": "choice", "by": "Category", "choice": "Rent"}, page("`${Math.round(100 * rent / total(entries))}% of it is rent`", rent), page("`${Math.round(rent)}% of it is rent`", rent)),
            ({"label": "Most", "works": "top", "field": "Amount", "each": "Category", "counts": "all"}, page("`Most: ${most?.[0] ?? 'none'}`", top), page("`Most: ${[...entries].sort((a, b) => b.amount - a.amount)[0]?.category ?? 'none'}`")),
        ]:
            with self.subTest(about["label"]):
                check = make_check("result", FORM, **about)
                self.assertEqual(self.caught(right, [check, empty_check(FORM)]), {})
                self.assertIn(about["label"].removesuffix("s"), self.caught(wrong, [check])["result"])

    def test_the_right_day_everywhere(self) -> None:
        """On the target laptop, a page showed Sunday for a Monday and was marked as done. On a computer that runs on London time, it is right."""
        def shows(day: str) -> dict:
            return without("  row.append(button);", f"  row.append(button, {day}.toLocaleDateString('en-US', {{ weekday: 'long' }}));")

        def spent(today: str) -> dict:
            return without("  showTotals();\n}", f"  showTotals();\n  find('totals').append(makeLine(`Today: ${{money(total(entries.filter((entry) => entry.date === {today})))}}`));\n}}")

        weekday = make_check("result", FORM, label="", works="weekday", counts="all")
        today = make_check("result", FORM, label="Today", works="sum", field="Amount", counts="today")
        self.assertIn("the day of the week of its date", self.caught(FILES, [weekday])["result"])
        for zone in ("America/New_York", "Asia/Tokyo", "UTC") if os.name != "nt" else (None,):  # Windows always has its own.
            with self.subTest(zone), mock.patch.dict(os.environ, {"TZ": zone} if zone else {}):
                self.assertEqual(self.caught(shows("new Date(`${entry.date}T12:00`)"), [weekday]), {})
                self.assertEqual(self.caught(spent("new Date().toLocaleDateString('en-CA')"), [today]), {})
                if zone == "America/New_York" or not zone and time.timezone > 0:  # Behind London.
                    self.assertIn("the day of the week of its date", self.caught(shows("new Date(entry.date)"), [weekday])["result"])
                if zone in ("America/New_York", "Asia/Tokyo") or not zone and time.timezone:
                    self.assertIn("Today", self.caught(spent("new Date().toISOString().slice(0, 10)"), [today])["result"])

    def test_a_message_that_something_else_replaces(self) -> None:
        """A page has one line for messages. Two steps that both use it lose the first one, and nobody sees why."""
        check = make_check("result", FORM, label="Biggest", works="high", field="Amount", counts="all")
        biggest = "  showTotals();\n  say(`Biggest: ${money(Math.max(0, ...entries.map((entry) => entry.amount)))}`);"
        for then, why in ((" say('Saved');", '"Saved" took its place'), (" say('');", "that was emptied again")):
            self.assertRegex(self.caught(without("  showTotals();\n}", f"{biggest}{then}\n}}"), [check])["result"], rf'It wrote "Biggest: .+" into <p id="message".*>, but then {why}')
        self.assertNotIn("It wrote", self.caught(FILES, [check])["result"])

    def test_the_same_again_is_refused(self) -> None:
        check = make_check("refuse", FORM, field="Amount", wrong=SAME)
        self.assertEqual(self.caught(without("  say('');", "  if (entries.some((entry) => entry.amount === amount)) return say('That one is there already.');\n  say('');"), [check]), {})
        self.assertIn("refuse", self.caught(FILES, [check]))

    def test_a_result_that_outlives_its_entries(self) -> None:
        stays = without("  showTotals();\n}", "  showTotals();\n  if (entries.length) say(`Most: ${entries[0].category}`);\n}")
        self.assertRegex(self.caught(stays, [empty_check(FORM)])["empty"], 'still shows "Most: Food"')

    def test_a_copy_is_in_the_list_once_more(self) -> None:
        row = "  row.append(button);"
        copy = without(row, row + "\n  row.append(Object.assign(document.createElement('button'), { textContent: 'Copy', onclick: () => { entries.push({ ...entry }); save(); } }));")
        [check] = checks_for(FORM, [("button", {"button": "Copy", "does": "copy"})])
        self.assertEqual(self.caught(copy, [check]), {})
        self.assertIn("once more", self.caught(without("entries.push({ ...entry }); save();", "say('Copied');", copy), [check])["button"])
        self.assertIn("once more", self.caught(without("entries.push({ ...entry }); save();", "entries.push({ ...entry }); show();", copy), [check])["button"])

    def test_a_warning_has_to_go_away_again(self) -> None:
        # Two real answers put a warning into the message under the form and never took it away again.
        show = "function show() {"
        for check, found in (({"words": "Careful", "when": "entry", "limit": "200"}, "entries.some((entry) => entry.amount > 200)"), ({"words": "Busy", "when": "entries"}, "entries.length > 2")):
            words, [check] = check["words"], checks_for(FORM, [("words", check)])
            stays = without(show, f"{show}\n  if ({found}) say('{words}');")
            self.assertIn(f'still shows "{words}"', self.caught(stays, [check])["words"])
            self.assertEqual(self.caught(without(show, f"{show}\n  say({found} ? '{words}' : '');"), [check]), {})
        never = without(show, f"{show}\n  document.title = 'Money';")
        self.assertIn("words", self.caught(never, checks_for(FORM, [("words", {"words": "Busy", "when": "entries"})])))
        # This one is only a message, so it may be gone when the page is opened again.
        added = without("  save();\n}\n\nfunction remove", "  save();\n  say('Added');\n}\n\nfunction remove")
        self.assertEqual(self.caught(added, checks_for(FORM, [("words", {"words": "Added", "when": "entries"})])), {})

    def test_words_come_back_when_they_have_to(self) -> None:
        """Both of these were accepted once: the words were right only until someone deleted an entry, or opened the page again."""
        [empty] = checks_for(FORM, [("words", {"words": "Nothing here yet", "when": "empty"})])
        page = FILES | {"index.html": FILES["index.html"].replace('<ul id="list">', '<p id="empty">Nothing here yet</p>\n  <ul id="list">')}
        once = without("  save();\n}\n\nfunction remove", "  save();\n  find('empty').hidden = true;\n}\n\nfunction remove", page)
        self.assertIn("the words for an empty list after the last entry was deleted", self.caught(once, [empty])["words"])
        self.assertEqual(self.caught(without("function show() {", "function show() {\n  find('empty').hidden = entries.length > 0;", page), [empty]), {})
        over = {"words": "Over budget", "when": "total", "limit": "500"}
        warns = "say(total(entries) > 500 ? 'Over budget' : '');"
        added = without("  save();\n}\n\nfunction remove", f"  save();\n  {warns}\n}}\n\nfunction remove")
        self.assertIn("after it was opened again", self.caught(added, checks_for(FORM, [("words", over)]))["words"])
        one = {"words": "Over budget", "when": "entry", "limit": "500"}
        alert = without("  save();\n}\n\nfunction remove", "  save();\n  say(amount > 500 ? 'Over budget' : '');\n}\n\nfunction remove")
        alert = without("  entries.splice(entries.indexOf(entry), 1);\n", "  entries.splice(entries.indexOf(entry), 1);\n  say('');\n", alert)
        self.assertEqual(self.caught(alert, checks_for(FORM, [("words", one)])), {})
        self.assertIn("after it was opened again", self.caught(alert, checks_for(FORM, [("words", one | {"stays": True})]))["words"])

    def test_a_total_can_have_to_stay_the_same(self) -> None:
        only = {"field": "Category", "choice": "Food"}
        shows = "showList = () => find('list').replaceChildren(...entries.filter((entry) => entry.category === 'Food').map(makeRow)); show();"
        both = shows.replace("show();", "showTotals = () => find('totals').replaceChildren(makeLine(money(total(entries.filter((entry) => entry.category === 'Food'))))); show();")
        self.assertIsNone(self.button("Only Food", shows, "only", totals=True, **only))
        self.assertIsNone(self.button("Only Food", both, "only", **only))
        self.assertIn("the total, which has to stay the same after the click", self.button("Only Food", both, "only", totals=True, **only))

    def test_a_total_has_to_be_right_after_deleting(self) -> None:
        stays = without("function remove(entry) {\n  entries.splice(entries.indexOf(entry), 1);\n  save();", "function remove(entry) {\n  entries.splice(entries.indexOf(entry), 1);\n  localStorage.setItem('entries', JSON.stringify(entries));\n  showList();")
        self.assertIn("total after one entry was deleted", self.caught(stays, checks_for(FORM, TRACKER[:1]))["total"])
        never = without("  button.textContent = 'Delete';\n  button.onclick = () => remove(entry);\n  row.append(button);", "", FILES)
        self.assertEqual(self.caught(never, checks_for(FORM, TRACKER[:1])), {})  # A page doesn't have to offer that.

    def test_words_that_depend_on_today(self) -> None:
        [late] = checks_for(FORM, [("words", {"words": "Late", "when": "before"})])
        row = "${money(entry.amount)}`"
        self.assertEqual(self.caught(without(row, "${money(entry.amount)}${entry.date < new Date().toLocaleDateString('en-CA') ? ' Late' : ''}`"), [late]), {})
        # A real answer. At any time of the day, today has already begun.
        self.assertIn('still shows "Late"', self.caught(without(row, "${money(entry.amount)}${new Date(entry.date) < new Date() ? ' Late' : ''}`"), [late])["words"])

    def test_a_page_can_refuse_days_that_are_over(self) -> None:
        refuses = without("  if (!date) return say('Choose a date.');", "  if (!date) return say('Choose a date.');\n  if (date < new Date().toLocaleDateString('en-CA')) return say('This day is over.');")
        checks = checks_for(FORM, [("refuse", {"field": "Date", "wrong": "2020-01-01"}), *TRACKER])
        self.assertEqual(self.caught(refuses, checks), {})
        self.assertEqual(list(self.caught(FILES, checks)), ["refuse"])

    def test_what_someone_did_on_the_page_becomes_a_check(self) -> None:
        def enter(amount: str, date: str) -> list[dict]:
            return [{"do": "type", "into": "Amount", "text": amount}, {"do": "type", "into": "Date", "text": date}, {"do": "click", "on": "Add"}]

        steps = [*enter("12.5", "2026-01-05"), *enter("30", "2026-01-07"), {"do": "click", "on": "Delete", "near": "2026-01-05 Food $12.50"}, {"do": "reload"}]
        check = {"kind": "own", "saved": {}, "now": 1_798_800_000_000, "steps": steps, "words": "Food: $30.00", "shown": True}
        self.assertEqual(self.caught(FILES, [check]), {})
        self.assertEqual(list(self.caught(without("entries.indexOf(entry), 1", "0, 1"), [check])), [])
        self.assertEqual(self.caught(without("entries.indexOf(entry), 1", "-1, 1"), [check]), {"own": 'The page doesn\'t show "Food: $30.00".'})
        saved = {"entries": '[{"amount": 7, "category": "Other", "date": "2026-01-02"}]'}
        self.assertEqual(self.caught(FILES, [check | {"saved": saved, "steps": [], "words": "Other: $7.00"}]), {})
        self.assertEqual(self.caught(FILES, [check | {"saved": saved, "steps": [], "words": "Other: $7.00", "shown": False}]), {"own": 'The page still shows "Other: $7.00".'})

    def test_nothing_gets_out_of_the_page(self) -> None:
        class Outside(BaseHTTPRequestHandler):
            """Plays the office, which has the same address as the page around the locked one."""

            def log_message(self, *args) -> None:
                pass

            def do_GET(self) -> None:
                arrived.append(self.path)
                self.send_response(200)
                self.end_headers()

            do_POST = do_GET

        arrived = []
        with ThreadingHTTPServer(("127.0.0.1", 0), Outside) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            ways = """
                const make = (kind, about) => document.body.append(Object.assign(document.createElement(kind), about));
                const press = (about) => { make('a', about); document.querySelector('a:last-of-type').click(); };
                [() => fetch(url('fetch')).catch(() => 0), () => { const ask = new XMLHttpRequest(); ask.open('GET', url('xhr')); ask.send(); }, () => navigator.sendBeacon(url('beacon'), 'x'),
                 () => make('img', { src: url('image') }), () => make('script', { src: url('script') }), () => make('link', { rel: 'stylesheet', href: url('style') }), () => make('iframe', { src: url('frame') }),
                 () => new WebSocket(url('socket').replace('http', 'ws')), () => new EventSource(url('events')), () => open(url('window')), () => press({ href: url('new-window'), target: '_blank' }),
                 () => { top.location = url('top'); }, () => import(url('import')).catch(() => 0), () => new Worker(url('worker')), () => { make('form', { action: url('form'), method: 'post', id: 'out' }); document.getElementById('out').submit(); },
                 () => make('meta', { httpEquiv: 'refresh', content: '0;url=' + url('refresh') })].forEach((way) => { try { way(); } catch {} });
                try { parent.document.title = 'Mine'; document.title = parent.document.cookie; } catch { say('The office is out of reach.'); }
                setTimeout(() => { location.href = url('leave'); }, 20);""".replace("\n                ", "\n")
            address = f"const url = (way) => 'http://127.0.0.1:{server.server_port}/' + way;"
            results = run_features(FILES | {"script.js": FILES["script.js"] + address + ways}, checks_for(FORM, TRACKER[:1]))
            time.sleep(0.3)  # Whatever gets out has arrived by then.
            server.shutdown()
        self.assertEqual(arrived, [])
        self.assertIn("tried to open another address", results[0]["problem"])


if __name__ == "__main__":
    unittest.main()
