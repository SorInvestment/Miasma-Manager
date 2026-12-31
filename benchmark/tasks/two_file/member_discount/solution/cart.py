from pricing import price_with_tax


def cart_total(items, member=False):
    return round(sum(price_with_tax(price, member) for name, price in items), 2)
