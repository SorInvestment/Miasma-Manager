import unittest

from weather import summarize


class Practice(unittest.TestCase):
    def test_summer(self):
        self.assertEqual(summarize([70, 80]), {"high": 80, "low": 70, "average": 75.0})

    def test_winter(self):
        self.assertEqual(summarize([-4, -6]), {"high": -4, "low": -6, "average": -5.0})

    def test_empty_list(self):
        self.assertIsNone(summarize([]))
