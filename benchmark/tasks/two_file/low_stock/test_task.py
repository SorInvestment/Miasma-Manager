import unittest
from inventory import Item
from report import stock_report

class Test(unittest.TestCase):
    def test_is_low(self):
        self.assertIs(Item("pen", 5).is_low(), True)
        self.assertIs(Item("pen", 6).is_low(), False)
        self.assertIs(Item("pen", 6, 10).is_low(), True)
        self.assertIs(Item("pen", 1, reorder_at=0).is_low(), False)
    def test_report(self):
        items = [Item("pen", 3), Item("cup", 20), Item("hat", 9, 9)]
        self.assertEqual(stock_report(items), "pen: 3 (LOW)\ncup: 20\nhat: 9 (LOW)\nLow items: 2")
    def test_none_low(self):
        self.assertEqual(stock_report([Item("cup", 20)]), "cup: 20\nLow items: 0")
    def test_empty(self):
        self.assertEqual(stock_report([]), "Low items: 0")
