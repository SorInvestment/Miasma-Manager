import unittest
from duration import format_duration

class Test(unittest.TestCase):
    def test_examples(self):
        for n, want in [(45, "45s"), (125, "2m 05s"), (3723, "1h 02m 03s"), (0, "0s")]:
            self.assertEqual(format_duration(n), want)
    def test_edges(self):
        for n, want in [(5, "5s"), (60, "1m 00s"), (3600, "1h 00m 00s"), (3605, "1h 00m 05s"), (36000, "10h 00m 00s")]:
            self.assertEqual(format_duration(n), want)
    def test_negative(self):
        with self.assertRaises(ValueError):
            format_duration(-1)
