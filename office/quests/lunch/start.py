def split(total, people):
    # Money is counted in whole cents, so $10.00 is 1000.
    # // divides and drops anything left over.
    share = total // people
    # This makes a list with one share for each person.
    return [share] * people


def dollars(cents):
    return f"${cents / 100:.2f}"


def main():
    total = round(float(input("How much was lunch? $")) * 100)
    people = int(input("How many people are paying? "))
    shares = split(total, people)
    for number, share in enumerate(shares, start=1):
        print(f"Person {number} pays {dollars(share)}")
    print(f"Collected {dollars(sum(shares))} of {dollars(total)}")


if __name__ == "__main__":
    main()
