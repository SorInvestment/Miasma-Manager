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
    def test_counts_and_punctuation(self):
        save("story.txt", "Red fish, blue fish! Red FISH; one blue fish?")
        self.assertEqual(run("words.py", "story.txt").stdout, "fish: 4\nblue: 2\nred: 2\n")

    def test_equal_counts_are_alphabetical(self):
        save("story.txt", "moon star comet asteroid")
        self.assertEqual(run("words.py", "story.txt").stdout, "asteroid: 1\ncomet: 1\nmoon: 1\n")

    def test_missing_file(self):
        result = run("words.py", "missing.txt")
        self.assertIn("File not found", result.stdout + result.stderr)
        self.assertEqual(result.returncode, 1)
