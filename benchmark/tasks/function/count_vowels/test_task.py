import unittest
from vowels import count_vowels

class Test(unittest.TestCase):
    def test_mixed_case(self):
        self.assertEqual(count_vowels("Apple Orange"), 5)
    def test_none(self):
        self.assertEqual(count_vowels("Why try rhythm?"), 0)
    def test_empty(self):
        self.assertEqual(count_vowels(""), 0)
