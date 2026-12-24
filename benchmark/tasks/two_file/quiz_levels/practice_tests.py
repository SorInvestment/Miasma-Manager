import unittest

from questions import QUESTIONS, get_questions
from quiz import grade


class Practice(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(QUESTIONS[0]["level"], "easy")
        self.assertEqual(QUESTIONS[2]["level"], "hard")

    def test_get_questions(self):
        self.assertEqual(len(get_questions("hard")), 1)
        self.assertEqual(len(get_questions()), 3)

    def test_grade_everything(self):
        self.assertEqual(grade(["PARIS", " 4 ", "canberra"]), "3/3 correct")

    def test_grade_one_level(self):
        self.assertEqual(grade(["perth"], "hard"), "0/1 correct")
