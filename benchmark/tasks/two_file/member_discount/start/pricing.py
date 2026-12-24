TAX_RATE = 0.07


def final_price(price):
    return round(price * (1 + TAX_RATE), 2)
