"""The starting points: every one works, its checks catch planted mistakes, and every kind of check can pass and fail."""
import io
import json
import random
import re
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from . import __main__ as terminal
from .features import describe_feature, make_check, payments_check, read_form, run_features, stays_check, use_for
from .kinds import ALWAYS, MORE, NEEDS, NEVER, dollars, make_payments, month_sums, monthly_payment, write_file
from .page import find_browsers
from .pages import a_text, made_up, pick_more, untested
from .project import Refused
from .starts import STARTS, TERMINAL, suggest
from .test_engine import PLAN, EngineCase, FakeModel

FILES = {name: start.files for name, start in STARTS.items()}
# Written down before the rules for suggesting a start were tried on them.
IDEAS = [
    ("I want to see how much I spend on coffee each week.", "tracker"),
    ("An expense tracker for my vacation", "tracker"),
    ("Show me what happens with my money, from the CSV file that my bank gives me.", "bank"),
    ("Tell me how much I earn and pay each month, from my credit card statement.", "bank"),
    ("A website for my mother's bakery with the prices of her cakes", "website"),
    ("A page about my band with our next concerts and photos", "website"),
    ("My own portfolio to show my drawings", "website"),
    ("A Pong game for me and my brother", "game"),
    ("A game where a ball bounces and I have to catch it", "game"),
    ("A quiz about capital cities", TERMINAL),
]


def without(start: str, *changes: tuple[str, str]) -> dict[str, str]:
    """The files of a start after some changes, each of which has to fit exactly once."""
    files = dict(FILES[start])
    for old, new in changes:
        [name] = [name for name, code in files.items() if old in code]
        if files[name].count(old) != 1:
            raise AssertionError(f"{old!r} is there {files[name].count(old)} times")
        files[name] = files[name].replace(old, new)
    return files


def caught(files: dict[str, str], checks: list[dict]) -> dict[str, str]:
    return {check["kind"] + (f" {check['side']}" if "side" in check else ""): result["problem"] for check, result in zip(checks, run_features(files, checks)) if result["problem"]}


def own_checks(start: str) -> list[dict]:
    return [make_check(kind, [], **about) for kind, about in STARTS[start].checks]


class Suggesting(unittest.TestCase):
    def test_at_least_8_of_10_ideas_get_the_right_start(self) -> None:
        right = [suggest(idea) == start for idea, start in IDEAS]
        self.assertGreaterEqual(sum(right), 8)


class Numbers(unittest.TestCase):
    def test_a_loan(self) -> None:
        # Worked out by hand with the usual formula. Without interest, it is only divided.
        self.assertEqual(monthly_payment("10000", "6", "24"), "443.21")
        self.assertEqual(monthly_payment("200000", "4.5", "360"), "1013.37")
        self.assertEqual(monthly_payment("1200", "0", "12"), "100.00")

    def test_payments_add_up_to_what_a_page_has_to_show(self) -> None:
        payments = [{"date": "2026-01-02", "text": "Salary", "cents": 200010}, {"date": "2026-01-03", "text": "Hotel", "cents": -90020}, {"date": "2026-02-01", "text": "Train", "cents": -5}]
        self.assertEqual(month_sums(payments), {"2026-01": (200010, 90020), "2026-02": (0, 5)})
        self.assertEqual((dollars(200010), dollars(-5)), ("$2,000.10", "-$0.05"))

    def test_the_three_layouts(self) -> None:
        payments = [{"date": "2026-01-02", "text": "Salary", "cents": 200010}, {"date": "2026-01-03", "text": "Hotel", "cents": -90020}]
        self.assertEqual(write_file(payments, 0), "Date,Description,Amount\n01/02/2026,Salary,2000.10\n01/03/2026,Hotel,-900.20\n")
        self.assertEqual(write_file(payments, 1), "Transaction Date,Description,Debit,Credit\n2026-01-02,Salary,,2000.10\n2026-01-03,Hotel,900.20,\n")
        self.assertIn('\r\n\r\nDate,Description,Amount,Running Bal.\r\n01/02/2026,"Salary, Main Street","2,000.10"', write_file(payments, 2))

    def test_no_two_numbers_of_a_file_are_the_same(self) -> None:
        for seed in range(200):
            payments = make_payments(random.Random(seed))
            shown = [abs(one["cents"]) for one in payments] + [abs(cents) for came, went in month_sums(payments).values() for cents in (came - went, went)]
            self.assertEqual(len(set(shown)), len(shown), seed)


