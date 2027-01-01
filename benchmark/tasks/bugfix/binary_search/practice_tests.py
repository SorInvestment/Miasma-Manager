import unittest

from search import find


class Practice(unittest.TestCase):
    def test_first_item(self):
        self.assertEqual(find([1, 5, 9], 1), 0)

    def test_middle_item(self):
        self.assertEqual(find([1, 5, 9], 5), 1)

    def test_last_item(self):
        self.assertEqual(find([1, 5, 9], 9), 2)

    def test_missing_item(self):
        self.assertEqual(find([1, 5, 9], 6), -1)

    def test_empty_list(self):
        self.assertEqual(find([], 5), -1)
