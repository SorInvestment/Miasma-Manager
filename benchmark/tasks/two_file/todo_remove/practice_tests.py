import unittest

from app import handle
from todo import remove_task


class Practice(unittest.TestCase):
    def test_remove_task(self):
        tasks = ["wash car", "read book"]
        self.assertEqual(remove_task(tasks, 1), "wash car")
        self.assertEqual(tasks, ["read book"])

    def test_remove_task_with_bad_number(self):
        with self.assertRaises(ValueError):
            remove_task(["wash car"], 0)

    def test_remove_command(self):
        self.assertEqual(handle("remove 2", ["wash car", "read book"]), "Removed: read book")

    def test_remove_command_with_bad_number(self):
        self.assertEqual(handle("remove 5", ["wash car"]), "No such task")

    def test_remove_command_with_word(self):
        self.assertEqual(handle("remove book", ["wash car"]), "No such task")

    def test_add_still_works(self):
        self.assertEqual(handle("add wash car", []), "Added: wash car")

    def test_remove_task_with_number_below_zero(self):
        with self.assertRaises(ValueError):
            remove_task(["wash car", "read book"], -2)
