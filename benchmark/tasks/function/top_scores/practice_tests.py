import unittest

from scores import top_scores


class Practice(unittest.TestCase):
    def test_highest_first(self):
        self.assertEqual(top_scores([("Kim", 3), ("Lee", 8), ("Pat", 5)], 2), [("Lee", 8), ("Pat", 5)])

    def test_player_appears_once(self):
        self.assertEqual(top_scores([("Kim", 7), ("Kim", 2)], 5), [("Kim", 7)])

    def test_equal_scores_are_alphabetical(self):
        self.assertEqual(top_scores([("Sue", 4), ("Dan", 4)], 1), [("Dan", 4)])

    def test_original_list_is_unchanged(self):
        scores = [("Pat", 1), ("Kim", 6)]
        top_scores(scores, 2)
        self.assertEqual(scores, [("Pat", 1), ("Kim", 6)])

    def test_scores_below_zero(self):
        self.assertEqual(top_scores([("Kim", -9), ("Kim", -4), ("Lee", -6)], 2), [("Kim", -4), ("Lee", -6)])

    def test_no_scores(self):
        self.assertEqual(top_scores([], 2), [])
