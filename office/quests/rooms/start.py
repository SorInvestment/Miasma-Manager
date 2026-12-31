def clashes(start, end, booked_start, booked_end):
    starts_inside = booked_start <= start < booked_end
    ends_inside = booked_start < end <= booked_end
    return starts_inside or ends_inside


def can_book(start, end, bookings):
    if not 0 <= start < end <= 24:
        return False
    for booked_start, booked_end in bookings:
        if clashes(start, end, booked_start, booked_end):
            return False
    return True


def show(bookings):
    print("Meetings today:")
    for start, end in sorted(bookings):
        print(f"  {start}:00 to {end}:00")


def main():
    # Hours go from 0 to 24, so 14 is 2 in the afternoon.
    bookings = [(10, 12), (14, 15)]
    show(bookings)
    start = int(input("Start hour? "))
    end = int(input("End hour? "))
    if can_book(start, end, bookings):
        bookings.append((start, end))
        print("Booked.")
        show(bookings)
    else:
        print("Not booked. Pick another time.")


if __name__ == "__main__":
    main()
