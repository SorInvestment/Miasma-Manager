Give store members a discount.

- In `pricing.py`, rename `final_price` to `price_with_tax` and add a second argument `member`, which is `False` if left out. Members get 10% off before tax is added.
- In `cart.py`, use the new name. Add a second argument `member` to `cart_total`, which is `False` if left out, so the whole cart gets the member price.

The old name `final_price` should be gone from both files.
