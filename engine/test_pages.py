"""Projects for the browser, from the idea to the finished page. The AI's answers are scripted, and the browser is real."""
import io
import json
import re
import sqlite3
import unittest
from contextlib import closing, redirect_stdout
from unittest import mock

from . import __main__ as terminal, pages
from .agent import task_messages
from .core import Engine
from .features import KINDS, describe_feature, make_check, read_form
from .libraries import LIBRARIES
from .manager import plan_problems
from .page import find_browsers, use_pages
from .project import PAGE, SAVED, Refused
from .starts import STARTS, TERMINAL, suggest
from .test_engine import PLAN, EngineCase, FakeModel
from .try_features import add_feature

NOTE = """FILE: index.html
```html
{html}```

FILE: script.js
```javascript
function add(event) {{
  event.preventDefault();
  const amount = Number(find('amount').value);
  const category = find('category').value;
  const date = find('date').value;
  const note = find('note').value;
  if (!(amount > 0)) return say('The amount has to be a number above zero.');
  if (!date) return say('Choose a date.');
  {needed}
  say('');
  entries.push({{ amount, category, date, note }});
  save();
}}

function makeRow(entry) {{
  const row = document.createElement('li');
  row.textContent = `${{entry.date}} ${{entry.category}} ${{money(entry.amount)}} ${{entry.note ?? ''}}`;
  const button = document.createElement('button');
  button.textContent = 'Delete';
  button.onclick = () => remove(entry);
  row.append(button);
  return row;
}}
```
I added a note."""
SHOW = "FILE: script.js\n```javascript\nfunction show() {\n  showList();\n  showTotals();\n  say(total(entries) > 500 ? 'Over budget' : '');\n%s}\n```\nDone."
CAREFUL = "entries.some((entry) => entry.amount > 200)"
START, START_CHECKS = STARTS["tracker"].files, STARTS["tracker"].checks
HTML = START["index.html"].replace("    <button>Add</button>", '    <label>Note <input id="note"></label>\n    <button>Add</button>')
ADDS_NOTE = NOTE.format(html=HTML, needed="")
FORGETS_OLD = ADDS_NOTE.replace("${entry.note ?? ''}", "${entry.note}")
OTHER_CHOICES = f"""FILE: index.html
```html
{START["index.html"].replace("Food", "Groceries").replace("Rent", "Home")}```"""
NO_NOTE = "FILE: script.js\n```javascript\nfunction say(text) {\n  find('message').textContent = ` ${text}`;\n}\n```\nI added the function `showNotes`."
STEP = json.dumps({"steps": [{"title": "Add a note", "kind": "change", "goal": "The form asks for a note, and the list shows it."}]})
PICKED = (json.dumps({"kind": "field"}), json.dumps({"name": "Note", "choices": [], "type": "words"}))
IDEA = "I want to track my expenses, with a note for each."


@unittest.skipUnless(find_browsers(), "This needs Edge, Chrome, or Chromium.")
class PageCase(EngineCase):
    def started(self, *replies) -> Engine:
        """An engine with a browser project whose plan is approved."""
        engine = self.open(PLAN, *replies)
        engine.drafts = 1  # So that a wrong answer goes straight to the first fix.
        engine.start_project("Money")
        engine.brainstorm("money", IDEA)
        engine.approve_plan("money")
        return engine

    def working(self, *replies) -> Engine:
        """The same, with one approved step that adds a note, and permission."""
        engine = self.started(STEP, *PICKED, *replies)
        steps, problems = engine.draft("money")
        self.assertEqual(problems, [])
        engine.approve_steps("money", steps)
        engine.allow("money")
        return engine


