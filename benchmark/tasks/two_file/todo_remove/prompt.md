Add a way to remove items from my to-do app.

- In `todo.py`, add `remove_task(tasks, number)`. `number` counts from 1. It removes that task from the list and returns the removed text. If the number is not valid, it raises `ValueError`.
- In `app.py`, make `handle` support `remove 2`. It returns `Removed: buy milk`, using the removed text. If the number is not valid or is not a number, it returns `No such task`.

Everything that works now must keep working.
