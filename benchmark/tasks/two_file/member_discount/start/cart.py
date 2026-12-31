from pricing import final_price


def cart_total(items):
    return round(sum(final_price(price) for name, price in items), 2)
