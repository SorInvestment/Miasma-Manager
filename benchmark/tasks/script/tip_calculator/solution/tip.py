import sys


def main():
    if len(sys.argv) != 4:
        print("Error: use python tip.py BILL PERCENT PEOPLE")
        sys.exit(1)
    bill, percent, people = float(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3])
    if people < 1:
        print("Error: there must be at least 1 person")
        sys.exit(1)
    tip = bill * percent / 100
    total = bill + tip
    print(f"Tip: ${tip:.2f}")
    print(f"Total: ${total:.2f}")
    print(f"Each: ${total / people:.2f}")


main()
