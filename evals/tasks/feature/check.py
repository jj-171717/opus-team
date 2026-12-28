"""Hidden grader for the feature task. Usage: check.py WORKDIR"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

# Months are deliberately out of order, and two categories tie.
CSV = """date,category,amount,note
2026-03-02,travel,40,bus
2025-12-30,Food,10.10,lunch
2026-03-15,food,29.90,dinner
2026-01-07,books,40.00,novel
2025-12-01,food,0.20,gum
"""
CATEGORY = [("food", "40.20"), ("books", "40.00"), ("travel", "40.00")]
MONTH = [("2025-12", "10.30"), ("2026-01", "40.00"), ("2026-03", "69.90")]
TOTAL = "120.20"


def text_rows(groups):
    return [f"{key:<12}{amount:>10}" for key, amount in [*groups, ("total", TOTAL)]]


def as_json(grouping, groups):
    rows = [{"key": key, "total": total} for key, total in groups]
    return {"group_by": grouping, "groups": rows, "grand_total": TOTAL}


def run(workdir, *args):
    return subprocess.run([sys.executable, "-B", *args], cwd=workdir,
                          capture_output=True, text=True, timeout=60)


def check_output(workdir, csv_path):
    for options, grouping, groups in (
        ((), "category", CATEGORY),
        (("--group-by", "category"), "category", CATEGORY),
        (("--group-by", "month"), "month", MONTH),
    ):
        text = run(workdir, "-m", "expenses", csv_path, *options)
        assert text.returncode == 0 and text.stdout.splitlines() == text_rows(groups), f"text output {options}"
        output = run(workdir, "-m", "expenses", csv_path, *options, "--format", "json")
        assert output.returncode == 0 and json.loads(output.stdout) == as_json(grouping, groups), f"json {grouping}"
    for option in ("--group-by", "--format"):
        assert run(workdir, "-m", "expenses", csv_path, option, "nonsense").returncode != 0, f"bad {option}"


def check_docs_and_tests(workdir):
    readme = (workdir / "README.md").read_text(encoding="utf-8")
    assert "--group-by" in readme and "--format" in readme, "README does not document the options"
    tests = "".join(p.read_text(encoding="utf-8") for p in (workdir / "tests").rglob("*.py"))
    assert "month" in tests and "json" in tests.lower(), "no tests for the options"
    assert run(workdir, "-m", "unittest", "discover", "-s", "tests").returncode == 0, "test suite fails"


def main(workdir):
    with tempfile.TemporaryDirectory() as temp:
        csv_path = Path(temp) / "hidden.csv"
        csv_path.write_text(CSV, encoding="utf-8")
        try:
            check_output(workdir, str(csv_path))
            check_docs_and_tests(workdir)
        except (AssertionError, ValueError, OSError) as error:
            print(error)
            return 1
    print("options, docs and tests are correct")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
