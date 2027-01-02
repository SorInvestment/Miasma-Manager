import unittest
from pathlib import Path

from .agent import keep_rest as merge, read_reply
from .javascript import blank, definitions, keep_rest, names, never_used, never_works, outside, own_names, rules, selector, split
from .project import PAGE
from .review import compare, false_claims

ROOT = Path(__file__).parent.parent
SCRIPT = (ROOT / "engine" / "starts" / "tracker" / "script.js").read_text(encoding="utf-8")
STYLE = (ROOT / "engine" / "starts" / "tracker" / "style.css").read_text(encoding="utf-8")
HARD = r"""const pattern = /[/"'`{]+/g, half = 10 / 2 / 1;
// A comment with { and ' in it
const text = `a ${[1, 2].map((n) => `${n} }`).join('}')} {`;
/* function no() { */
async function* many(a = {}, { b } = {}) { return a / b; }
let later
later = 'x'
const page = find('a')
  .closest('b');
document.querySelector("#form").addEventListener('submit', (event) => {
  event.preventDefault();
});
if (half) { later = 1; } else { later = 2; }
class Box { constructor() { this.x = 1; } }
"""


class Reading(unittest.TestCase):
    def test_real_files_are_split_without_losing_anything(self) -> None:
        for path in [*(ROOT / "office" / "web").glob("*.js"), ROOT / "engine" / "page.js"]:
            code = path.read_text(encoding="utf-8")
            parts = split(code)
            self.assertEqual("".join("".join(parts).split()), "".join(code.split()), path.name)
            self.assertEqual(len(blank(code)), len(code), path.name)
        style = (ROOT / "office" / "web" / "style.css").read_text(encoding="utf-8")
        self.assertEqual("".join("".join(rules(style)).split()), "".join(style.split()))

    def test_names(self) -> None:
        self.assertEqual([names(part) for part in split(HARD)], [
            ["pattern", "half"], ["text"], ["many"], ["later"], ["later = 'x'"], ["page"], ["form.onsubmit"], ["if (half) { later = 1; } else { later = 2; }"], ["Box"],
        ])
        self.assertEqual({name: line for name, (_, line) in definitions(HARD).items()}, {"many": 5, "form.onsubmit": 10, "Box": 14})
        self.assertEqual([selector(rule) for rule in rules("/* { */ a,\nb { color: red }\n@media (width > 9px) { p { margin: 0 } }")], [["a, b"], ["@media (width > 9px)"]])

    def test_code_with_open_ends_is_not_readable(self) -> None:
        for broken in ("function a() {", "const a = 'x;\n", "a)", "const a = `x", "/* x", "const a = `${", "(]"):
            self.assertIsNone(split(broken), broken)
            self.assertIsNone(definitions(broken), broken)
        self.assertIsNone(rules("a { color: red"))


class Merging(unittest.TestCase):
    def test_a_reply_with_one_function_keeps_the_rest(self) -> None:
        new = "function say(text) {\n  find('message').textContent = text.toUpperCase();\n}\n"
        merged, left_out = keep_rest(SCRIPT, new)
        self.assertEqual(merged, SCRIPT.replace("textContent = text;\n}\n\nfunction add", "textContent = text.toUpperCase();\n}\n\nfunction add"))
        self.assertIn("showTotals", left_out)
        self.assertEqual(keep_rest(SCRIPT, SCRIPT), (SCRIPT, []))

    def test_a_new_value_stands_above_the_code_that_uses_it(self) -> None:
        for new in ("const limit = 500;\n\nfunction show() {\n  find('message').textContent = limit;\n}\n", "const limit = 500;\n"):
            merged, _ = keep_rest(SCRIPT, new)
            self.assertLess(merged.index("const limit"), merged.index("\nshow();"))
            self.assertEqual(merged.count("function show()"), 1)
        merged, _ = keep_rest(SCRIPT, "function count() {\n  return entries.length;\n}\n\nfunction show() {\n  count();\n}\n\ncount();\n")
        self.assertLess(merged.index("function count"), merged.index("function show()"))
        self.assertTrue(merged.endswith("count();\n"), merged[-80:])

    def test_the_same_handler_never_runs_twice(self) -> None:
        for new in ("document.getElementById('form').addEventListener('submit', add);\n", "document.querySelector('#form').onsubmit = (event) => add(event);\n"):
            merged, left_out = keep_rest(SCRIPT, new)
            self.assertNotIn("find('form').onsubmit", merged)
            self.assertIn(new.strip(), merged)
            self.assertNotIn("form.onsubmit", left_out)

    def test_a_script_inside_one_big_block_stays_as_it_is(self) -> None:
        for new in (f"document.addEventListener('DOMContentLoaded', () => {{\n{SCRIPT}}});\n", f"(() => {{\n{SCRIPT}}})();\n"):
            self.assertEqual(keep_rest(SCRIPT, new), (new, []))

    def test_rules_of_a_style(self) -> None:
        merged, left_out = keep_rest("a { color: red }\n\nb { color: blue }\n\na { margin: 0 }\n", "a { color: green }\n\n.big { color: gold }\n", True)
        self.assertEqual(["".join(rule.split()) for rule in rules(merged)], ["a{color:green}", ".big{color:gold}", "b{color:blue}"])
        self.assertEqual(left_out, ["b"])
        merged, _ = keep_rest(STYLE, ".over { color: red; }\n", True)
        self.assertIn(STYLE.strip(), merged)
        self.assertIn(".over { color: red; }", merged)

    def test_what_cant_be_read_is_not_touched(self) -> None:
        self.assertEqual(keep_rest(SCRIPT, "function add( {\n"), ("function add( {\n", []))