class Planning(PageCase):
    def test_which_ideas_become_a_page(self) -> None:
        for idea in ("I want to track my expenses.", "Help me keep a budget.", "See what I spent per category.", "Something that shows where my money goes.", "Keep a list of everything I buy."):
            self.assertEqual(suggest(idea), "tracker", idea)
        for idea in ("An expense tracker for the terminal.", "A number guessing game.", "A budget game.", "Split expenses between friends.", "A to-do list.", "a calculator", "A quiz about what things cost."):
            self.assertEqual(suggest(idea), TERMINAL, idea)

    def test_the_player_can_switch_until_the_plan_is_approved(self) -> None:
        engine = self.open(PLAN, PLAN, PLAN, PLAN)
        engine.start_project("Money")
        with self.assertRaises(Refused):
            engine.switch("money", "terminal")
        engine.brainstorm("money", IDEA)
        self.assertEqual(engine.project("money")["kind"], "page")
        engine.brainstorm("money", "Call it Coins.")
        engine.switch("money", "terminal")
        project, asked = engine.project("money"), self.model.asked[-1]["messages"]
        self.assertEqual((project["kind"], len(project["talk"]), asked[1]["content"]), ("terminal", 2, f"{IDEA}\nCall it Coins."))
        self.assertIn("terminal", asked[0]["content"])
        engine.switch("money", "tracker")
        engine.approve_plan("money")
        with self.assertRaises(Refused):
            engine.switch("money", "terminal")

    def test_a_page_project_starts_from_a_page_that_works(self) -> None:
        engine = self.started()
        self.assertEqual(engine.code("money").files(), START)
        [start] = engine.tasks("money")
        self.assertEqual((start["state"], [check["kind"] for check in start["checks"]]), ("start", [kind for kind, _ in START_CHECKS]))
        self.assertEqual(engine.projects()[0]["done"], 0)
        self.assertEqual(engine.code("money").git("status", "--porcelain"), "")
        self.assertIsNone(engine.work("money"))
        with self.assertRaisesRegex(Refused, "nothing to undo"):
            engine.undo("money")

    def test_every_kind_has_a_question(self) -> None:
        self.assertEqual(pages.MEANS.keys(), KINDS.keys())
        self.assertEqual(plan_problems(PLAN), [])

    def test_a_step_gets_a_check_that_fails_now(self) -> None:
        engine = self.started(STEP, json.dumps({"kind": "delete"}), *PICKED)
        [step], problems = engine.draft("money")
        self.assertEqual((problems, step["files"], step["agent"], step["checks"][0]["new"]), ([], PAGE, "upgrader", {"name": "Note", "type": "text"}))
        # Deleting works already, so it was left out of the second question.
        self.assertNotIn("delete", self.model.asked[-2]["schema"]["properties"]["kind"]["enum"])
        self.assertIn(STARTS["tracker"].already[0], self.model.asked[1]["messages"][1]["content"])

    def test_without_a_check_the_player_picks_one(self) -> None:
        engine = self.started(STEP, *[json.dumps({"kind": kind}) for kind in ("delete", "keep", "delete")])
        said = []
        engine.listen = lambda event: said.append(event["text"])
        [step], problems = engine.draft("money")
        self.assertEqual(step["checks"], [])
        self.assertTrue(problems)
        with self.assertRaisesRegex(Refused, "does this already"):
            engine.pick_check("money", 1, "delete", {})
        with self.assertRaisesRegex(Refused, "no field 'Shop'"):
            engine.pick_check("money", 1, "order", {"field": "Shop", "first": "high"})
        [step], problems = engine.pick_check("money", 1, "order", {"field": "Amount", "first": "high"})
        self.assertEqual((problems, step["checks"][0]["field"]), ([], "Amount"))
        self.assertTrue(engine.approve_steps("money", [step]))

    def test_a_new_choice_gets_its_own_check(self) -> None:
        step = json.dumps({"steps": [{"title": "One more category", "kind": "change", "goal": "A person can choose Games as a category."}]})
        engine = self.started(step, json.dumps({"kind": "choice"}), json.dumps({"field": "Category", "choice": '"Games"'}))
        [step], problems = engine.draft("money")
        self.assertEqual((problems, step["checks"][0]["choice"]), ([], "Games"))

    def picked(self, goal: str, *answers: dict) -> dict:
        kind, about = pages.pick(FakeModel(*map(json.dumps, answers)).ask, goal, read_form(STARTS["tracker"].files), 0, [])
        return {"kind": kind, **about}

    def test_a_step_says_what_the_player_approved(self) -> None:
        wish = 'The page shows how many expenses there are, such as "3 expenses".'
        written = lambda *goals: json.dumps({"steps": [{"title": "Count", "kind": "change", "goal": goal} for goal in goals]})
        reworded = "A count is next to the total amount."  # With this, the check would look for the amount.
        picked = (json.dumps({"kind": "result"}), json.dumps({"words": "expenses", "works_out": "the sum", "counts": "all of them", "number": "Amount", "choice_of": "Category"}))
        engine = self.open(f"## Goal\nA page.\n\n## Features\n- {wish}\n\n## Done when\n- It works.", written(reworded), *picked, written(reworded), *picked, written("It counts the expenses.", "It greets me above the expenses."), *picked * 2)
        engine.start_project("Money")
        engine.brainstorm("money", "I want to track my expenses.")
        engine.approve_plan("money")
        [step], _ = engine.draft("money")
        self.assertIn("Use 1 step.", self.model.asked[1]["messages"][0]["content"])
        self.assertEqual((step["goal"], step["checks"][0]["works"]), (wish, "count"))
        [number] = engine.approve_steps("money", [step])
        engine.update("tasks", number, state="done")
        [step], _ = engine.draft("money", wish + " Nothing else.")
        self.assertEqual(step["goal"], wish + " Nothing else.")
        steps, _ = engine.draft("money", "Count them, and greet me.")  # Two steps for one wish are two parts of it.
        self.assertEqual([step["goal"] for step in steps], ["It counts the expenses.", "It greets me above the expenses."])

    def test_the_manager_reads_what_it_can_choose_from(self) -> None:
        form = read_form(STARTS["tracker"].files)
        for goal, kinds in (("A button called Undo brings back the last one.", ["button"]), ("The form asks for the shop too, in a field called Shop. A button brings the last one back.", ["field"]), ("The page brings the last one back.", None)):
            model = FakeModel('{"kind": "button"}', '{"button": "Undo", "does": "it brings back what was deleted"}')
            self.assertEqual(pages.pick(model.ask, goal, form, 0, []), ("button", {"button": "Undo", "does": "undo"}))
            self.assertEqual(re.findall(r"^(\w+): ", model.asked[0]["messages"][0]["content"], re.MULTILINE), kinds or list(pages.MEANS))
            question = model.asked[1]["messages"][-1]["content"]
            self.assertTrue(all(text in question for text in pages.CLICKS))
            self.assertLess(question.index("something else"), question.index("What is written on the button"))  # After the question, a small model takes one of these for the name.

    def test_a_click_is_only_what_the_wish_says(self) -> None:
        does = {word: text for text, word in pages.CLICKS.items()}
        for goal, answer, expected in (
            ("A button called Double makes an amount twice as high.", "copy", "change"), ("A button called Clear done deletes every task that is done.", "clear", "change"), ("A button called Start over deletes all expenses.", "clear", "clear"),
            ("A button called Undo brings the last one back.", "undo", "undo"), ("A button called Star puts a star in front of it.", "clear", "change"),
        ):
            self.assertEqual(self.picked(goal, {"kind": "button"}, {"button": "x", "does": does[answer]})["does"], expected)
        found = {"words": "Spent", "works_out": "the sum", "counts": "all of them", "number": "Amount", "choice_of": "Category"}
        for goal, counts in (("It shows how much was spent today, such as Spent: $4.00", "today"), ("It shows how much was spent this month, such as Spent: $4.00", "month"), ("It shows how much was spent, such as Spent: $4.00", "all")):
            self.assertEqual(self.picked(goal, {"kind": "result"}, found)["counts"], counts)

    def test_a_result_gets_a_check_that_works_it_out(self) -> None:
        found = {"words": "This month: $40.00", "works_out": "the sum", "counts": "only those from this month", "number": "Amount", "choice_of": "Category"}
        self.assertEqual(self.picked("The page shows how much was spent this month.", {"kind": "result"}, found), {"kind": "result", "label": "This month", "works": "sum", "field": "Amount", "counts": "month"})
        found |= {"words": "the category", "works_out": "the choice with the highest sum", "counts": "all of them"}
        self.assertEqual(self.picked("The page shows where most of the money goes, such as Most: Rent.", {"kind": "result"}, found), {"kind": "result", "label": "Most", "works": "top", "field": "Amount", "each": "Category", "counts": "all"})
        found |= {"words": "on food", "works_out": "how many there are", "counts": "only those with Food"}
        self.assertEqual(self.picked('The page shows how many expenses are for food, such as "2 meals".', {"kind": "result"}, found), {"kind": "result", "label": "meals", "works": "count", "counts": "choice", "by": "Category", "choice": "Food"})
        found |= {"words": "expenses", "works_out": "the sum", "counts": "all of them"}
        self.assertEqual(self.picked("When no expenses exist, the page shows 'Nothing here yet'. The list displays a total count of expenses like '3 expenses'.", {"kind": "result"}, found), {"kind": "result", "label": "expenses", "works": "count", "counts": "all"})
        self.assertEqual(self.picked("The page shows how much was spent on a number of trips, such as Trips: $40.00.", {"kind": "result"}, found)["works"], "sum")
        for goal, works in (("The page shows the amount of the largest expense in the list, formatted as 'Biggest: $X.XX'.", "high"), ("The average of all amounts is shown.", "average"), ("The biggest category and its sum are shown.", "sum"), ("It shows the sum of the amounts.", "sum")):
            self.assertEqual(self.picked(goal, {"kind": "result"}, found)["works"], works)
        self.assertEqual(self.picked("The page greets me.", {"kind": "result"}, found | {"works_out": "something else"}, {"words": "Hello", "when": "there are entries in the list"})["words"], "Hello")

    def test_an_example_that_changes_is_worked_out_or_not_tested(self) -> None:
        form = read_form(STARTS["tracker"].files)
        for example, label in (("Rent is 40% of everything", "of everything"), ("This month: $40.00", "This month"), ("You spent $40 so far", "You spent"), ("Most: Rent", "Most")):
            self.assertEqual(pages.label_in("x", f"It shows something, such as {example}", form), label)
        found = {"words": "of all is food", "works_out": "what percentage of the sum one choice is", "counts": "all of them", "number": "Amount", "choice_of": "Category"}
        self.assertEqual(self.picked("It shows the percentage that went to Food, such as 30% of all is food.", {"kind": "result"}, found), {"kind": "result", "label": "of all is food", "works": "part", "field": "Amount", "counts": "choice", "by": "Category", "choice": "Food"})
        self.assertEqual(self.picked("It shows what percentage went to Food.", {"kind": "result"}, found)["label"], "")
        self.assertEqual(self.picked("It shows how many are for Rent, such as Rent: 2 times.", {"kind": "result"}, found | {"works_out": "how many there are"}), {"kind": "result", "label": "", "works": "count", "counts": "choice", "by": "Category", "choice": "Rent"})
        self.assertEqual(self.picked("Every expense says which weekday it was.", {"kind": "result"}, found | {"works_out": "the day of the week of each entry"}), {"kind": "result", "label": "", "works": "weekday", "counts": "all"})
        for goal, offered in (("It shows the biggest one.", []), ("It shows what percentage is Food.", ["what percentage of the sum one choice is"]), ("Each one shows its weekday.", ["the day of the week of each entry"])):
            model = FakeModel('{"kind": "result"}', json.dumps(found | {"works_out": "something else"}), '{"words": "x", "when": "the list is empty"}')
            pages.pick(model.ask, goal, form, 0, [])
            self.assertEqual([text for text in ("what percentage of the sum one choice is", "the day of the week of each entry") if text in model.asked[1]["messages"][3]["content"]], offered)
        for words, goal, only in (("left over", "It shows what is left, such as 40 left over.", True), ("3 left over", "It shows what is left, such as 40 left over.", True), ("3 days left", "It shows how many days are left, such as 16 days left.", True), ("3 expenses", "It shows how many there are, such as 5 expenses.", False), ("0 of 3 done", "It shows what is done, such as 0 of 3 done.", False), ("Well done", "It shows a message, such as Well done.", False), ("Hello", "It says hello.", False)):
            self.assertEqual(pages.only_a_part({"kind": "words", "when": "entries", "words": words}, goal), only)
        part = ('{"kind": "words"}', '{"words": "left over", "when": "there are entries in the list"}')
        engine = self.started(json.dumps({"steps": [{"title": "Left", "kind": "change", "goal": "It shows what is left, such as 40 left over."}]}), *part * 3)
        said = []
        engine.listen = lambda event: said.append(event["text"])
        [step], problems = engine.draft("money")
        self.assertEqual(step["checks"], [])
        self.assertIn("has no checks", problems[0])
        self.assertTrue(any("I can't test it" in text for text in said))

    def test_nothing_is_added_twice(self) -> None:
        self.assertEqual(self.picked("An expense that is already in the list is not added again.", {"kind": "refuse"}, {"field": "Amount", "wrong": "5"}), {"kind": "refuse", "field": "Amount", "wrong": "the same again"})

    def test_a_description_is_not_taken_for_words(self) -> None:
        long = json.dumps({"words": "The page shows the word expenses whenever there is at least one.", "when": "there are entries in the list"})
        step = json.dumps({"steps": [{"title": "Greet me", "kind": "change", "goal": "The page shows Welcome back when there are expenses."}]})
        engine = self.started(step, json.dumps({"kind": "words"}), long, json.dumps({"kind": "words"}), json.dumps({"words": "Welcome back", "when": "there are entries in the list"}))
        [step], problems = engine.draft("money")
        self.assertEqual((problems, step["checks"][0]["words"]), ([], "Welcome back"))

    def test_the_players_words_change_the_check(self) -> None:
        engine = self.started(STEP, *PICKED, json.dumps({"kind": "field"}), json.dumps({"name": "Shop", "choices": [], "type": "words"}))
        steps, _ = engine.draft("money")
        [step], problems = engine.change_step("money", steps, 1, "Call it Shop.")
        self.assertEqual((problems, step["checks"][0]["new"]["name"]), ([], "Shop"))
        self.assertIn("also said: Call it Shop.", step["goal"])

    def test_details_come_from_the_feature_itself(self) -> None:
        self.assertEqual(pages.shown_words("x", "empty", 'It shows "Over budget" when the total is above $1,500.50.'), {"words": "Over budget", "when": "total", "limit": "1500.50"})
        self.assertEqual(pages.shown_words("x", "empty", "It shows Careful while one expense is above 200.")["stays"], True)
        self.assertEqual(pages.shown_words("Big", "entries", "Mark an expense over 100 as Big."), {"words": "Big", "when": "entry", "limit": "100"})
        self.assertEqual(pages.shown_words("12 expenses", "empty", "Count them."), {"words": "3 expenses", "when": "entries"})
        self.assertEqual(pages.shown_words("It shows a count.", "entries", "It doesn't hide a message, such as '3 expenses', when there are any.")["words"], "3 expenses")
        self.assertEqual(pages.new_field("Paid", "text", ["Cash", "Card", "Coins"], "Paid with cash or card"), {"name": "Paid", "type": "choice", "choices": ["Cash", "Card"]})
        self.assertEqual(pages.new_field("Note:", "text", ["Small"], "A note"), {"name": "Note", "type": "text"})

    def test_an_earlier_version_had_no_kinds(self) -> None:
        self.folder.mkdir(exist_ok=True)
        with closing(sqlite3.connect(self.folder / "engine.db")) as db, db:
            db.execute("CREATE TABLE projects (name TEXT PRIMARY KEY, title TEXT NOT NULL, allowed INTEGER DEFAULT 0, talk TEXT DEFAULT '[]', plan TEXT, approved INTEGER DEFAULT 0, draft TEXT)")
            db.execute("INSERT INTO projects (name, title) VALUES ('old', 'Old')")
        self.assertEqual(self.open().project("old")["kind"], "terminal")


