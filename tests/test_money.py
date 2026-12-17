import unittest
from decimal import Decimal

from backend.money import to_paise


class PaymentAmountTests(unittest.TestCase):
    def test_exact_paise(self):
        for value, expected in [('19.99', 1999), ('0.01', 1), ('100', 10000),
                                ('9999999999.99', 999999999999)]:
            with self.subTest(value=value):
                self.assertEqual(to_paise(Decimal(value)), expected)

    def test_fractional_paise_rejected(self):
        with self.assertRaises(ValueError):
            to_paise(Decimal('1.001'))