class InWords(unittest.TestCase):
    ABOUT = {
        "group": {"group": "Food", "word": "Market"}, "over": {"words": "Too much", "limit": "900"}, "loan": {"amount": "Loan", "rate": "Interest", "months": "Months"}, "find": {"into": "Search"},
        "sorted": {"first": "money that went out"}, "bars": {"of": "what went out"}, "file words": {"words": "6 payments"}, "section": {"item": "Team", "texts": "Ada, Lin"},
        "pairs": {"pairs": "Haircut: $30, Beard: $1,500"}, "gallery": {"names": ["A cat", "A dog"]}, "opens": {"button": "More", "words": "Secret"}, "says": {"words": "Open today"},
        "keys": {"side": "left"}, "alone": {"part": "right paddle"}, "part": {"part": "wall"}, "later": {"words": "Left wins"},
    }

    def test_every_kind_is_a_plain_sentence(self) -> None:
        for kind in MORE:
            with self.subTest(kind):
                check = make_check(kind, [], **self.ABOUT.get(kind, {}))
                self.assertRegex(describe_feature(check), r"^[A-Z].+\.$")
                self.assertTrue(use_for(check)["steps"])
                self.assertEqual(use_for(check), use_for(check))  # The same check has to ask for the same thing in every try.

    def test_what_is_asked_for_has_to_be_there(self) -> None:
        for kind, about, why in [
            ("group", {"group": "Food", "word": " "}, "Answer this first"), ("over", {"words": "Much", "limit": "a lot"}, "above zero"), ("bars", {"of": "everything"}, "Choose one of these"),
            ("pairs", {"pairs": "Haircut 30"}, "with a colon"), ("section", {"item": "Team", "texts": " , "}, "Answer this first"),
            ("opens", {"button": "Do you take cards?", "words": "Do you take cards"}, "not what is on the button"),
        ]:
            with self.subTest(kind), self.assertRaisesRegex(Refused, why):
                make_check(kind, [], **about)

    def test_lists_can_be_typed_with_commas(self) -> None:
        self.assertEqual(make_check("pairs", [], pairs="Haircut: $30, Wedding: $1,500")["pairs"], ["Haircut: $30", "Wedding: $1,500"])


