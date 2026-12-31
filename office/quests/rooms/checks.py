"""What the Reviewer checks. Each check returns a problem in plain words, or None if it passed."""

BOOKED = [(10, 12), (14, 15)]  # the same meetings the app starts with


def overlap(start, end, bookings):
    return any(start < booked_end and booked_start < end for booked_start, booked_end in bookings)


def proof(rooms, typed):
    """Does this meeting show what is wrong with the change? Returns the answer and a message for the player."""
    try:
        start, end = map(int, typed)
    except ValueError:
        return False, "Use whole hours, such as 9 and 11."
    if not 0 <= start < end <= 24:
        return False, "The app was right to refuse that. A meeting has to end after it starts, on the same day."
    if not overlap(start, end, BOOKED):
        return False, "The app was right to book that. The room is free then."
    if not rooms.can_book(start, end, list(BOOKED)):
        return False, "The app was right to refuse that. The room is taken then."
    return True, "You broke it. The room is now booked twice for the same time."


def problem(rooms, start, end, bookings):
    allowed, free = rooms.can_book(start, end, list(bookings)), not overlap(start, end, bookings)
    if bool(allowed) == free:
        return None
    taken = " and ".join(f"{first}:00 to {last}:00" for first, last in bookings)
    room = f"With the room booked {taken}" if bookings else "With no meetings booked"
    return f"{room}, a meeting from {start}:00 to {end}:00 was {'booked' if allowed else 'refused'}."


def meetings(*tries, bookings=((10, 12),)):
    return lambda rooms: next(filter(None, (problem(rooms, start, end, bookings) for start, end in tries)), None)


def impossible(rooms):
    for start, end in ((12, 12), (13, 9), (23, 25), (-1, 3)):
        if rooms.can_book(start, end, []):
            return f"A meeting from {start}:00 to {end}:00 was booked."


def every_meeting(rooms):
    day = [(start, end) for start in range(8, 18) for end in range(start + 1, 19)]
    for bookings in ([], BOOKED, [(9, 10), (10, 13)], *([meeting] for meeting in day)):
        for start, end in day:
            if found := problem(rooms, start, end, bookings):
                return found


def whole_app(rooms):
    for start, end, free in ((12, 13, True), (9, 13, False)):
        typed, printed = iter([str(start), str(end)]), []
        rooms.input = lambda prompt="": next(typed, "")
        rooms.print = lambda *parts, **options: printed.append(" ".join(map(str, parts)))
        rooms.main()
        if any(f"{start}:00 to {end}:00" in line for line in printed) != free:
            return f"The app {'did not list' if free else 'listed'} a meeting from {start}:00 to {end}:00."


CHECKS = [
    ("Back-to-back meetings are allowed", meetings((12, 13), (9, 10))),
    ("A meeting that covers another one is refused", meetings((9, 13), (10, 13), (9, 12))),
    ("The same time twice is refused", meetings((10, 12))),
    ("A meeting inside another one is refused", meetings((10, 11), (11, 12), bookings=((9, 13),))),
    ("A meeting that starts too early is refused", meetings((11, 13))),
    ("A meeting that ends too late is refused", meetings((9, 11))),
    ("An empty room can be booked", meetings((9, 10), (0, 24), bookings=())),
    ("Impossible times are refused", impossible),
    ("Thousands of other meetings are right", every_meeting),
    ("The app lists the right meetings", whole_app),
]
