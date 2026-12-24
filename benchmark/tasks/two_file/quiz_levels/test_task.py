import unittest
import questions
from quiz import grade

class Test(unittest.TestCase):
    def test_levels(self):
        self.assertEqual([q["level"] for q in questions.QUESTIONS], ["easy", "easy", "hard"])
    def test_get_questions(self):
        self.assertEqual(len(questions.get_questions()), 3)
        self.assertEqual(len(questions.get_questions("easy")), 2)
        self.assertEqual(questions.get_questions("hard")[0]["answer"], "canberra")
    def test_grade_all(self):
        self.assertEqual(grade([" Paris ", "4", "Sydney"]), "2/3 correct")
    def test_grade_level(self):
        self.assertEqual(grade(["CANBERRA"], "hard"), "1/1 correct")
        self.assertEqual(grade(["paris", "5"], level="easy"), "1/2 correct")
