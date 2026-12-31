import subprocess
import sys
import unittest

def run(*args, text=""):
    return subprocess.run([sys.executable, *args], input=text, capture_output=True, text=True, timeout=5)

class Test(unittest.TestCase):
    def check(self, rows, want):
        with open("spending.csv", "w") as f:
            f.write("date,category,amount\n" + "".join(row + "\n" for row in rows))
        self.assertEqual(run("expenses.py", "spending.csv").stdout.split("\n"), want + [""])
    def test_example(self):
        self.check(["2026-01-03,food,12.50", "2026-01-04,bus,3.00", "2026-01-05,food,7.25"], ["food: 19.75", "bus: 3.00", "TOTAL: 22.75"])
    def test_bad_rows(self):
        self.check(["2026-01-03,fun,oops", "2026-01-04,bus,3", "2026-01-05,food,"], ["bus: 3.00", "TOTAL: 3.00"])
    def test_quoted_comma(self):
        self.check(['2026-01-03,"books, used",5', "2026-01-04,bus,9"], ["bus: 9.00", "books, used: 5.00", "TOTAL: 14.00"])
    def test_empty(self):
        self.check([], ["TOTAL: 0.00"])
