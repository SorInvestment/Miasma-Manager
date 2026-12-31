"""What the Reviewer checks. Each check returns a problem in plain words, or None if it passed."""


def dollars(cents):
    return f"${cents / 100:.2f}"


def problem(lunch, total, people):
    shares = lunch.split(total, people)
    bill = f"A bill of {dollars(total)} for {people} {'person' if people == 1 else 'people'}"
    if not isinstance(shares, list):
        return f"{bill}: split() gave back {shares!r}, which is not a list."
    if len(shares) != people:
        return f"{bill} came back with {len(shares)} shares."
    if any(type(share) is not int for share in shares):
        return f"{bill} gave a share of {next(share for share in shares if type(share) is not int)!r}. Shares must be whole cents."
    if people and sum(shares) != total:
        return f"{bill} collected {dollars(sum(shares))}."
    if shares and max(shares) - min(shares) > 1:
        return f"{bill} was unfair. One person paid {max(shares) - min(shares)} cents more than another."


def bill(total, people):
    return lambda lunch: problem(lunch, total, people)


def many_bills(lunch):
    for total in range(301):
        for people in range(1, 13):
            if found := problem(lunch, total, people):
                return found


def whole_app(lunch):
    typed, printed = iter(["10.00", "3"]), []
    lunch.input = lambda prompt="": next(typed, "")
    lunch.print = lambda *parts, **options: printed.append(" ".join(map(str, parts)))
    lunch.main()
    if not any("$3.34" in line for line in printed):
        return "With a $10.00 lunch and 3 people, the app never told anyone to pay $3.34."


CHECKS = [
    ("$9.00 for 3 people splits evenly", bill(900, 3)),
    ("$10.00 for 3 people adds up", bill(1000, 3)),
    ("$11.00 for 3 people is fair", bill(1100, 3)),
    ("One person pays the whole bill", bill(1234, 1)),
    ("2 cents between 5 people adds up", bill(2, 5)),
    ("A free lunch costs nothing", bill(0, 4)),
    ("Nobody paying means no shares", bill(500, 0)),
    ("Thousands of other bills add up", many_bills),
    ("The app shows the right amounts", whole_app),
]
