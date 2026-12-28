import argparse

from .core import grand_total, totals_by_category
from .output import format_text
from .parser import read_expenses


def build_parser():
    parser = argparse.ArgumentParser(prog="expenses", description="Summarise expenses.")
    parser.add_argument("path", help="CSV file")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    expenses = read_expenses(args.path)
    print(format_text(totals_by_category(expenses), grand_total(expenses)))
