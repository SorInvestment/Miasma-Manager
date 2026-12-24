I keep my spending in a CSV file with a header row, like this:

    date,category,amount
    2026-01-03,food,12.50
    2026-01-04,bus,3.00
    2026-01-05,food,7.25

Write a script `expenses.py` that is run like this:

    python expenses.py spending.csv

It prints the total for each category, biggest total first, and then the overall total. For the file above it prints exactly:

    food: 19.75
    bus: 3.00
    TOTAL: 22.75

Skip any row where the amount is not a number. A category can have a comma in it if it is inside quotes, like `"books, used"`.
