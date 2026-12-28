def format_text(totals, grand_total):
    rows = [*totals, ("total", grand_total)]
    return "\n".join(f"{key:<12}{amount:>10.2f}" for key, amount in rows)
