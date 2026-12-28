from datetime import date
from decimal import Decimal
import unittest

from expenses.core import grand_total, totals_by_category
from expenses.output import format_text
from expenses.parser import Expense

EXPENSES = [
    Expense(date(2026, 1, 5), "food", Decimal("12.50")),
    Expense(date(2026, 2, 1), "rent", Decimal("900")),
    Expense(date(2026, 2, 9), "food", Decimal("7.50")),
]


class ExpenseTests(unittest.TestCase):
    def test_totals(self):
        self.assertEqual(totals_by_category(EXPENSES), [("rent", Decimal("900")), ("food", Decimal("20.00"))])

    def test_text(self):
        text = format_text(totals_by_category(EXPENSES), grand_total(EXPENSES))
        self.assertEqual(text.splitlines()[-1], "total           920.00")
