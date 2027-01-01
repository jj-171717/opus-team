import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

EVALS = Path(__file__).resolve().parents[1] / "evals"
RUNNER = runpy.run_path(str(EVALS / "run.py"))


def replace(workdir, name, old, new):
    path = workdir / name
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{name} no longer contains {old!r}"
    path.write_text(text.replace(old, new), encoding="utf-8")


def solve_bug(workdir):
    replace(workdir, "invoicing/pricing.py", "rules = STANDARD_RULES\n    rules += customer.rules\n    return rules",
            "return [*STANDARD_RULES, *customer.rules]")


def solve_feature(workdir):
    replace(workdir, "expenses/core.py", "def grand_total(", '''def totals_by_month(expenses):
    totals = defaultdict(Decimal)
    for expense in expenses:
        totals[expense.day.strftime("%Y-%m")] += expense.amount
    return sorted(totals.items())


def grand_total(''')
    replace(workdir, "expenses/output.py", "def format_text(", '''import json


def format_json(group_by, totals, grand_total):
    groups = [{"key": key, "total": f"{amount:.2f}"} for key, amount in totals]
    return json.dumps({"group_by": group_by, "groups": groups, "grand_total": f"{grand_total:.2f}"})


def format_text(''')
    replace(workdir, "expenses/cli.py", "totals_by_category\nfrom .output import format_text",
            "totals_by_category, totals_by_month\nfrom .output import format_json, format_text")
    replace(workdir, "expenses/cli.py", "    return parser\n", '''    parser.add_argument("--group-by", choices=["category", "month"], default="category")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    return parser
''')
    replace(workdir, "expenses/cli.py", "    print(format_text(totals_by_category(expenses), grand_total(expenses)))",
            '''    totals = (totals_by_month if args.group_by == "month" else totals_by_category)(expenses)
    if args.format == "json":
        print(format_json(args.group_by, totals, grand_total(expenses)))
    else:
        print(format_text(totals, grand_total(expenses)))''')
    replace(workdir, "README.md", "largest first.", "largest first. Use `--group-by month` and `--format json`.")
    (workdir / "tests/test_options.py").write_text('''import unittest
from expenses.output import format_json


class OptionTests(unittest.TestCase):
    def test_json_month(self):
        self.assertIn("month", format_json("month", [], 0))
''', encoding="utf-8")


def solve_search(workdir):
    with tempfile.TemporaryDirectory() as temp:
        answers = runpy.run_path(str(EVALS / "tasks/search/generate.py"))["generate"](temp)
    (workdir / "answer.json").write_text(json.dumps(answers), encoding="utf-8")


SOLUTIONS = {"bug": solve_bug, "feature": solve_feature, "search": solve_search}

# Stands in for the claude program. FAKE_MODE chooses what it does.
FAKE_CLAUDE = '''import json, os, sys, time
mode = os.environ["FAKE_MODE"]
with open(os.environ["FAKE_LOG"], "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
if mode == "timeout":
    time.sleep(30)
if mode == "non-json":
    print("something broke")
    sys.exit(1)
errors = {"error": "Tool crashed", "sign-in": "Authentication error",
          "limit": "You've hit your weekly limit", "rate": "API Error: 429 too many requests"}
if mode in errors:
    print(json.dumps({"is_error": True, "result": errors[mode], "modelUsage": {}}))
    sys.exit(1)
zero = dict.fromkeys(("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens"), 0)
spawned = 0 if "--disallowedTools" in sys.argv or mode == "no-helpers" else 2
print(json.dumps({"is_error": False, "total_cost_usd": 0.5, "duration_ms": 120000, "num_turns": 3,
                  "usage": {"input_tokens": 1}, "permission_denials": [{}],
                  "subagent_stats": {"spawned": spawned},
                  "modelUsage": {"a": dict(zero, inputTokens=10, outputTokens=5),
                                 "b": dict(zero, cacheReadInputTokens=1000)}}))
'''


