import unittest

import cart
import pricing


class Practice(unittest.TestCase):
    def test_normal_price(self):
        self.assertEqual(pricing.price_with_tax(200), 214.0)

    def test_member_price(self):
        self.assertEqual(pricing.price_with_tax(200, True), 192.6)

    def test_cart(self):
        self.assertAlmostEqual(cart.cart_total([("lamp", 50), ("mug", 10)]), 64.2)

    def test_member_cart(self):
        self.assertAlmostEqual(cart.cart_total([("lamp", 50), ("mug", 10)], member=True), 57.78)

    def test_old_name_is_gone(self):
        self.assertFalse(hasattr(pricing, "final_price"))

    def test_empty_cart(self):
        self.assertEqual([cart.cart_total([]), cart.cart_total([], member=True)], [0, 0])
