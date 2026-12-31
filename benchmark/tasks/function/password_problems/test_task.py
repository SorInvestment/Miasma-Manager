import unittest
from passwords import password_problems

class Test(unittest.TestCase):
    def test_good(self):
        self.assertEqual(password_problems("Sunshine9"), [])
        self.assertEqual(password_problems("Abcdefg1"), [])
    def test_all(self):
        self.assertEqual(password_problems("a b"), ["too short", "no digit", "no uppercase letter", "contains a space"])
    def test_some(self):
        self.assertEqual(password_problems("Ab1"), ["too short"])
        self.assertEqual(password_problems("long enough1"), ["no uppercase letter", "contains a space"])
