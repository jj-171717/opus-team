# Opus Team 4.0.0

A Claude Code skill and three helper agents that work like a small team:

- **Opus is the boss.** It writes a checklist, hands out each job and makes the final decision. It coordinates the work and owns the visual direction.
- **Haiku scouts.** The cheapest model searches and runs routine checks.
- **Sonnet builds.** A separate Sonnet reviews risky or multi-file work.
- **Every helper starts fresh.** It gets a brief and the notes from earlier jobs, does one job, and hands back its own notes.

## Browser games

See [the web-game pilot](skills/opus-team/WEB-GAMES.md) for a single-owner creative pass,
live browser checks and a blind rematch. It is separate from the Unity route.

## Research, testing and repair in 4.0.0

Every new team task starts with the existing scout. The planner maps 28 job
briefs onto the three native workers. A routine lookup uses the scout's answer
directly. The lead chooses only the work the task requires. Effort tiers guide
the brief. Native model settings stay in their existing agent files.

    S="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/opus-team"
    python3 -B "$S/roster.py" verify "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/agents"
    python3 -B "$S/team.py" plan bug --run order-12 --details

These commands check installed definitions and show a plan. The host launches
workers. Read the [research guide](skills/opus-team/RESEARCH.md) to record the handoff.
Use the same run ID for research, implementation and retries. Follow the
[repair procedure](skills/opus-team/TESTING.md) to pin the focused test and regression
suite. Each repair needs a new revision. Before delivery run
`python3 -B "$S/loop.py" verify SID` from the project root.

The [project board](skills/opus-team/COORDINATION.md) tracks dependencies, worktrees,
file ownership, decisions, approval and live status. Use `board.py status --watch`
for the local progress display. The board is shared across teams. The research,
usage, route and loop databases are separate. No background job runs.

A pass may use Eco, Balanced or Performance with estimated worker allowances
of 14k, 36k or 90k tokens. Use one 2,000-token claim per worker, including
the scout. If a measured matched Opus baseline exists, preview with
`--opus-usd BASELINE --estimate-usd ESTIMATE` and reserve with `--book KEY`.
Use a separate key for research. Only dispatch on a reservation or an explicit
unpriced dispatch. The 49% planning ceiling applies to all booked estimates
combined. It cannot enforce provider billing. Never infer prices from tokens.

See [evaluation](skills/opus-team/EVALUATION.md) for the separate performance target.
**Live quality and cost are unverified.** Run development checks from the
repository root using the reviewed [test plan](loop-tests.json).

## Install

Requires Python 3.11+ and Claude Code with custom subagents. Review the files, then from this repository:

```sh
python3 install.py --dry-run
python3 install.py
```

This installs the skill, the workers and a small safety hook in the user-level Claude Code configuration, appends a narrowly scoped instruction block to your existing `CLAUDE.md`, and sets the default session model to `opus`. It keeps unrelated settings, backs up files it changes, and refuses to overwrite a differently configured skill or agent. Use `--keep-model` to leave your current model setting unchanged, or `--claude-dir PATH` for a nonstandard configuration directory. With a nonstandard directory, also set `CLAUDE_CONFIG_DIR` to it, or the hook cannot be found.

Restart/open Claude Code after installation. Run `/model` to confirm Opus and `/opus-team` to explicitly invoke the workflow. For a meaningful live smoke test, ask Claude Code to locate a symbol, propose a small testable change, and review it; inspect `/tasks` while the workers run to verify their assigned model families. Do not run that test on a production checkout. Project, organization, environment or CLI model overrides may take precedence. Existing running chats may need to restart or switch their model. This does not change Claude.ai web chats or cloud sessions on other machines.

The workflow is instruction-driven, not a hard model-enforcement hook or API-cost guarantee. It uses Claude Code's existing subscription/provider and respects its usage limits; it does not obtain extra quota or enable pay-as-you-go. Quick requests use one scout. Actual caching and costs depend on the provider and workload.

## Official documentation

- [Claude Code skills](https://code.claude.com/docs/en/skills)
- [Custom subagents](https://code.claude.com/docs/en/sub-agents)
- [Settings and precedence](https://code.claude.com/docs/en/settings)
- [Memory and project instructions](https://code.claude.com/docs/en/memory)

No affiliation with Anthropic. Model aliases resolve according to the installed Claude Code version and provider.

## Read-only helpers

The scout and the reviewer have no edit tools, and a hook blocks common file-changing shell commands such as `rm`, `sed -i`, `git commit` and `>` redirects. Files under `/tmp` are allowed. This guards against accidents. It is not a security sandbox: a script or `python -c` can still write files. The hook needs `python3` on your PATH; without it, commands are not blocked.

## Does it save usage?

Not measured yet. [evals/](evals/README.md) compares the team with Opus working alone on three small tasks, and records cost, tokens, time and pass or fail. It uses your own Claude usage.

The [racing benchmarks](https://github.com/jj-171717/astra-team#racing-benchmarks) tested Astra Team in Codex, not this skill. The owner preferred the solo graphics in the first round and the team graphics in the rematch.

## Tests and upgrades

```sh
python3 -B -m unittest discover -s tests -v
python3 -B -m unittest discover -s skills/opus-team -v
```

The installer recognizes earlier versions, including the claude.ai copy, keeps files you customized, backs up what it changes, and rolls back if a write fails. Check `/tasks` while helpers run to see their actual models.

## Project coordination

See [the local board guide](skills/opus-team/COORDINATION.md) for worktrees, checkpoints, live status and independent acceptance.
