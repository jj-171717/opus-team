# Team vs solo

Runs the same three tasks with the Opus Team skill and with Opus alone, then grades each result with a check the agent is not given.

| Task | What it asks for |
| --- | --- |
| `bug` | Fix a bug described only by its symptom, in a package whose tests pass |
| `feature` | Add two command line options, with docs and tests |
| `search` | Find five exact facts in a generated 300-file codebase and its logs |

Install the skill first (`python3 install.py`) and sign in to Claude Code. Then:

```sh
python3 evals/run.py --dry-run
python3 evals/run.py --yes
python3 evals/run.py --yes --runs 3 --tasks bug,search --arms team,solo
```

**This spends your own Claude usage.** `--max-budget-usd` (default 3) is the budget limit for each run, so the defaults have a budget limit of $18. One run may go slightly over. `--timeout` (default 1800 seconds) limits each run. Results are saved to `evals/results/`.

Before a team run, the runner checks that the installed skill files, agents and hook are the same as this repository's. If one is missing or different it stops; run `python3 install.py`. Their sha256 hashes are saved with the results.

## Reading the result

- "N errors" counts runs that ended in an error, non-JSON output or a timeout. They are not counted as passed or failed tasks, but their reported cost and time are in the totals.
- A sign-in, usage limit or rate limit error stops the whole session. Finished runs are saved.

- "team not used" means the team run started no helper, so it did not test the team.
- "n/a" means Claude Code did not report the value.
- A few runs of small tasks cannot show which arm is better. Use several `--runs` and read the failures.

## Limits

- Runs use your own Claude Code settings, plugins and `CLAUDE.md` in both arms. The installer's `CLAUDE.md` block asks for the team by default; the solo arm overrides it in the prompt and by disallowing `Agent` and `Skill`.
- Runs use `acceptEdits` and may run `python3`, which can do anything your account can. That includes reading this folder, answers and all. Permissions are never bypassed.
- The hidden checks run the code the agent wrote, on your machine.
