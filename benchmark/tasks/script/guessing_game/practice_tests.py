import subprocess
import sys
import unittest


def run(*args, text=""):
    result = subprocess.run([sys.executable, *args], input=text, capture_output=True, text=True, timeout=5)
    sys.stderr.write(result.stderr)
    return result


def save(name, content):
    with open(name, "w") as f:
        f.write(content)


class Practice(unittest.TestCase):
    def test_low_then_high(self):
        self.assertEqual(run("guess.py", "20", text="5\n30\n20\n").stdout, "Too low\nToo high\nCorrect! Guesses: 3\n")

    def test_words_do_not_count(self):
        self.assertEqual(run("guess.py", "20", text="dog\n20\n").stdout, "Not a number\nCorrect! Guesses: 1\n")

    def test_two_wrong_inputs_in_a_row(self):
        self.assertEqual(run("guess.py", "20", text="dog\ncat\n20\n").stdout, "Not a number\nNot a number\nCorrect! Guesses: 1\n")
