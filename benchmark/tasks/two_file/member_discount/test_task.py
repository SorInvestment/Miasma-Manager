import unittest
import cart
import pricing

class Test(unittest.TestCase):
    def test_price(self):
        self.assertEqual(pricing.price_with_tax(100), 107.0)
        self.assertEqual(pricing.price_with_tax(100, True), 96.3)
        self.assertEqual(pricing.price_with_tax(100, member=True), 96.3)
    def test_cart(self):
        items = [("pen", 2), ("book", 10)]
        self.assertAlmostEqual(cart.cart_total(items), 12.84)
        self.assertAlmostEqual(cart.cart_total(items, member=True), 11.56, delta=0.011)
        self.assertEqual(cart.cart_total([]), 0)
    def test_old_name_gone(self):
        for module in (pricing, cart):
            self.assertFalse(hasattr(module, "final_price"))
