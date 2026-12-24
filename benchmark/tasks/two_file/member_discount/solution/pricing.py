TAX_RATE = 0.07
MEMBER_DISCOUNT = 0.10


def price_with_tax(price, member=False):
    if member:
        price *= 1 - MEMBER_DISCOUNT
    return round(price * (1 + TAX_RATE), 2)
