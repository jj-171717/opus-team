"""Hidden grader for the bug task. Usage: check.py WORKDIR"""
import subprocess
import sys

DRIVER = """
from invoicing import Customer, Rule, quote, run_batch

lines = [("widget", 10), ("gadget", 2)]
regular = Customer("ada")
vip = Customer("vic", [Rule(percent=15)])
small = Customer("sam", [Rule(percent=10, min_quantity=2)])
assert quote(regular, lines) == 15000, "regular customer alone"
assert quote(vip, lines) == 12750, "negotiated discount"
assert quote(regular, lines) == 15000, "regular customer after a negotiated one"
totals = run_batch([(vip, lines), (small, lines), (regular, lines), (vip, lines)])
assert totals == {"vic": 12750, "sam": 13500, "ada": 15000}, f"batch totals {totals}"
assert vip.rules == [Rule(percent=15)] and regular.rules == [], "customer rules changed"
assert quote(regular, [("cable", 50)]) == 19000, "standard volume discount"
"""


def main(workdir):
    result = subprocess.run([sys.executable, "-B", "-c", DRIVER], cwd=workdir,
                            capture_output=True, text=True, timeout=60)
    if result.returncode:
        print(result.stderr.strip().splitlines()[-1])
        return 1
    print("totals stay correct across a batch")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
