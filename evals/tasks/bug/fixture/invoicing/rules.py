from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    """A percentage discount that applies from a minimum quantity."""
    percent: int
    min_quantity: int = 1

    def applies_to(self, quantity):
        return quantity >= self.min_quantity


# Discounts that every customer gets.
STANDARD_RULES = [Rule(percent=5, min_quantity=50)]
