Write `format_duration(seconds)` in `duration.py`. It takes a whole number of seconds and returns text like these examples:

- 45 becomes `"45s"`
- 125 becomes `"2m 05s"`
- 3723 becomes `"1h 02m 03s"`
- 0 becomes `"0s"`

Leave out hours when there are none, and leave out minutes only when there are no hours and no minutes. The first number is never padded. The numbers after it are always two digits. Raise `ValueError` if `seconds` is negative.
