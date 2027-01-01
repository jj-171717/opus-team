#!/usr/bin/env python3
"""Run the same tasks with the Opus Team and solo, and grade both with hidden checks."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import signal
import subprocess
import sys
import tempfile
import time

EVALS = Path(__file__).resolve().parent
REPO = EVALS.parent
# What install.py copies into the Claude directory, apart from the guidance it merges.
RUNTIME = runpy.run_path(str(REPO/'skills/opus-team/roster.py'))['RUNTIME']
SUPPORT = ('SKILL.md','visual-work.md','COORDINATION.md','RESEARCH.md',*RUNTIME)
MANAGED = (*(f'skills/opus-team/{name}' for name in SUPPORT),
           'agents/opus-team-haiku.md','agents/opus-team-sonnet.md',
           'agents/opus-team-review.md','hooks/opus-team-readonly.py')
# Errors that every later run would hit too.
FATAL = re.compile(r"authenticat|not logged in|please run /login|invalid api key|oauth token|"
                   r"usage limit|rate.?limit|hit your [\w -]*limit|credit balance|"
                   r"api error:? *(401|429)", re.IGNORECASE)
TASKS = ("bug", "feature", "search")
ARMS = ("team", "solo")
PREFIX = {
    "team": "Use the opus-team skill for this task.",
    "solo": "Do this task yourself, without helpers or skills.",
}
ALLOWED_TOOLS = ["Bash(python3 *)", "Bash(ls *)", "Bash(cat *)", "Bash(head *)",
                 "Bash(tail *)", "Bash(grep *)", "Bash(wc *)"]
TOKEN_KEYS = ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens")
RECORDED = ("total_cost_usd", "duration_ms", "num_turns", "usage", "modelUsage", "subagent_stats", "is_error", "api_error_status")


def prepare(task, workdir):
    source = EVALS / "tasks" / task
    if (source / "generate.py").exists():
        runpy.run_path(str(source / "generate.py"))["generate"](workdir)
    else:
        shutil.copytree(source / "fixture", workdir, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__"))


def build_command(claude, task, arm, budget):
    task_text = (EVALS / "tasks" / task / "prompt.txt").read_text(encoding="utf-8")
    allowed = ALLOWED_TOOLS + (["Agent", "Skill"] if arm == "team" else [])
    command = [claude, "-p", f"{PREFIX[arm]}\n\n{task_text}", "--output-format", "json", "--model", "opus",
               "--permission-mode", "acceptEdits", "--max-budget-usd", str(budget), "--allowedTools", *allowed]
    if arm == "solo":
        command += ["--disallowedTools", "Agent,Skill"]
    return command


def stop(process):
    """Stop claude and, where the system allows, everything it started."""
    if hasattr(os, "killpg"):
        os.killpg(process.pid, signal.SIGKILL)
    else:
        process.kill()


def run_claude(command, workdir, timeout):
    """Return (result JSON or None, error text or None)."""
    # Let this runner's timeout, not Claude Code's shorter wait, end background helpers.
    env = dict(os.environ, CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=str(int(timeout * 1000)))
    with tempfile.TemporaryFile("w+", encoding="utf-8") as out, tempfile.TemporaryFile("w+", encoding="utf-8") as err:
        process = subprocess.Popen(command, cwd=workdir, env=env, stdin=subprocess.DEVNULL,
                                   stdout=out, stderr=err, start_new_session=True)
        try:
            process.wait(timeout)
        except subprocess.TimeoutExpired:
            stop(process)
            process.wait()
            return None, f"timeout after {timeout:g}s"
        except KeyboardInterrupt:
            stop(process)
            raise
        out.seek(0)
        err.seek(0)
        text, errors = out.read(), err.read()
    try:
        payload = json.loads(text)
        if not isinstance(payload, dict):
            raise ValueError
    except ValueError:
        detail = (errors.strip() or text.strip())[-300:]
        return None, f"non-JSON output (exit {process.returncode}): {detail}"
    if payload.get("is_error") or process.returncode:
        return payload, f"error (exit {process.returncode}): {str(payload.get('result'))[:300]}"
    return payload, None


def grade(task, workdir):
    check = EVALS / "tasks" / task / "check.py"
    try:
        result = subprocess.run([sys.executable, "-I", "-B", str(check), str(workdir)],
                                capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return False, "check timed out"
    lines = (result.stdout.strip() or result.stderr.strip()).splitlines()
    return result.returncode == 0, lines[-1] if lines else "no detail"


def total_tokens(model_usage):
    """Tokens of every model, helpers included; None when any count is not reported."""
    if not model_usage or any(model.get(key) is None for model in model_usage.values() for key in TOKEN_KEYS):
        return None
    return sum(model[key] for model in model_usage.values() for key in TOKEN_KEYS)


def team_note(arm, helpers):
    if arm == "team" and helpers == 0:
        return "team not used"
    if arm == "team" and helpers is None:
        return "team use unknown"
    if arm == "solo" and helpers:
        return "solo used helpers"
    return None


def make_record(task, arm, run_number, payload, error):
    payload = payload or {}
    record = {"task": task, "arm": arm, "run": run_number, "error": error}
    record.update({key: payload.get(key) for key in RECORDED})
    denials = payload.get("permission_denials")
    record["permission_denials"] = None if denials is None else len(denials)
    record["tokens"] = total_tokens(record["modelUsage"])
    record["helpers"] = (record["subagent_stats"] or {}).get("spawned")
    record["note"] = team_note(arm, record["helpers"])
    return record


def run_one(claude, task, arm, run_number, args):
    with tempfile.TemporaryDirectory(prefix="opus-eval-") as workdir:
        prepare(task, workdir)
        command = build_command(claude, task, arm, args.max_budget_usd)
        started = time.monotonic()
        payload, error = run_claude(command, workdir, args.timeout)
        record = make_record(task, arm, run_number, payload, error)
        record["wall_seconds"] = round(time.monotonic() - started, 1)
        record["passed"], record["check"] = grade(task, workdir)
    return record


def plan(tasks, arms, runs):
    """Every (task, arm, run), swapping which arm goes first on alternate tasks and runs."""
    return [(task, arm, number) for index, task in enumerate(tasks) for number in range(1, runs + 1)
            for arm in (arms if (index + number) % 2 else arms[::-1])]


def shown(value, pattern="{}"):
    return "n/a" if value is None else pattern.format(value)


def minutes(duration_ms):
    return None if duration_ms is None else duration_ms / 60000


def summed(records, key, pattern):
    values = [record[key] for record in records if record[key] is not None]
    if not values:
        return "n/a"
    partial = "" if len(values) == len(records) else f" ({len(values)} of {len(records)} runs)"
    return pattern.format(sum(values)) + partial


def summary(records):
    lines = ["| Task | Arm | Run | Pass | Cost (USD) | Minutes | Tokens | Helpers | Notes |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in records:
        notes = "; ".join(text for text in (r["note"], r["error"], None if r["passed"] else r["check"]) if text)
        cells = (r["task"], r["arm"], r["run"], "error" if r["error"] else "yes" if r["passed"] else "no",
                 shown(r["total_cost_usd"], "{:.2f}"), shown(minutes(r["duration_ms"]), "{:.1f}"),
                 shown(r["tokens"], "{:,}"), shown(r["helpers"]), " ".join(notes.split()).replace("|", "/")[:160])
        lines.append("| " + " | ".join(str(cell) for cell in cells) + " |")
    lines += ["", "| Arm | Passed | Cost (USD) | Minutes | Tokens | Helpers |", "| --- | --- | --- | --- | --- | --- |"]
    for arm in ARMS:
        rows = [dict(r, minutes=minutes(r["duration_ms"])) for r in records if r["arm"] == arm]
        if rows:
            graded = [r for r in rows if not r["error"]]
            errors = len(rows) - len(graded)
            passed = f"{sum(r['passed'] for r in graded)}/{len(graded)}"
            if errors:
                passed += f", {errors} error{'s' if errors > 1 else ''}"
            lines.append(f"| {arm} | {passed} | {summed(rows, 'total_cost_usd', '{:.2f}')} "
                         f"| {summed(rows, 'minutes', '{:.1f}')} | {summed(rows, 'tokens', '{:,}')} | {summed(rows, 'helpers', '{}')} |")
    lines += ["", "Tokens include cache reads and writes. A few runs of three small tasks do not show which arm is better."]
    return "\n".join(lines)


def is_fatal(record):
    """True for a sign-in, usage limit or rate limit error."""
    error = record["error"]
    return bool(error) and (record["api_error_status"] in (401, 429) or bool(FATAL.search(error)))


def save(path, settings, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"settings": settings, "runs": records}, indent=2) + "\n", encoding="utf-8")


def names_from(allowed):
    def parse(text):
        names = [name.strip() for name in text.split(",") if name.strip()]
        if not names or set(names) - set(allowed):
            raise argparse.ArgumentTypeError(f"choose from {', '.join(allowed)}")
        return list(dict.fromkeys(names))
    return parse


def positive(kind):
    def parse(text):
        value = kind(text)
        if not value > 0:
            raise argparse.ArgumentTypeError("must be greater than 0")
        return value
    return parse


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=positive(int), default=1)
    parser.add_argument("--tasks", type=names_from(TASKS), default=list(TASKS))
    parser.add_argument("--arms", type=names_from(ARMS), default=list(ARMS))
    parser.add_argument("--max-budget-usd", type=positive(float), default=3, help="limit per run")
    parser.add_argument("--timeout", type=positive(float), default=1800, help="seconds per run")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--yes", action="store_true", help="accept the usage and budget")
    parser.add_argument("--out", type=Path)
    return parser.parse_args(argv)


def check_installed(home):
    """Return {file: sha256} of the installed team, or stop if it is not this repository's."""
    hashes, wrong = {}, []
    for source in (REPO/path for path in MANAGED):
        name = source.relative_to(REPO).as_posix()
        try:
            installed = (home / name).read_bytes()
        except FileNotFoundError:
            wrong.append(f"{name} (missing)")
            continue
        if installed != source.read_bytes():
            wrong.append(f"{name} (different)")
        hashes[name] = hashlib.sha256(installed).hexdigest()
    if wrong:
        sys.exit(f"The opus-team in {home} does not match this repository: {', '.join(wrong)}. "
                 "Run install.py first.")
    return hashes


