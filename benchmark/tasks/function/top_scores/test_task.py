import unittest
from scores import top_scores

class Test(unittest.TestCase):
    def test_best_per_player(self):
        s = [("Ana", 10), ("Bo", 30), ("Ana", 40), ("Cy", 20)]
        self.assertEqual(top_scores(s, 2), [("Ana", 40), ("Bo", 30)])
    def test_ties(self):
        s = [("Zed", 5), ("Amy", 5), ("Max", 9)]
        self.assertEqual(top_scores(s, 3), [("Max", 9), ("Amy", 5), ("Zed", 5)])
    def test_short_and_empty(self):
        self.assertEqual(top_scores([("A", 1)], 5), [("A", 1)])
        self.assertEqual(top_scores([], 3), [])
    def test_negative_scores(self):
        self.assertEqual(top_scores([("A", -5), ("A", -2)], 1), [("A", -2)])
    def test_not_mutated(self):
        s = [("B", 1), ("A", 2)]
        top_scores(s, 1)
        self.assertEqual(s, [("B", 1), ("A", 2)])