class CheckTests(unittest.TestCase):
    def test_checks_fail_untouched_and_pass_solved(self):
        for task, solve in SOLUTIONS.items():
            with self.subTest(task=task), tempfile.TemporaryDirectory() as temp:
                workdir = Path(temp)
                RUNNER["prepare"](task, workdir)
                passed, detail = RUNNER["grade"](task, workdir)
                self.assertFalse(passed, detail)
                solve(workdir)
                passed, detail = RUNNER["grade"](task, workdir)
                self.assertTrue(passed, detail)

    def test_fixture_tests_pass_untouched(self):
        for task in ("bug", "feature"):
            with self.subTest(task=task), tempfile.TemporaryDirectory() as temp:
                RUNNER["prepare"](task, temp)
                result = RUNNER["subprocess"].run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"],
                                                  cwd=temp, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn("Ran 0 tests", result.stderr)

    def test_search_fixture_is_deterministic(self):
        def snapshot():
            with tempfile.TemporaryDirectory() as temp:
                RUNNER["prepare"]("search", temp)
                return {p.relative_to(temp).as_posix(): p.read_bytes() for p in Path(temp).rglob("*") if p.is_file()}
        first = snapshot()
        self.assertEqual(first, snapshot())
        self.assertGreaterEqual(len(first), 300)


