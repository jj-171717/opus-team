import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Expense:
    day: date
    category: str
    amount: Decimal


def read_expenses(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return [
            Expense(date.fromisoformat(row["date"]), row["category"].strip().lower(), Decimal(row["amount"]))
            for row in csv.DictReader(handle)
        ]
