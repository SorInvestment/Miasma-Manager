import unittest
from search import find

class CountingList(list):
    reads = 0
    def __getitem__(self, i):
        self.reads += 1
        return super().__getitem__(i)

class Test(unittest.TestCase):
    def test_every_position(self):
        for size in range(1, 9):
            items = [n * 2 for n in range(size)]
            for i, value in enumerate(items):
                self.assertEqual(find(items, value), i)
    def test_missing(self):
        for value in (-1, 3, 99):
            self.assertEqual(find([0, 2, 4, 6], value), -1)
        self.assertEqual(find([], 1), -1)
    def test_still_binary(self):
        items = CountingList(range(10000))
        self.assertEqual(find(items, 9876), 9876)
        self.assertLess(items.reads, 100)