@unittest.skipUnless(find_browsers(), "This needs Edge, Chrome, or Chromium.")
class RealPages(unittest.TestCase):
    def test_every_start_passes_its_own_checks(self) -> None:
        for name in ("bank", "website", "game"):
            with self.subTest(name):
                checks = own_checks(name)
                self.assertEqual(caught(FILES[name], [*checks, *STARTS[name].always(FILES[name], checks)]), {})

    def test_every_function_is_short(self) -> None:
        for name, files in FILES.items():
            for code in re.findall(r"^(?:async )?function .*?^}", files["script.js"], re.MULTILINE | re.DOTALL):
                self.assertLessEqual(code.count("\n") + 1, 30, f"{name}: {code.splitlines()[0]}")

    def test_no_start_needs_the_internet(self) -> None:
        for name, files in FILES.items():
            self.assertNotRegex("".join(files.values()), r"https?://(?!www\.w3\.org/2000/svg)", name)  # That one is only a name.

    def planted(self, start: str, mistakes: list[tuple[str, tuple[str, str]]]) -> None:
        checks = own_checks(start)
        for kind, change in mistakes:
            with self.subTest(change[1]):
                self.assertIn(kind, caught(without(start, change), checks))

    def test_planted_mistakes_in_the_bank_page(self) -> None:
        self.planted("bank", [
            ("months", ("Math.round(Number(number) * 100)", "Math.floor(Number(number)) * 100")),  # It loses the cents.
            ("months", ("-total(some.filter((payment) => payment.cents < 0))", "-total(payments.filter((payment) => payment.cents < 0))")),  # What went out is the same in each month.
            ("layouts", ("Math.abs(came ?? 0) - Math.abs(went ?? 0)", "Math.abs(went ?? 0) - Math.abs(came ?? 0)")),  # Money out and money in are mixed up.
            ("odd", ("return date && amount !== null ? { date, text", "return { date: date ?? '2026-01-01', text")),  # Every line counts.
            ("unreadable", ("if (!read) return say(\"I can't read this file. It needs columns for the date, the description, and the amount.\");", "if (!read) return;")),  # It says nothing.
        ])

    def test_planted_mistakes_in_the_website(self) -> None:
        self.planted("website", [
            ("menu", ('<section id="offer">', '<section id="offers">')), ("menu", ('<section id="contact">', '<section id="contact" hidden>')),
            ("phone", ("max-width: 20rem; height: auto", "width: 40rem; height: auto")), ("described", ('alt="A picture of my place"', 'alt=""')), ("described", ('<img alt="A picture', '<img src="place.jpg" alt="A picture')),
        ])

    def test_the_end_of_a_game_and_a_wall_have_to_do_something(self) -> None:
        """On the target laptop, two wrong pages were marked as done: one only said who won, and one only drew a wall."""
        won = "function point(player) {\n  player.score += 1;\n  if (player.score === 3) return win();\n  serve();\n}\n\nfunction win() {\n  stop();\n  say('Somebody won');\n}"
        over = without("game", ("function point(player) {\n  player.score += 1;\n  serve();\n}", won))
        later = make_check("later", [], words="Somebody won", then="it stops")
        self.assertEqual(caught(over, [later]), {})
        self.assertIn("must not move", caught(over | {"script.js": over["script.js"].replace("  stop();\n", "  serve();\n")}, [later])["later"])
        drawn = ("  box('ball', ball.x", "  box('wall', 150, 100, 10, 200, 'red');\n  box('ball', ball.x")
        wall = make_check("part", [], part="wall", ball="it bounces off")
        self.assertEqual(caught(without("game", drawn), [make_check("part", [], part="wall")]), {})
        self.assertIn("never hits", caught(without("game", drawn), [wall])["part"])
        bounce = "  if (ball.x < 160 && ball.x + BALL > 150 && ball.y < 300 && ball.y + BALL > 100) hit(ball.right > 0 ? -1 : 1);\n"
        self.assertEqual(caught(without("game", drawn, ("  if (touches(left)) hit(1);\n", "  if (touches(left)) hit(1);\n" + bounce)), [wall]), {})

    def test_prices_can_stand_in_one_sentence(self) -> None:
        check = make_check("pairs", [], pairs="Haircut: $30, Beard: $15, Coloring: $80")
        for right, page in (
            (True, "<p>Haircut at $30, Beard at $15, Coloring at $80.</p>"), (False, "<p>Haircut at $15, Beard at $30, Coloring at $80.</p>"), (False, "<p>Haircut at $80, Beard at $30, Coloring at $15.</p>"),
            (True, "<p>$30 for a haircut, $15 for a beard, and $80 for coloring</p>"), (False, "<p>$15 for a haircut, $30 for a beard, and $80 for coloring</p>"),
            (True, "<dl><dt>Haircut</dt><dd>$30</dd><dt>Beard</dt><dd>$15</dd><dt>Coloring</dt><dd>$80</dd></dl>"), (False, "<p>Haircut, Beard, Coloring: $30, $15, $80</p>"),
            (True, "<ul><li>Coloring $80</li><li>Beard $15</li><li>Haircut $30</li></ul>"), (False, "<ul><li>Coloring $30</li><li>Beard $15</li><li>Haircut $80</li></ul>"),
        ):
            with self.subTest(page):
                self.assertEqual(not caught(without("website", ("<p>Welcome! Here you can say who you are and what you do.</p>", page)), [check]), right)

    def test_planted_mistakes_in_the_game(self) -> None:
        self.planted("game", [
            ("keys left", ("if (keys.w) movePaddle(left, -6)", "if (keys.w) movePaddle(right, -6)")), ("keys right", ("Math.max(0, Math.min(HEIGHT - PADDLE, paddle.y + down))", "paddle.y + down")),
            ("bounce", ("if (touches(right)) hit(-1);", "if (touches(right)) hit(1);")), ("stop", ("function stop() {\n  running = false;", "function stop() {\n  say('Stopped');")),
            ("restart", ("Object.assign(left, { y: 160, score: 0 });", "Object.assign(left, { score: 0 });")),
        ])

    def test_every_kind_notices_when_the_feature_is_missing(self) -> None:
        for name, start in STARTS.items():
            there = [kind for kind, _ in start.checks]
            checks = [make_check(kind, [], **InWords.ABOUT.get(kind, {})) for kind in start.more if kind not in there]
            self.assertEqual(list(caught(FILES[name], checks)), [check["kind"] for check in checks], name)

    def test_what_was_there_has_to_stay(self) -> None:
        for start, old, new, gone in (
            ("website", '<img alt="A picture of my place">', '<img alt="Me at work"><img alt="My dog">', 'the picture "A picture of my place"'),
            ("website", '<a href="#offer">What I offer</a>', '<a href="#offer">Prices</a>', 'the menu item "What I offer"'),
            ("game", 'id="stop"', 'id="stop" hidden', 'the button "Stop"'),
        ):
            files = FILES[start] | {"index.html": FILES[start]["index.html"].replace(old, new)}
            self.assertNotEqual(files, FILES[start])
            self.assertIn(f"the page had {gone}. It is gone now", caught(files, [stays_check(FILES[start])])["stays"])
        longer = FILES["website"] | {"index.html": FILES["website"]["index.html"].replace("My website", "The bakery").replace("<h2>About</h2>", "<h2>About me</h2>")}
        self.assertEqual(caught(longer, [stays_check(FILES["website"])]), {})
        always = {start: [[check["kind"] for check in STARTS[start].always(files, [], replaces)] for replaces in (False, True)] for start, files in FILES.items() if start != "tracker"}
        self.assertEqual(always, {"bank": [["payments", "stays"], ["payments"]], "website": [["stays"], []], "game": [["stays"], []]})

    def test_payments_from_before_have_to_survive(self) -> None:
        check = payments_check(FILES["bank"])
        self.assertEqual(caught(FILES["bank"], [check]), {})
        self.assertIn("payments", caught(without("bank", ("localStorage.getItem('payments')", "localStorage.getItem('all')")), [check]))


