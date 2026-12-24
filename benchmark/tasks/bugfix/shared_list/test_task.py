import unittest
from shopping import add_item

class Test(unittest.TestCase):
    def test_new_lists_are_separate(self):
        self.assertEqual(add_item("milk"), ["milk"])
        self.assertEqual(add_item("eggs"), ["eggs"])
    def test_existing_list(self):
        mine = ["tea"]
        self.assertIs(add_item("jam", mine), mine)
        self.assertEqual(mine, ["tea", "jam"])
    def test_existing_empty_list(self):
        mine = []
        add_item("jam", mine)
        self.assertEqual(mine, ["jam"])
