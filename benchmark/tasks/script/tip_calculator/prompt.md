Write a script `tip.py` that is run like this:

    python tip.py 50 20 4

The arguments are the bill, the tip percent, and the number of people. It prints exactly these three lines, with two decimal places:

    Tip: $10.00
    Total: $60.00
    Each: $15.00

If the number of arguments is wrong, or the number of people is less than 1, print a message that starts with `Error:` and exit with code 1.
