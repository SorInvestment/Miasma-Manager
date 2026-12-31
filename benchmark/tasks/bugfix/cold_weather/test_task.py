import unittest
from weather import summarize

class Test(unittest.TestCase):
    def test_cold(self):
        self.assertEqual(summarize([-10, -3, -8]), {"high": -3, "low": -10, "average": -7.0})
    def test_warm(self):
        self.assertEqual(summarize([20, 30]), {"high": 30, "low": 20, "average": 25.0})
    def test_very_hot(self):
        self.assertEqual(summarize([150, 120]), {"high": 150, "low": 120, "average": 135.0})
    def test_empty(self):
        self.assertIsNone(summarize([]))