class Building(PageCase):
    def test_a_step_is_built_checked_and_saved(self) -> None:
        engine = self.working(NO_NOTE, ADDS_NOTE)
        task = engine.work("money")
        self.assertEqual((task["state"], task["report"]["fixes"], task["report"]["problems"]), ("needs you", 1, []))
        asked = self.model.asked[-1]["messages"]
        # Its first answer had one function, so it gets the page as it is now, and not that answer.
        self.assertEqual([message["role"] for message in asked], ["system", "user"])
        self.assertIn("find('message').textContent = ` ${text}`;", asked[1]["content"])
        self.assertIn("FILE: style.css\n```css\n", asked[1]["content"])
        self.assertRegex(asked[1]["content"], "these fail now:\n\n.*Note")
        self.assertIn("showTotals", task["result"]["script.js"])
        self.assertEqual(task["report"]["changes"]["changed"], ["script.js: say", "script.js: add", "script.js: makeRow"])
        self.assertEqual((task["report"]["untested"], {row["screen"] for row in task["report"]["checks"]}), ([], {""}))
        self.assertEqual(len(task["report"]["checks"]), 1 + len(START_CHECKS) + 3)
        engine.accept(task["id"])
        self.assertIn('id="note"', engine.code("money").files()["index.html"])
        self.assertEqual(engine.projects()[0]["done"], 1)
        engine.undo("money")
        self.assertEqual(engine.code("money").files(), START)

    def test_false_claims_about_a_page_are_found(self) -> None:
        engine = self.working(*[NO_NOTE] * 4)
        report = engine.work("money")["report"]
        self.assertEqual((report["verdict"], report["false_claims"]), ("failed", ["showNotes"]))

    def test_entries_from_before_have_to_survive(self) -> None:
        engine = self.working(FORGETS_OLD, ADDS_NOTE)
        task = engine.work("money")
        self.assertEqual((task["state"], task["report"]["fixes"]), ("needs you", 1))
        self.assertIn('The page shows "undefined"', self.model.asked[-1]["messages"][1]["content"])

    def test_the_last_entry_must_not_stay(self) -> None:
        stays = ADDS_NOTE.replace("function makeRow", "function show() {\n  if (!entries.length) return say('Nothing here yet');\n  showList();\n  showTotals();\n}\n\nfunction makeRow")
        engine = self.working(stays, "FILE: script.js\n```javascript\nfunction show() {\n  showList();\n  showTotals();\n}\n```\nIt always shows the list.")
        task = engine.work("money")
        self.assertEqual((task["state"], task["report"]["fixes"]), ("needs you", 1))
        self.assertIn("Every entry was deleted, but the page still shows", self.model.asked[-1]["messages"][1]["content"])

    def test_an_agent_is_told_what_it_never_calls(self) -> None:
        engine = self.working("FILE: script.js\n```javascript\nfunction showNote() {\n  say('Koala');\n}\n```\nI called it in `show`.", ADDS_NOTE)
        self.assertEqual(engine.work("money")["state"], "needs you")
        self.assertIn("Nothing uses the function showNote, so it never runs.", self.model.asked[-1]["messages"][1]["content"])

    def test_a_page_gets_three_answers_before_the_first_fix(self) -> None:
        engine = self.working("no code", "no code", ADDS_NOTE)
        engine.drafts = None
        task = engine.work("money")
        self.assertEqual((task["state"], task["report"]["fixes"], task["tries"]), ("needs you", 0, 3))
        asked = self.model.asked[-3:]
        self.assertEqual([one["temperature"] for one in asked], [0.2, 0.6, 0.9])
        self.assertEqual(asked[0]["messages"], asked[2]["messages"])

    def test_a_line_that_always_fails_is_found_without_running_it(self) -> None:
        clears = ADDS_NOTE.replace("function makeRow", "function clearAll() {\n  entries = [];\n  save();\n}\nfind('message').onclick = clearAll;\n\nfunction makeRow")
        engine = self.working(clears, clears.replace("entries = []", "entries.length = 0"))
        task = engine.work("money")
        self.assertEqual((task["state"], task["report"]["fixes"]), ("needs you", 1))
        self.assertIn("entries is a const, so entries = ... always fails.", self.model.asked[-1]["messages"][1]["content"])

    def test_checks_are_made_again_for_a_form_that_is_different(self) -> None:
        step = {"title": "Other categories", "agent": "upgrader", "files": PAGE, "goal": "Use Groceries and Home instead of Food and Rent.", "checks": []}
        engine = self.started(OTHER_CHOICES)
        engine.allow("money")
        form = read_form(START)
        engine.approve_steps("money", [step | {"checks": [make_check("words", form, words="Groceries", when="entries")]}])
        task = engine.work("money")
        self.assertEqual((task["state"], task["report"]["asks"]), ("stopped", True))
        engine.replace(task["id"])
        task = engine.task(task["id"])
        self.assertEqual((task["state"], task["report"]["verdict"]), ("needs you", "passed"))
        self.assertEqual([check["kind"] for check in task["checks"]], ["words", "total"])
        engine.accept(task["id"])

    def warns_twice(self, goal: str, *replies: str) -> dict:
        """A page that already says Over budget gets a second warning."""
        engine, form, step = self.started(SHOW % "", *replies), read_form(START), {"title": "Warn me", "agent": "upgrader", "files": PAGE}
        engine.allow("money")
        engine.approve_steps("money", [step | {"goal": "Show Over budget above 500.", "checks": [make_check("words", form, words="Over budget", when="total", limit="500")]}])
        engine.accept(engine.work("money")["id"])
        engine.approve_steps("money", [step | {"goal": goal, "checks": [make_check("words", form, words="Careful", when="entry", limit="200")]}])
        return engine.work("money")

    def test_two_messages_in_one_place_go_back_to_the_agent(self) -> None:
        """A real answer. Both warnings can be there, so the player isn't asked which one is right."""
        html = START["index.html"].replace('<p id="message"></p>', '<p id="message"></p><p id="careful"></p>')
        own = f"FILE: index.html\n```html\n{html}```\n\n" + SHOW % f"  find('careful').textContent = {CAREFUL} ? 'Careful' : '';\n"
        task = self.warns_twice("Show Careful while one expense is above 200.", SHOW % f"  if ({CAREFUL}) say('Careful');\n", own)
        self.assertEqual((task["state"], task["report"]["fixes"]), ("needs you", 1))
        self.assertIn('"Careful" took its place. Give it an element of its own in index.html, such as <p id="over-budget"></p>.', self.model.asked[-1]["messages"][1]["content"])

    def test_a_message_that_has_to_replace_another_is_a_question(self) -> None:
        task = self.warns_twice("Show Careful instead of Over budget while one expense is above 200.", SHOW % f"  if ({CAREFUL}) say('Careful');\n")
        self.assertEqual((task["state"], task["report"]["asks"]), ("stopped", True))

    def test_a_changed_page_needs_permission(self) -> None:
        engine = self.started(STEP, *PICKED)
        code = engine.code("money")
        code.path("script.js").write_text("// Mine\n" + START["script.js"], encoding="utf-8")
        for blocked in (lambda: engine.draft("money"), lambda: engine.open_page("money"), lambda: engine.export("money")):
            with self.assertRaisesRegex(Refused, "Allow this project"):
                blocked()

    def test_an_agent_gets_all_three_files_and_the_rules_for_pages(self) -> None:
        task = {"title": "T", "goal": "G", "files": PAGE, "checks": [], "note": "", "agent": "fixer"}
        system, asked = (message["content"] for message in task_messages(task, START, [], []))
        self.assertIn("with no libraries and nothing from the internet", system)
        self.assertNotIn("Python", system)
        for name in PAGE:
            self.assertIn(f"FILE: {name}", asked)
        self.assertIn("T12:00", asked)  # The page has a field for a date.
        plain = START | {"index.html": START["index.html"].replace('type="date"', 'type="text"')}
        self.assertNotIn("T12:00", task_messages(task, plain, [], [])[1]["content"])


