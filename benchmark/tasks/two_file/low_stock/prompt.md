I want my shop program to warn me when things are running out.

- In `inventory.py`, give `Item` a third value, `reorder_at`, which is 5 if left out. Add a method `is_low()` that returns `True` when the quantity is at or below `reorder_at`.
- In `report.py`, make `stock_report` add ` (LOW)` to the end of the line for each low item. After all the items, add the line `Low items: 2` with the real count. Always include that line, even when the count is 0.
