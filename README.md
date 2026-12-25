# Opus Team

A Claude Code skill and three native worker definitions for cost-conscious orchestration. Opus plans and decides, Haiku searches and checks, Sonnet implements and reviews. A failure moves to the next appropriate tier rather than automatically running everything on the most expensive model.

## Install

Requires Python 3 and Claude Code with custom subagents. Review the files, then from this repository:

```sh
python3 install.py --dry-run
python3 install.py
```

This installs the skill and workers in the user-level Claude Code configuration, appends a narrowly scoped instruction block to your existing `CLAUDE.md`, and sets the default session model to `opus`. It keeps unrelated settings, backs up files it changes, and refuses to overwrite a differently configured skill or agent. Use `--keep-model` to leave your current model setting unchanged, or `--claude-dir PATH` for a nonstandard configuration directory.

Restart/open Claude Code after installation. Run `/model` to confirm Opus, `/agents` to confirm the worker definitions, and `/opus-team` to explicitly invoke the workflow. For a meaningful live smoke test, ask Claude Code to locate a symbol, propose a small testable change, and review it; inspect `/tasks` while the workers run to verify their assigned model families. Do not run that test on a production checkout. Project, organization, environment or CLI model overrides may take precedence. Existing running chats may need to restart or switch their model. This does not change Claude.ai web chats or cloud sessions on other machines.

The workflow is instruction-driven, not a hard model-enforcement hook or API-cost guarantee. It uses Claude Code's existing subscription/provider and respects its usage limits; it does not obtain extra quota or enable pay-as-you-go. It avoids unnecessary subagents for trivial work. Actual caching and costs depend on the provider and workload.

## Official documentation

- [Claude Code skills](https://code.claude.com/docs/en/skills)
- [Custom subagents](https://code.claude.com/docs/en/sub-agents)
- [Settings and precedence](https://code.claude.com/docs/en/settings)
- [Memory and project instructions](https://code.claude.com/docs/en/memory)

No affiliation with Anthropic. Model aliases resolve according to the installed Claude Code version and provider.

## v1.1 improvements

Only necessary stages are delegated; one worker by default, with parallelism reserved for independent work. The installer records hashes for safe upgrades, preserves customized files, and rolls back already-written files if a later write fails. Backups remain available for recovery.

Run the installer regression suite with `python3 -m unittest discover -s tests -v`. Check /tasks for actual worker models; forced subagent-model or project overrides can change routing.
