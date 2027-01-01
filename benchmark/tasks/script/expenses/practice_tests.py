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
    def test_totals(self):
        save("spending.csv", "date,category,amount\n2026-02-01,rent,500\n2026-02-02,fun,20.50\n2026-02-03,fun,9.50\n")
        self.assertEqual(run("expenses.py", "spending.csv").stdout, "rent: 500.00\nfun: 30.00\nTOTAL: 530.00\n")

    def test_skips_bad_amounts(self):
        save("spending.csv", "date,category,amount\n2026-02-01,rent,unknown\n2026-02-02,fun,20\n")
        self.assertEqual(run("expenses.py", "spending.csv").stdout, "fun: 20.00\nTOTAL: 20.00\n")

    def test_comma_inside_quotes(self):
        save("spending.csv", 'date,category,amount\n2026-02-01,"snacks, drinks",6\n')
        self.assertEqual(run("expenses.py", "spending.csv").stdout, "snacks, drinks: 6.00\nTOTAL: 6.00\n")

    def test_no_rows(self):
        save("spending.csv", "date,category,amount\n")
        self.assertEqual(run("expenses.py", "spending.csv").stdout, "TOTAL: 0.00\n")