class Using(PageCase):
    def test_what_the_player_enters_is_kept_outside_of_git(self) -> None:
        engine = self.working(ADDS_NOTE)
        self.assertEqual(engine.open_page("money")["saved"], {})
        engine.save_page("money", {"entries": "[1]"})
        self.assertEqual(engine.open_page("money")["saved"], {"entries": "[1]"})
        self.assertEqual(engine.code("money").git("status", "--porcelain"), "")
        task = engine.work("money")
        opened = engine.open_page("money")
        self.assertEqual((opened["keeps"], opened["saved"], 'id="note"' in opened["page"]), (False, {"entries": "[1]"}, True))
        engine.save_page("money", {"entries": "[2]"})  # Only for trying out the change.
        self.assertEqual(engine.code("money").saved(), {"entries": "[1]"})
        engine.accept(task["id"])
        engine.undo("money")
        self.assertEqual(engine.code("money").saved(), {"entries": "[1]"})

    def test_saved_data_is_checked(self) -> None:
        engine = self.started()
        for wrong in ({"a": 1}, ["a"], {"a": "x" * 6_000_000}):
            with self.assertRaises((Refused, ValueError)):
                engine.save_page("money", wrong)
        path = engine.code("money").root / SAVED
        self.assertFalse(path.exists())
        path.write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(Refused, "can't be read"):
            engine.open_page("money")
        self.assertEqual(path.read_text(encoding="utf-8"), "{")

    def test_one_file_that_works_without_the_app(self) -> None:
        engine = self.started()
        engine.allow("money")
        path = engine.export("money")
        page = path.read_text(encoding="utf-8")
        self.assertEqual(path.name, "my-money.html")
        self.assertIn("function showTotals", page)
        self.assertNotIn('src="script.js"', page)
        self.assertEqual(engine.code("money").git("status", "--porcelain"), "")

    def test_one_file_with_a_library_has_its_license(self) -> None:
        engine = self.started()
        engine.allow("money")
        for name, library in LIBRARIES.items():
            with self.subTest(name):
                files = START | {"index.html": START["index.html"].replace('<script src="script.js">', f'{library.tag}\n  <script src="script.js">')}
                engine.code("money").apply({"index.html": files["index.html"]}, "Use a library", ("Test", "test@localhost"))
                page = engine.export("money").read_text(encoding="utf-8")
                self.assertNotIn(library.tag, page)
                comment = page[page.rindex("<!--"):]
                self.assertIn(f"This page contains {library.version}.", comment)
                self.assertIn('THE SOFTWARE IS PROVIDED "AS IS"', comment.upper())
                self.assertEqual(comment.count("-->"), 1)
                # It opens in the locked frame, so it needs nothing from the internet.
                [result] = use_pages([{"page": page, "steps": [{"do": "see", "text": "My expenses"}]}], next(iter(find_browsers())))
                self.assertEqual((result["problem"], result["errors"]), (None, []))
                self.assertNotIn("Its license", result["screen"])

    def test_a_mistake_the_player_shows_becomes_a_check(self) -> None:
        engine = self.started()
        engine.allow("money")
        code = engine.code("money")
        broken = START["script.js"].replace("sum + entry.amount", "sum + Math.round(entry.amount)")
        code.apply({"script.js": broken}, "Break it", ("Test", "test@localhost"))
        did = [{"do": "type", "into": "Amount", "text": "2.50"}, {"do": "click", "on": "Add"}]
        now = 1768478400000
        with self.assertRaisesRegex(Refused, "the page shows '2.50'"):
            engine.show_wrong("money", {}, now, did, "2.50", True)
        with self.assertRaisesRegex(Refused, "could not do the same"):
            engine.show_wrong("money", {}, now, [{"do": "click", "on": "Nowhere"}], "2.50", True)
        check = engine.show_wrong("money", {}, now, did, "Everything: $2.50", True)
        self.assertEqual(describe_feature(check), "Enter 2.50 as Amount and click Add. Then the page must show 'Everything: $2.50'.")
        [step] = engine.project("money")["draft"]["steps"]
        self.assertEqual((step["agent"], step["checks"]), ("fixer", [check]))
        engine.approve_steps("money", [step])
        self.model.replies.append("```javascript\nfunction total(some) {\n  return some.reduce((sum, entry) => sum + entry.amount, 0);\n}\n```\nFixed.")
        task = engine.work("money")
        self.assertEqual((task["state"], task["report"]["problems"]), ("needs you", []))

    def test_a_mistake_in_a_change_that_waits(self) -> None:
        engine = self.working(ADDS_NOTE, *PICKED)
        number = engine.work("money")["id"]
        check = engine.show_wrong("money", {}, 1768478400000, [], "No notes yet", True)
        self.assertEqual(engine.task(number)["draft"]["checks"], [check])
        with self.assertRaisesRegex(Refused, "does this already"):
            engine.pick_proof(number, "keep", {})
        [picked] = engine.pick_proof(number, "order", {"field": "Note", "first": "low"})
        self.assertEqual(engine.task(number)["draft"]["checks"], [picked])
        engine.reject(number, engine.task(number)["draft"]["why"], [picked])
        self.assertEqual([check["kind"] for check in engine.task(number)["checks"]], ["field", "order"])

    def test_the_starting_form(self) -> None:
        self.assertEqual([field["name"] for field in read_form(START)], ["Amount", "Category", "Date"])


