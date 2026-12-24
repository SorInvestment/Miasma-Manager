import subprocess
import sys
import unittest

def run(*args, text=""):
    return subprocess.run([sys.executable, *args], input=text, capture_output=True, text=True, timeout=5)

class Test(unittest.TestCase):
    def test_example(self):
        self.assertEqual(run("tip.py", "50", "20", "4").stdout.split("\n")[:3], ["Tip: $10.00", "Total: $60.00", "Each: $15.00"])
    def test_decimals(self):
        self.assertEqual(run("tip.py", "19.99", "15", "3").stdout.split("\n")[:3], ["Tip: $3.00", "Total: $22.99", "Each: $7.66"])
    def test_errors(self):
        for args in ([], ["50"], ["50", "20", "0"]):
            r = run("tip.py", *args)
            self.assertEqual(r.returncode, 1)
            self.assertTrue((r.stdout + r.stderr).startswith("Error:"))
