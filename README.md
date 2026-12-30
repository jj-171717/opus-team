# Opus Team

A Claude Code skill and three helper agents that work like a small team:

- **Opus is the boss.** It writes a checklist, hands out each job and makes the final decision. It does not search, build or test itself, except for visual work, where it owns the look.
- **Haiku scouts.** The cheapest model searches and runs routine checks.
- **Sonnet builds.** A separate Sonnet reviews risky or multi-file work.
- **Every helper starts fresh.** It gets a brief and the notes from earlier jobs, does one job, and hands back its own notes.

## Install

Requires Python 3 and Claude Code with custom subagents. Review the files, then from this repository:

```sh
python3 install.py --dry-run
python3 install.py
```

This installs the skill, the workers and a small safety hook in the user-level Claude Code configuration, appends a narrowly scoped instruction block to your existing `CLAUDE.md`, and sets the default session model to `opus`. It keeps unrelated settings, backs up files it changes, and refuses to overwrite a differently configured skill or agent. Use `--keep-model` to leave your current model setting unchanged, or `--claude-dir PATH` for a nonstandard configuration directory. With a nonstandard directory, also set `CLAUDE_CONFIG_DIR` to it, or the hook cannot be found.

Restart/open Claude Code after installation. Run `/model` to confirm Opus and `/opus-team` to explicitly invoke the workflow. For a meaningful live smoke test, ask Claude Code to locate a symbol, propose a small testable change, and review it; inspect `/tasks` while the workers run to verify their assigned model families. Do not run that test on a production checkout. Project, organization, environment or CLI model overrides may take precedence. Existing running chats may need to restart or switch their model. This does not change Claude.ai web chats or cloud sessions on other machines.

The workflow is instruction-driven, not a hard model-enforcement hook or API-cost guarantee. It uses Claude Code's existing subscription/provider and respects its usage limits; it does not obtain extra quota or enable pay-as-you-go. It avoids unnecessary subagents for trivial work. Actual caching and costs depend on the provider and workload.

## Install as a plugin

In Claude Code on your computer:

```
/plugin marketplace add jj-171717/opus-team
/plugin install opus-team@opus-team
```

Cloud chats only get the plugin if it is added to your claude.ai account. If you uploaded an older copy of opus-team there, remove it to avoid duplicates. Likewise, if you already ran `install.py`, you will see the skill and helpers twice.

The plugin ships two hooks, which need `python3` on your PATH:

- **At session start** (also after `/clear` and compaction) it tells Claude to load the skill and to end every message with a `**Team:**` line.
- **When Claude stops**, a message that does not end with that line, naming Opus, Sonnet and Haiku, is sent back once so Claude can add it.

The limit: the check proves the line exists, not that it is true. Loading the skill is only an instruction, which Claude can miss.

`install.py` does **not** install these two hooks. In the other direction, Claude Code ignores the `hooks:` field of agents loaded from a plugin, so the shell guard under [Read-only helpers](#read-only-helpers) applies only with `install.py`. With the plugin alone, the scout and the reviewer can run file-changing shell commands.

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
python3 -m unittest discover -s tests -v
```

The installer recognizes earlier versions, including the claude.ai copy, keeps files you customized, backs up what it changes, and rolls back if a write fails. Check `/tasks` while helpers run to see their actual models.
