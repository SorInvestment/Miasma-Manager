import unittest

from inventory import Item
from report import stock_report


class Practice(unittest.TestCase):
    def test_default_reorder_level(self):
        self.assertTrue(Item("lamp", 4).is_low())
        self.assertFalse(Item("lamp", 7).is_low())

    def test_custom_reorder_level(self):
        self.assertTrue(Item("lamp", 15, 20).is_low())

    def test_report(self):
        self.assertEqual(stock_report([Item("lamp", 2), Item("mug", 30)]), "lamp: 2 (LOW)\nmug: 30\nLow items: 1")

    def test_report_with_nothing_low(self):
        self.assertEqual(stock_report([Item("mug", 30)]), "mug: 30\nLow items: 0")

    def test_report_without_items(self):
        self.assertEqual([stock_report([]), stock_report([Item("lamp", 1)])], ["Low items: 0", "lamp: 1 (LOW)\nLow items: 1"])
