from .pricing import quote


def run_batch(orders):
    """Total every (customer, lines) order, keyed by customer name."""
    return {customer.name: quote(customer, lines) for customer, lines in orders}