if __name__ == "__main__":
    unittest.main()


class Terminal(PageCase):
    def typed(self, *answers: str):
        return mock.patch("builtins.input", side_effect=answers)

    def test_a_page_without_the_office(self) -> None:
        engine = self.open(PLAN, PLAN, PLAN, STEP, *PICKED, ADDS_NOTE)
        answers = ["Money", IDEA, "switch terminal", "switch tracker", "yes", "check 1", "11", "5", "check 1", "10", "Nothing here yet", "empty", "check 1", "6", "Note", "text", "yes", "yes", "yes", "save", ""]
        with self.typed(*answers), redirect_stdout(io.StringIO()) as screen:
            terminal.play(engine)
        for line in ("It runs in a terminal window, in Python.", "It runs as a page in your browser.", "does this already", "must show 'Nothing here yet'", "They are locked in", "my-money.html"):
            self.assertIn(line, screen.getvalue())
        self.assertEqual([task["state"] for task in engine.tasks("money")], ["start", "done"])

    def test_every_kind_of_check_can_be_typed(self) -> None:
        form = read_form(START)
        for answers in (["1", "Amount", "Category"], ["2", "Date", "low"], ["3"], ["4", "Amount", "-5"], ["5"], ["6", "Paid", "choice", "Cash, Card"], ["7", "Category", "Games"], ["8", "Undo", "undo"], ["8", "Sort", "sort", "Date", "low"], ["8", "Only Food", "only", "Category", "Food"], ["9", "This month", "sum", "Amount", "month"], ["9", "Most", "top", "Amount", "Category", "all"], ["9", "Food", "count", "choice", "Category", "Food"], ["10", "Over", "total", "500"]):
            with self.typed(*answers), redirect_stdout(io.StringIO()):
                kind, about = terminal.pick_kind(KINDS)
            self.assertEqual(make_check(kind, form, **about)["kind"], list(KINDS)[int(answers[0]) - 1])