@unittest.skipIf(os.name == "nt", "the fake claude is a POSIX script")
class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        fake = self.root / "bin/claude"
        fake.parent.mkdir()
        fake.write_text(f"#!{sys.executable}\n{FAKE_CLAUDE}", encoding="utf-8")
        fake.chmod(0o755)
        repo = EVALS.parent
        for pattern in RUNNER["MANAGED"]:
            for source in repo.glob(pattern):
                target = self.root / "home" / source.relative_to(repo)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.read_bytes())
        self.log = self.root / "calls.log"
        self.out = self.root / "out.json"

    def tearDown(self):
        self.temp.cleanup()

    def run_evals(self, *args, mode="success"):
        env = {"PATH": f"{self.root / 'bin'}{os.pathsep}{os.environ['PATH']}", "FAKE_MODE": mode,
               "FAKE_LOG": str(self.log), "CLAUDE_CONFIG_DIR": str(self.root / "home")}
        output = io.StringIO()
        with patch.dict(os.environ, env), redirect_stdout(output):
            code = RUNNER["main"]([*args, "--out", str(self.out)])
        return code, output.getvalue()

    def records(self):
        return json.loads(self.out.read_text())["runs"]

    def test_needs_yes_and_dry_run_calls_nothing(self):
        code, output = self.run_evals()
        self.assertEqual(code, 2)
        self.assertIn("$18.00", output)
        self.assertEqual(self.run_evals("--dry-run")[0], 0)
        self.assertFalse(self.log.exists())
        self.assertFalse(self.out.exists())

    def test_success(self):
        code, output = self.run_evals("--yes", "--tasks", "bug", "--runs", "2")
        self.assertEqual(code, 0)
        records = self.records()
        self.assertEqual([(r["arm"], r["run"]) for r in records], [("team", 1), ("solo", 1), ("solo", 2), ("team", 2)])
        first = records[0]
        self.assertEqual((first["total_cost_usd"], first["tokens"], first["helpers"], first["permission_denials"]),
                         (0.5, 1015, 2, 1))
        self.assertFalse(first["passed"])
        self.assertIsNone(first["note"])
        self.assertIn("| team | 0/2 | 1.00 | 4.0 | 2,030 | 4 |", output)
        calls = [json.loads(line) for line in self.log.read_text().splitlines()]
        team, solo = calls[0], calls[1]
        self.assertEqual(team[1].split("\n", 1)[1], solo[1].split("\n", 1)[1])
        self.assertTrue(team[1].startswith("Use the opus-team skill"))
        self.assertNotIn("--disallowedTools", team)
        self.assertEqual(solo[solo.index("--disallowedTools") + 1], "Agent,Skill")
        self.assertFalse(any("bypass" in arg or "dangerously" in arg for arg in team + solo))

    def test_team_not_used_is_flagged(self):
        _, output = self.run_evals("--yes", "--tasks", "bug", "--arms", "team", mode="no-helpers")
        self.assertIn("team not used", output)

    def test_failures_show_missing_values_as_unavailable(self):
        for mode, args, expected in (("error", (), "Tool crashed"),
                                     ("non-json", (), "non-JSON output"),
                                     ("timeout", ("--timeout", "0.5"), "timeout after")):
            with self.subTest(mode=mode):
                code, output = self.run_evals("--yes", "--tasks", "bug", "--arms", "team", *args, mode=mode)
                self.assertEqual(code, 0)
                self.assertIn(expected, output)
                self.assertIn("| team | 0/0, 1 error | n/a | n/a | n/a | n/a |", output)
                record = self.records()[0]
                self.assertIn(expected, record["error"])
                self.assertIsNone(record["total_cost_usd"])
                self.assertEqual(record["note"], "team use unknown")

    def test_preflight_refuses_a_missing_or_different_install(self):
        cases = (("skills/opus-team/SKILL.md", None), ("skills/opus-team/visual-work.md", "old"),
                 ("agents/opus-team-haiku.md", None), ("agents/opus-team-review.md", "old"),
                 ("agents/opus-team-sonnet.md", "old"), ("hooks/opus-team-readonly.py", None),
                 ("skills/opus-team/board.py", "old"), ("skills/opus-team/COORDINATION.md", None),
                 ("skills/opus-team/research.py","old"), ("skills/opus-team/loop.py",None))
        for name, content in cases:
            with self.subTest(name=name, content=content):
                path = self.root / "home" / name
                original = path.read_bytes()
                if content is None:
                    path.unlink()
                else:
                    path.write_text(content)
                with self.assertRaises(SystemExit) as stopped:
                    self.run_evals("--yes", "--tasks", "bug")
                self.assertIn(name, str(stopped.exception))
                self.assertIn("install.py", str(stopped.exception))
                self.assertFalse(self.log.exists())
                path.write_bytes(original)

    def test_results_keep_installed_hashes_and_solo_needs_none(self):
        self.run_evals("--yes", "--tasks", "bug")
        installed = json.loads(self.out.read_text())["settings"]["installed"]
        self.assertEqual(len(installed),len(RUNNER['MANAGED']))
        self.assertIn('skills/opus-team/research.py',installed)
        self.assertIn('skills/opus-team/loop.py',installed)
        self.assertIn('skills/opus-team/board.py',installed)
        for name, value in installed.items():
            source = (EVALS.parent / name).read_bytes()
            self.assertEqual(value, RUNNER["hashlib"].sha256(source).hexdigest())
        (self.root / "home/hooks/opus-team-readonly.py").unlink()
        self.assertEqual(self.run_evals("--yes", "--tasks", "bug", "--arms", "solo")[0], 0)

    def test_stops_early_only_on_sign_in_and_limit_errors(self):
        for mode, code, count in (("sign-in", 1, 1), ("limit", 1, 1), ("rate", 1, 1), ("error", 0, 2)):
            with self.subTest(mode=mode):
                result, output = self.run_evals("--yes", "--tasks", "bug", mode=mode)
                self.assertEqual(result, code)
                self.assertEqual(len(self.records()), count)
                self.assertEqual("Stopped early" in output, bool(code))

    def test_errors_are_not_failed_tasks(self):
        base = {"task": "bug", "arm": "team", "total_cost_usd": None, "duration_ms": None,
                "tokens": None, "helpers": None, "note": None, "check": "no"}
        rows = [dict(base, run=n, passed=passed, error=error) for n, (passed, error) in
                enumerate(((True, None), (False, None), (False, "timeout"), (True, "error")), 1)]
        self.assertIn("| team | 1/2, 2 errors |", RUNNER["summary"](rows))

    def test_first_arm_alternates_across_tasks_and_runs(self):
        for runs, firsts in ((1, ["team", "solo", "team"]),
                             (2, ["team", "solo", "solo", "team", "team", "solo"])):
            with self.subTest(runs=runs):
                planned = RUNNER["plan"](["bug", "feature", "search"], ["team", "solo"], runs)
                self.assertEqual([arm for _, arm, _ in planned[::2]], firsts)

    def test_missing_token_counts_are_unavailable(self):
        full = dict.fromkeys(RUNNER["TOKEN_KEYS"], 1)
        partial = {"inputTokens": 1}
        for usage, expected in ((None, None), ({}, None), ({"a": full}, 4), ({"a": partial}, None),
                                ({"a": full, "b": partial}, None),
                                ({"a": dict(full, outputTokens=None)}, None)):
            with self.subTest(usage=usage):
                self.assertEqual(RUNNER["total_tokens"](usage), expected)

    def test_budget_wording(self):
        _, output = self.run_evals("--dry-run")
        self.assertIn("Budget limit: $18.00", output)
        self.assertIn("slightly over", output)


if __name__ == "__main__":
    unittest.main()
