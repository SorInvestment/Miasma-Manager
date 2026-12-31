import subprocess
import sys
import unittest

def run(*args, text=""):
    return subprocess.run([sys.executable, *args], input=text, capture_output=True, text=True, timeout=5)

class Test(unittest.TestCase):
    def check(self, content, want):
        with open("story.txt", "w") as f:
            f.write(content)
        self.assertEqual(run("words.py", "story.txt").stdout.split("\n"), want + [""])
    def test_counts(self):
        self.check('The cat saw the dog. "The dog!" said a cat; the end.', ["the: 4", "cat: 2", "dog: 2"])
    def test_ties(self):
        self.check("pear apple fig\nkiwi", ["apple: 1", "fig: 1", "kiwi: 1"])
    def test_few_words(self):
        self.check("Hi, hi", ["hi: 2"])
    def test_missing(self):
        r = run("words.py", "nope.txt")
        self.assertEqual(r.returncode, 1)
        self.assertIn("File not found", r.stdout + r.stderr)
