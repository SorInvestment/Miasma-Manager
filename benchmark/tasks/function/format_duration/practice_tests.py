import unittest

from duration import format_duration


class Practice(unittest.TestCase):
    def test_seconds_only(self):
        self.assertEqual(format_duration(8), "8s")

    def test_zero(self):
        self.assertEqual(format_duration(0), "0s")

    def test_minutes(self):
        self.assertEqual(format_duration(187), "3m 07s")

    def test_hours(self):
        self.assertEqual(format_duration(7384), "2h 03m 04s")

    def test_exact_hours(self):
        self.assertEqual(format_duration(7200), "2h 00m 00s")

    def test_negative(self):
        with self.assertRaises(ValueError):
            format_duration(-20)
