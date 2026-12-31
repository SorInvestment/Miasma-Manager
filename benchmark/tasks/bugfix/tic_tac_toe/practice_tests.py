import unittest

from game import winner


class Practice(unittest.TestCase):
    def test_empty_board_has_no_winner(self):
        board = [[" ", " ", " "], [" ", " ", " "], [" ", " ", " "]]
        self.assertIsNone(winner(board))

    def test_win_below_an_empty_row(self):
        board = [[" ", " ", " "], ["X", "X", " "], ["O", "O", "O"]]
        self.assertEqual(winner(board), "O")

    def test_diagonal_from_top_right(self):
        board = [["O", " ", "X"], ["O", "X", " "], ["X", " ", " "]]
        self.assertEqual(winner(board), "X")

    def test_diagonal_from_top_left(self):
        board = [["O", "X", " "], ["X", "O", " "], ["X", " ", "O"]]
        self.assertEqual(winner(board), "O")
