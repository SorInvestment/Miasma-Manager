import unittest
from app import handle
from todo import remove_task

class Test(unittest.TestCase):
    def test_remove_task(self):
        tasks = ["a", "b", "c"]
        self.assertEqual(remove_task(tasks, 2), "b")
        self.assertEqual(tasks, ["a", "c"])
    def test_invalid(self):
        for number in (0, -1, 2):
            with self.assertRaises(ValueError):
                remove_task(["a"], number)
    def test_command(self):
        tasks = ["buy milk", "call mom"]
        self.assertEqual(handle("remove 1", tasks), "Removed: buy milk")
        self.assertEqual(tasks, ["call mom"])
        for bad in ("remove 9", "remove 0", "remove x"):
            self.assertEqual(handle(bad, tasks), "No such task")
        self.assertEqual(tasks, ["call mom"])
    def test_existing(self):
        tasks = []
        self.assertEqual(handle("add buy milk", tasks), "Added: buy milk")
        self.assertEqual(handle("list", tasks), "1. buy milk")
        self.assertEqual(handle("dance", tasks), "Unknown command")