def preflight(args):
    """Return the claude program and installed hashes, or stop with why a run cannot start."""
    claude = shutil.which("claude")
    if not claude:
        sys.exit("The claude command was not found on PATH.")
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    return claude, check_installed(home) if "team" in args.arms else None


def main(argv=None):
    args = parse_args(argv)
    runs = plan(args.tasks, args.arms, args.runs)
    print(f"{len(runs)} runs on your own Claude usage. Budget limit: "
          f"${len(runs) * args.max_budget_usd:.2f} ({len(runs)} x ${args.max_budget_usd:.2f}). "
          "One run may go slightly over.")
    if args.dry_run:
        for task, arm, number in runs:
            print(f"Would run {task} / {arm} / run {number}")
        return 0
    if not args.yes:
        print("Nothing was run. Add --yes to start, or --dry-run to see the plan.")
        return 2
    claude, installed = preflight(args)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = args.out or EVALS / "results" / f"{stamp}.json"
    settings = {"runs": args.runs, "tasks": args.tasks, "arms": args.arms,
                "max_budget_usd": args.max_budget_usd, "timeout": args.timeout, "installed": installed}
    records, code = [], 0
    for task, arm, number in runs:
        print(f"Running {task} / {arm} / run {number} ...", flush=True)
        records.append(run_one(claude, task, arm, number, args))
        if is_fatal(records[-1]):
            settings["stopped_early"] = records[-1]["error"]
            code = 1
        save(out, settings, records)
        if code:
            print(f"Stopped early after {len(records)} of {len(runs)} runs: {records[-1]['error']}")
            break
    print(f"\n{summary(records)}\n\nDetails: {out}")
    return code


if __name__ == "__main__":
    sys.exit(main())