class TryFeatures(PageCase):
    def test_the_result_of_each_feature_is_told(self) -> None:
        picked = json.dumps({"kind": "order"}), json.dumps({"field": "Amount", "first": "highest"})
        by_amount = "FILE: script.js\n```javascript\nfunction showList() {\n  find('list').replaceChildren(...[...entries].sort((a, b) => b.amount - a.amount).map(makeRow));\n}\n```\nDone."
        engine = self.started(STEP, *PICKED, ADDS_NOTE, STEP, *picked, by_amount, STEP, *[json.dumps({"kind": kind}) for kind in ("delete", "keep", "delete")])
        engine.allow("money")
        self.assertEqual(add_feature(engine, "money", "A note", False)[:2], ("Passed", 0))
        self.assertEqual(add_feature(engine, "money", "The highest amount first", True)[:2], ("Passed", 0))
        self.assertEqual(add_feature(engine, "money", "Something else", False), ("No check found", 0, ""))
        by_date = by_amount.replace("b.amount - a.amount", "b.date.localeCompare(a.date)")
        words = json.dumps({"kind": "words"}), json.dumps({"words": "Hello", "when": "there are entries in the list"})
        hello = by_amount.replace("}\n```", "  say('Hello');\n}\n```")
        self.model.replies = [STEP, *words, by_date.replace("}\n```", "  say('Hello');\n}\n```"), hello]
        self.assertEqual(add_feature(engine, "money", "Say hello", False)[:2], ("Passed", 1))
        self.assertEqual([task["state"] for task in engine.tasks("money")], ["start", "done", "done", "done"])
