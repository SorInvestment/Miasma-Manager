import unittest
from game import winner

def board(text):
    return [list(row) for row in text.split("/")]

class Test(unittest.TestCase):
    def test_empty(self):
        self.assertIsNone(winner(board("   /   /   ")))
    def test_blank_row_then_win(self):
        self.assertEqual(winner(board("   /XXX/OO ")), "X")
    def test_blank_column_then_win(self):
        self.assertEqual(winner(board(" XO/ XO/ X ")), "X")
    def test_diagonals(self):
        self.assertEqual(winner(board("XO /OX /  X")), "X")
        self.assertEqual(winner(board("XXO/XO /O  ")), "O")
    def test_no_winner(self):
        self.assertIsNone(winner(board("XOX/XOO/OXX")))