TOO_MUCH = """FILE: script.js
```javascript
function showMonths() {
  const months = [...new Set(payments.map((payment) => payment.date.slice(0, 7)))].sort();
  find('months').replaceChildren(...months.map((month) => {
    const some = payments.filter((payment) => payment.date.startsWith(month));
    const came = total(some.filter((payment) => payment.cents > 0)), went = -total(some.filter((payment) => payment.cents < 0));
    return makeLine(month, `In: ${dollars(came)}`, `Out: ${dollars(went)}`, `Left: ${dollars(came - went)}`, went > 90000 ? 'Too much' : '');
  }));
}
```
I changed `showMonths`."""
ALONE = """FILE: script.js
```javascript
function movePaddles() {
  if (keys.w) movePaddle(left, -6);
  if (keys.s) movePaddle(left, 6);
  movePaddle(right, Math.max(-4, Math.min(4, ball.y - right.y - 34)));
}
```
I changed `movePaddles`."""


@unittest.skipUnless(find_browsers(), "This needs Edge, Chrome, or Chromium.")
class Building(EngineCase):
    def working(self, idea: str, goal: str, *replies: str):
        """A project that starts from what the idea suggests, with one approved step and permission."""
        step = json.dumps({"steps": [{"title": "One thing", "kind": "change", "goal": goal}]})
        engine = self.open(PLAN, step, *replies)
        engine.drafts = 1
        engine.start_project("Mine")
        engine.brainstorm("mine", idea)
        engine.approve_plan("mine")
        steps, problems = engine.draft("mine")
        self.assertEqual(problems, [])
        engine.approve_steps("mine", steps)
        engine.allow("mine")
        return engine

    def test_what_a_wish_says_goes_into_the_check(self) -> None:
        for start, wish, kind, answers, expected in (
            ("game", "The first player with 3 points wins. Then the game stops, and the page shows 'Left wins'.", "later", {"words": "x"}, {"words": "Left wins", "then": "it stops"}),
            ("game", "After a minute, the page shows 'Hurry up'.", "later", {"words": "x"}, {"words": "Hurry up"}),
            ("game", "The game draws a part called wall. The ball bounces off it.", "part", {"part": "wall"}, {"part": "wall", "ball": "it bounces off"}),
            ("website", "A button that says 'Do you take cards?' shows the answer 'Yes, all of them' after a click.", "opens", {"button": "Do you take cards?", "words": "x"}, {"button": "Do you take cards?", "words": "Yes, all of them"}),
        ):
            model = FakeModel(json.dumps({"kind": kind}), json.dumps(answers))
            self.assertEqual(pick_more(model.ask, STARTS[start], wish, 1, []), (kind, expected))

    def test_an_ordinary_word_is_no_text_to_look_for(self) -> None:
        for words, wish, right in (
            ("paddle", "The left paddle moves with the mouse.", False), ("most", "Show the day on which I spent the most.", False), ("who won", "The page shows who won.", False),
            ("seconds", "The page shows how long the game has been going, in seconds.", False), ("The page", "The page shows the time.", False),
            ("Game over", "With 10 points, it shows Game over.", True), ("open daily", "it should say open daily", True), ("i won", "It says: i won", True),
            ("Time is up!", "After a minute, 'Time is up!' stands on the page.", True), ("Ana", "The names stand next to the score, such as Ana 0 : 0 Ben.", True),
        ):
            self.assertEqual(a_text(words, wish), right, wish)

    def test_nothing_in_a_check_is_made_up(self) -> None:
        for wish, kind, about, wrong in (
            ("The page shows what I charge: Logo $1,150, Poster $40.", "pairs", {"pairs": ["Logo: $1,150", "Poster: $40"]}, False),
            ("The page shows the word Sport and how much went out for payments with Gym in them.", "group", {"word": "Gym", "group": "Sport"}, False),
            ("The page shows the word Sport and how much went out for payments with Gym in them.", "group", {"word": "Rent", "group": "Sport"}, True),
            ("When more than $500 went out in a month, it says Careful.", "over", {"words": "Careful", "limit": "900"}, True),
            ("The key P pauses the game.", "part", {"part": "pause button"}, True),
            ("A button called Empty it removes all payments.", "file words", {"words": "Empty it"}, True),
            ("The page says: Closed until May 4.", "says", {"words": "Closed until May 4"}, False),
        ):
            self.assertEqual(made_up(make_check(kind, [], **about), wish), wrong, wish)
        for wish, words, limit, wrong in (
            ("The page shows Over budget while everything is above 500.", "Over budget", "500", False), ("The page shows Over budget while everything is above 500.", "Over budget", "900", True),
            ("It shows how many are late, such as Late: 2", "Late: 1", "", False), ("It shows how many are late, such as Late: 2", "Open: 1", "", True),
        ):
            self.assertEqual(made_up({"kind": "words", "words": words, "limit": limit}, wish), wrong, words)

    def test_answers_that_the_wish_does_not_have_are_left_out(self) -> None:
        for start, wish, kind, answers, expected in (
            ("website", "The page shows two prices: Logo $150 and Poster $40.", "pairs", {"pairs": ["Haircut: $30", "Logo: $150", "Poster: $40"]}, {"pairs": ["Logo: $150", "Poster: $40"]}),
            ("bank", "A button called Sort puts the payment that cost the most at the top.", "sorted", {"first": "money that came in", "button": "Sort"}, {"first": "money that went out", "button": "Sort"}),
            ("game", "The game draws a part called wall.", "part", {"part": "wall part"}, {"part": "wall"}),
        ):
            model = FakeModel(json.dumps({"kind": kind}), json.dumps(answers))
            self.assertEqual(pick_more(model.ask, STARTS[start], wish, 1, []), (kind, expected))

    def test_a_kind_is_offered_only_if_the_wish_is_about_it(self) -> None:
        for start, wish, kind, offered in (
            ("game", "It beeps when a player gets a point.", "sound", False), ("game", "It beeps when the ball hits a paddle.", "sound", True),
            ("bank", "A month says In the red if more went out than came in.", "bars", False), ("bank", "A chart shows what went out in each month.", "bars", True),
            ("bank", "The page shows the shop that cost the most.", "group", False), ("bank", "Payments with Gym in them belong to Sport.", "group", True),
            ("bank", "The list above the chart is gray.", "over", False), ("bank", "It warns me above $300 in a month.", "over", True),
            ("website", "The contact part shows when I am there.", "opens", False), ("website", "A click on Hours shows when I am there.", "opens", True),
            ("game", "With 7 points, the page shows the words Match point.", "part", False), ("game", "There is a wall in the middle.", "part", True),
        ):
            model = FakeModel(json.dumps({"kind": {"bank": "group", "website": "opens", "game": "part"}[start]}), "{}")
            pick_more(model.ask, STARTS[start], wish, 1, [])
            self.assertEqual(f"\n{kind}: " in model.asked[0]["messages"][0]["content"], offered, wish)
            self.assertNotIn("such as", model.asked[1]["messages"][-1]["content"])  # A small model answers with the example.
        self.assertLessEqual(NEVER.keys(), MORE.keys())
        self.assertEqual(MORE.keys() - NEEDS.keys(), ALWAYS)

    def test_it_says_what_no_check_looks_at(self) -> None:
        for wish, kind, about, left in (
            ("After 45 seconds, the page shows Half time.", "later", {"words": "Half time"}, ["After 45 seconds"]),
            ("When more than $1,500 went out in a month, it says Too much.", "over", {"words": "Too much", "limit": "1500"}, []),
            ("The page says: Closed until May 4.", "says", {"words": "Closed until May 4"}, []),
            ("The page shows 3 prices: Logo $150, Poster $40, and Flyer $15.", "pairs", {"pairs": ["Logo: $150", "Poster: $40"]}, ["3", "$15"]),
            ("The page shows 2 prices: Logo $150 and Poster $40.", "pairs", {"pairs": ["Logo: $150", "Poster: $40"]}, []),
            ("It gets faster, and after 20 points, it stops.", "faster", {}, ["20 points"]),
        ):
            self.assertEqual(untested(wish, [make_check(kind, [], **about)]), left, wish)
        self.assertEqual(untested("The page shows Late if 2 tasks are late.", []), ["2"])

    def test_a_button_is_asked_for_only_if_there_is_one(self) -> None:
        answers = {"amount": "Loan", "rate": "Rate", "months": "Months"}
        for wish, button in (("It works out a loan from Loan, Rate, and Months, after a click on a button that says Go.", {"button": "Go"}), ("It works out a loan from Loan, Rate, and Months.", {})):
            model = FakeModel('{"kind": "loan"}', json.dumps(answers | button))
            self.assertEqual(pick_more(model.ask, STARTS["bank"], wish, 1, []), ("loan", answers | button))
            question = model.asked[1]["messages"][-1]["content"]
            self.assertEqual(("Which button" in question, "Leave this empty" in question), (bool(button), False))

    def test_a_bank_file_from_idea_to_a_finished_step(self) -> None:
        picked = json.dumps({"kind": "over"}), json.dumps({"words": "too much", "limit": 0})  # A small model answers a limit of 0, or even only a bracket.
        engine = self.working("Show me what is in the CSV file from my bank.", "When more than $900 went out in a month, it says 'Too much'.", *picked, TOO_MUCH)
        self.assertEqual(engine.start("mine"), "bank")
        asked = [one["messages"] for one in self.model.asked]
        self.assertIn(STARTS["bank"].already[0], asked[0][0]["content"])
        self.assertIn("limit: Above how many dollars", asked[3][-1]["content"])
        task = engine.work("mine")
        self.assertEqual(task["state"], "needs you", task["report"]["problems"])
        self.assertEqual({key: task["checks"][0][key] for key in ("words", "limit")}, {"words": "Too much", "limit": "900"})
        self.assertEqual([row["name"] for row in task["report"]["checks"][-2:]], [describe_feature({"kind": kind}) for kind in ("payments", "stays")])
        engine.accept(task["id"])
        self.assertEqual(engine.projects()[0]["done"], 1)

    def test_a_finished_step_says_what_to_try(self) -> None:
        says = 'FILE: script.js\n```javascript\nconst note = document.createElement("p");\nnote.textContent = "We are closed";\ndocument.querySelector("main").append(note);\n```\nDone.'
        engine = self.working("A website for my shop", "When it is Monday, the page says 'We are closed'.", '{"kind": "says"}', '{"words": "We are closed"}', says)
        task = engine.work("mine")
        self.assertEqual((task["state"], task["report"]["untested"]), ("needs you", ["When it is Monday"]))
        self.assertIn("none of them looked at this: When it is Monday. Try it yourself.", " ".join(row["text"] for row in engine.history("mine")))

    def test_a_computer_player_replaces_the_keys(self) -> None:
        picked = json.dumps({"kind": "alone"}), json.dumps({"part": "right paddle"})
        engine = self.working("A Pong game", "The computer plays the right paddle.", *picked, ALONE)
        self.assertEqual(engine.code("mine").files(), FILES["game"])
        task = engine.work("mine")
        self.assertTrue(task["report"]["asks"])
        self.assertEqual([row["name"] for row in task["report"]["checks"] if row["problem"]], ["Hold the up and down arrows. The right paddle must move up and down, and stay on the field."])
        engine.replace(task["id"])
        self.assertEqual(engine.task(task["id"])["state"], "needs you")

    def test_the_player_can_choose_any_start(self) -> None:
        engine = self.open(PLAN, *[PLAN] * 5)
        engine.start_project("Mine")
        engine.brainstorm("mine", "Something for my friends")
        self.assertEqual(engine.start("mine"), TERMINAL)
        for name in (*STARTS, TERMINAL):
            engine.switch("mine", name)
            self.assertEqual(engine.start("mine"), name)
        with self.assertRaisesRegex(Refused, "no such starting point"):
            engine.switch("mine", "rocket")

    def test_every_start_says_how_well_changes_work(self) -> None:
        engine = self.open(*[PLAN] * 5)
        engine.start_project("Mine")
        engine.brainstorm("mine", "Something for my friends")
        with patch("builtins.input", side_effect=[*(f"switch {name}" for name in STARTS), "yes"]), redirect_stdout(io.StringIO()) as shown:
            terminal.plan(engine, "mine")
        for start, text in zip(STARTS.values(), shown.getvalue().split("It starts from ")[1:], strict=True):
            self.assertIn(f"Before you start: {start.careful}", text)
            self.assertRegex(start.careful, "^In our tests, ")


if __name__ == "__main__":
    unittest.main()
