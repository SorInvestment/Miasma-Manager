import unittest

from vowels import count_vowels


class Practice(unittest.TestCase):
    def test_lowercase(self):
        self.assertEqual(count_vowels("banana"), 3)

    def test_uppercase(self):
        self.assertEqual(count_vowels("IDEA"), 3)

    def test_y_is_not_a_vowel(self):
        self.assertEqual(count_vowels("yes"), 1)

    def test_empty_text(self):
        self.assertEqual([count_vowels(text) for text in ("", "sky")], [0, 0])
