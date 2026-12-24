import unittest

from passwords import password_problems


class Practice(unittest.TestCase):
    def test_good_password(self):
        self.assertEqual(password_problems("Mountain42"), [])

    def test_too_short(self):
        self.assertEqual(password_problems("Cat7"), ["too short"])

    def test_no_digit(self):
        self.assertEqual(password_problems("Mountains"), ["no digit"])

    def test_no_uppercase(self):
        self.assertEqual(password_problems("mountain42"), ["no uppercase letter"])

    def test_space(self):
        self.assertEqual(password_problems("Big Mountain 42"), ["contains a space"])
