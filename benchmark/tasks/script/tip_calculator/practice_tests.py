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
    def test_bill(self):
        self.assertEqual(run("tip.py", "80", "25", "2").stdout, "Tip: $20.00\nTotal: $100.00\nEach: $50.00\n")

    def test_missing_arguments(self):
        result = run("tip.py", "80", "25")
        self.assertTrue((result.stdout + result.stderr).startswith("Error:"))
        self.assertEqual(result.returncode, 1)

    def test_no_people(self):
        result = run("tip.py", "80", "25", "0")
        self.assertTrue((result.stdout + result.stderr).startswith("Error:"))
        self.assertEqual(result.returncode, 1)