class Reviewing(unittest.TestCase):
    def test_compare_names_what_changed(self) -> None:
        before = {"index.html": "<p>", "style.css": "p {}", "script.js": SCRIPT}
        after = {"index.html": "<p><b>", "style.css": "p {}", "script.js": SCRIPT.replace("textContent = text;\n}", "textContent = `${text}!`;\n}\n\nfunction extra() {}", 1).replace("find('date').value = new", "find('date').value = '' + new")}
        changes = compare(before, after)
        self.assertEqual((changes["added"], changes["changed"], changes["removed"]), (["script.js: extra"], ["script.js: say"], []))
        self.assertEqual(changes["other"], ["index.html changed", "script.js changed outside its functions"])
        self.assertEqual(compare(before, before | {"script.js": SCRIPT.replace(";", "; // New", 1)})["other"], ["script.js only changed its comments or spacing"])
        self.assertEqual(compare(before, before | {"script.js": "function ("})["other"], ["script.js is not working JavaScript"])

    def test_claims_about_a_page(self) -> None:
        before = {"index.html": "<p>", "style.css": "p {}", "script.js": SCRIPT}
        after = before | {"script.js": SCRIPT.replace("textContent = text;", "textContent = `${text}!`;", 1)}
        self.assertEqual(false_claims("I changed the function `say` in script.js.", before, after), [])
        self.assertEqual(false_claims("I updated showTotals() and added a rule to style.css.", before, after), ["showTotals", "style.css"])


class NeverUsed(unittest.TestCase):
    def test_a_function_that_nothing_calls(self) -> None:
        page = {"index.html": "<button onclick='go()'>Go</button>", "script.js": "function go() { show(); }\nfunction show() { say(`${money(1)}`); }\nconst money = (n) => n;\nfunction say(text) {}\nfunction showCount() {}\nfind('form').onsubmit = go;\n"}
        self.assertEqual(never_used(page), ["showCount"])
        self.assertEqual(never_used(page | {"script.js": page["script.js"] + "showCount();\n"}), [])
        self.assertEqual(never_used(page | {"script.js": "function open() {"}), [])


class NeverWorks(unittest.TestCase):
    def test_a_constant_that_gets_a_new_value(self) -> None:
        for code in ("function clear() {\n  tasks = tasks.filter((task) => !task.done);\n}", "if (full) tasks = [];", "find('x').onclick = () => { tasks = []; };"):
            self.assertEqual(never_works(f"const tasks = [];\nsave(JSON.stringify(tasks));\n{code}\n"), ["tasks"], code)

    def test_what_is_fine(self) -> None:
        for code in ("function f(tasks) {\n  tasks = [];\n}", "function f() {\n  let tasks = 1;\n  tasks = 2;\n}", "function f(tasks = []) {}", "if (tasks == 1) page.tasks = 3;", "// tasks = 3\nsay('tasks = 3');", "find('x').onclick = tasks => {\n  tasks = 1;\n};"):
            self.assertEqual(never_works(f"const tasks = [];\n{code}\n"), [], code)
        self.assertEqual(never_works("let tasks = [];\ntasks = [1];\n"), [])
        self.assertEqual(never_works("const tasks = ["), [])


class OwnNames(unittest.TestCase):
    TOTAL = "function total(list) { return list.length; }\n"

    def test_a_value_that_hides_its_function(self) -> None:
        for before, after in (
            ("function check() {\n  const total = total(entries);\n  if (total > 5) say(`${total} is more than total`);\n}", "function check() {\n  const totalValue = total(entries);\n  if (totalValue > 5) say(`${totalValue} is more than total`);\n}"),
            ("find('x').onclick = () => { let total = 1 + total(a); say('total', all.total, { total: total }); };", "find('x').onclick = () => { let totalValue = 1 + total(a); say('total', all.total, { total: totalValue }); };"),
            ("function f() { if (a) { const total = total(a); } return total(b); }", "function f() { if (a) { const totalValue = total(a); } return total(b); }"),
            ("const totalValue = 1;\nfunction f() { const total = total(a); return total; }", "const totalValue = 1;\nfunction f() { const totalValue2 = total(a); return totalValue2; }"),
        ):
            self.assertEqual(own_names(self.TOTAL + before), self.TOTAL + after)
        self.assertIn("const totalValue = total(entries);", merge(self.TOTAL, "function f() { const total = total(entries); return total; }", "script.js")[0])

    def test_everything_else_stays(self) -> None:
        for code in ("function f() { const total = 5; return total; }", "function f() { const total = (x) => x; return total(1); }", "function f() { const sum = total(a); return sum; }", "// const total = total(a)\nsay('const total = total(a)');",
                     "function f() { const total = total(a); return { total }; }", "function f() { const total = total(a); return { a, total, b }; }", "function f() {"):
            self.assertEqual(own_names(self.TOTAL + code), self.TOTAL + code)


class Replies(unittest.TestCase):
    def test_files_by_label_and_by_language(self) -> None:
        reply = "FILE: index.html\n```html\n<p>\n```\n\n**script.js**\n```js\nlet a;\n```\nAnd\n```css\np {}\n```\nI added p."
        self.assertEqual(read_reply(reply, PAGE), ({"style.css": "p {}\n", "index.html": "<p>\n", "script.js": "let a;\n"}, "And\nI added p."))

    def test_a_script_can_come_in_parts(self) -> None:
        reply = "FILE: script.js\n```javascript\nlet a;\n```\nFILE: script.js\n```javascript\nlet b;\n```"
        self.assertEqual(read_reply(reply, PAGE)[0], {"script.js": "let a;\nlet b;\n"})
        self.assertEqual(read_reply("```javascript\n// script.js\nlet a;\n```", PAGE)[0], {"script.js": "// script.js\nlet a;\n"})


if __name__ == "__main__":
    unittest.main()
