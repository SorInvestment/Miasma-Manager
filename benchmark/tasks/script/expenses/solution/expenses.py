import csv
import sys

totals = {}
with open(sys.argv[1], newline="") as f:
    for row in csv.DictReader(f):
        try:
            amount = float(row["amount"])
        except ValueError:
            continue
        totals[row["category"]] = totals.get(row["category"], 0) + amount

for category, total in sorted(totals.items(), key=lambda item: -item[1]):
    print(f"{category}: {total:.2f}")
print(f"TOTAL: {sum(totals.values()):.2f}")
