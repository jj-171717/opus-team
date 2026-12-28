import unittest

from invoicing import Customer, Rule, quote, run_batch


class RegularCustomerTests(unittest.TestCase):
    def test_list_price(self):
        self.assertEqual(quote(Customer("ada"), [("widget", 2), ("cable", 1)]), 2400)

    def test_volume_discount(self):
        self.assertEqual(quote(Customer("ada"), [("cable", 50)]), 19000)

    def test_batch(self):
        orders = [(Customer("ada"), [("widget", 1)]), (Customer("bo"), [("gadget", 1)])]
        self.assertEqual(run_batch(orders), {"ada": 1000, "bo": 2500})


class VipCustomerTests(unittest.TestCase):
    def test_negotiated_discount(self):
        vip = Customer("vic", [Rule(percent=20)])
        self.assertEqual(quote(vip, [("widget", 10)]), 8000)
