import unittest

from shopping import add_item


class Practice(unittest.TestCase):
    def test_second_list_starts_empty(self):
        add_item("bread")
        self.assertEqual(add_item("apples"), ["apples"])

    def test_adds_to_my_list(self):
        mine = ["rice"]
        add_item("beans", mine)
        self.assertEqual(mine, ["rice", "beans"])
