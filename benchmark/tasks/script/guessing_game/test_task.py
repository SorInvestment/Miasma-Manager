import subprocess
import sys
import unittest

def run(*args, text=""):
    return subprocess.run([sys.executable, *args], input=text, capture_output=True, text=True, timeout=5)

class Test(unittest.TestCase):
    def play(self, secret, *guesses):
        return run("guess.py", secret, text="\n".join(guesses) + "\n").stdout.split("\n")[:-1]
    def test_game(self):
        self.assertEqual(self.play("42", "10", "90", "42"), ["Too low", "Too high", "Correct! Guesses: 3"])
    def test_first_try(self):
        self.assertEqual(self.play("7", "7", "8"), ["Correct! Guesses: 1"])
    def test_bad_input(self):
        self.assertEqual(self.play("5", "cat", "", "3", "5"), ["Not a number", "Not a number", "Too low", "Correct! Guesses: 2"])
