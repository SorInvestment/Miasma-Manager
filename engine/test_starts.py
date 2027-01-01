"""Tests for the starting points: every one works, its checks catch planted mistakes, and every kind of check can pass and fail."""
import random
import re
import unittest

from .features import describe_feature, make_check, payments_check, read_form, run_features, use_for
from .kinds import MORE, dollars, make_payments, month_sums, monthly_payment, write_file
from .page import find_browsers
from .project import Refused
from .starts import STARTS, TERMINAL, suggest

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
            self.assertEqual(set(re.findall(r"https?://[^\s\"'<]+", "".join(files.values()))) - {"http://www.w3.org/2000/svg"}, set(), name)  # That one is only a name.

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

    def test_planted_mistakes_in_the_game(self) -> None:
        self.planted("game", [
            ("keys left", ("if (keys.w) movePaddle(left, -6)", "if (keys.w) movePaddle(right, -6)")), ("keys right", ("Math.max(0, Math.min(HEIGHT - PADDLE, paddle.y + down))", "paddle.y + down")),
            ("bounce", ("if (touches(right)) hit(-1);", "if (touches(right)) hit(1);")), ("stop", ("function stop() {\n  running = false;", "function stop() {\n  say('Stopped');")),
            ("restart", ("Object.assign(left, { y: 160, score: 0 });", "Object.assign(left, { score: 0 });")),
        ])

    def test_payments_from_before_have_to_survive(self) -> None:
        check = payments_check(FILES["bank"])
        self.assertEqual(caught(FILES["bank"], [check]), {})
        self.assertIn("payments", caught(without("bank", ("localStorage.getItem('payments')", "localStorage.getItem('all')")), [check]))


if __name__ == "__main__":
    unittest.main()
