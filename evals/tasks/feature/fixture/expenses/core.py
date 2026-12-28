from collections import defaultdict
from decimal import Decimal


def totals_by_category(expenses):
    """(category, total) pairs, largest total first, ties by name."""
    totals = defaultdict(Decimal)
    for expense in expenses:
        totals[expense.category] += expense.amount
    return sorted(totals.items(), key=lambda item: (-item[1], item[0]))


def grand_total(expenses):
    return sum((expense.amount for expense in expenses), Decimal())
