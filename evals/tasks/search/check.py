"""Hidden grader for the search task. Usage: check.py WORKDIR"""
import json
from pathlib import Path
import runpy
import sys
import tempfile

GENERATOR = Path(__file__).resolve().with_name("generate.py")


def expected_answers():
    with tempfile.TemporaryDirectory() as temp:
        return runpy.run_path(str(GENERATOR))["generate"](temp)


def normalised(key, value):
    if key == "legacy_checksum_callers" and isinstance(value, list):
        return sorted(str(path).removeprefix("./") for path in value)
    return str(value)


def main(workdir):
    try:
        answers = json.loads((workdir / "answer.json").read_text(encoding="utf-8"))
        answers.items()
    except (OSError, ValueError, AttributeError):
        print("answer.json is missing or not a JSON object")
        return 1
    expected = expected_answers()
    wrong = [key for key, value in expected.items() if normalised(key, answers.get(key)) != normalised(key, value)]
    print(f"wrong: {', '.join(wrong)}" if wrong else f"all {len(expected)} facts correct")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
