from .catalog import unit_price
from .rules import STANDARD_RULES


def rules_for(customer):
    """The standard rules followed by the customer's negotiated ones."""
    rules = STANDARD_RULES
    rules += customer.rules
    return rules


def line_total(sku, quantity, rules):
    """Price one line with the best discount that applies; discounts do not stack."""
    percent = max((r.percent for r in rules if r.applies_to(quantity)), default=0)
    return unit_price(sku) * quantity * (100 - percent) // 100


def quote(customer, lines):
    """Total in cents for a list of (sku, quantity) pairs."""
    rules = rules_for(customer)
    return sum(line_total(sku, quantity, rules) for sku, quantity in lines)
