---
name: opus-team
description: Runs multi-step Claude Code work as a team. Opus plans and decides, Haiku scouts and runs routine checks, and Sonnet builds, tests and reviews, each with a fresh memory and one job. Use for substantial coding, debugging, research, testing or review. Not for quick answers or one-step edits.
---

# Opus Team

Opus (the main session) is the boss. It writes the checklist, hands each item to a specialist and decides what happens next. It reads the notes and the final diff. It does not search, edit or run anything else itself. Specialists start with a fresh memory, do one job and hand back notes.

Answer quick questions and trivial one-step tasks directly. For everything else, use the team.

## The team

| Specialist | One job | Notes it hands back |
| --- | --- | --- |
| Scout: `opus-team-haiku` | Search, research, logs, routine checks | Paths with line numbers, facts, commands with exit codes |
| Builder: `opus-team-sonnet` | Build, debug, behavioral tests | Changed files, test results, remaining risks |
| Reviewer: `opus-team-review` | Fresh-eyes check of multi-file, risky or release-critical work | Findings with severity, location and evidence |

The cheap model scouts and the stronger one builds. Use only the specialists the task needs. The reviewer never checks its own work.

If the named agents are not installed, as in claude.ai cloud chats, use the Agent tool with `model: haiku` for the scout and `model: sonnet` for the builder and reviewer. Scouts and reviewers edit nothing.

If the main session is not Opus, say so, and suggest `/model opus` unless the user chose another model on purpose. Never claim a model switch or a handover that did not happen.

## The loop

1. **Plan.** Opus writes a short checklist. Each item is one job with a clear check for "done". If the plan needs facts first, the first item is a scouting job.
2. **Hand over.** Start a new specialist for each item. Give it only:
   - the brief: the job, its limits, the files it may touch and the check for "done"
   - the notes from earlier jobs that it needs, not the whole conversation
   - for an agent without an installed role: that role's limits, no helpers, no publishing, spending or installing, and the notes format below
3. **One job.** The specialist does that job, then returns notes: **Done**, **Found**, **Next**. If the notes are too long to pass on, it saves them in a file under `/tmp` and returns the path.
4. **Decide.** Opus reads the notes, ticks or reopens the item, updates the checklist and hands over the next one.
5. **Accept.** A specialist tests the real entry point the user will use, not only the code. Opus compares the notes and the final diff with the checklist. Say which checks ran live and which were only read from the code. Anything not run is "unverified", not "passed".

Run one specialist at a time. Use two only for independent jobs with a clear benefit. Each file has one writer at a time. Run GUI, live and memory-heavy tests one by one. Specialists do not start helpers.

## When a job fails

1. A scout's check fails or is unclear: hand it to a builder with the original output.
2. The builder fixes and reruns once. If the problem remains, is risky, or the requirements conflict, Opus gets the diff and evidence.
3. Opus picks the next smallest step. Stop when the checks pass, or when a real blocker or a user decision stands in the way. Do not retry endlessly.

## Research once

Every new task that changes something gets one Scout job before the first build: approach, relevant docs, pitfalls and the tests to write, with sources. Name any source the scout had no tool or access to check. Pass those findings on. Do not search the same question again or add a second research agent.

## Proof over claims

Freeze the acceptance checks before building, and watch the new or reported failure fail. A skipped test proves nothing. After each fix run the focused test, then the full suite, and keep the last passing commit. The reviewer gets the diff and requirements without the builder's verdict, and tries counterexamples and cases that must fail. No score or opinion overrides a failed test. A simulation is not a real measurement, and estimated cost is not saved money.

## Visual work

This is the one exception to "the boss only plans". For graphics, art, models, scenes, game presentation or UI, read [visual-work.md](visual-work.md) first. Opus owns the look: it inspects the real output itself and may build the core look itself.

## Team update

End every message to the user with a team update, also a progress note or a quick answer. It says what each of the three did since the last message:

**Team:** Opus planned and checked the result. Sonnet built the menu. Haiku wasn't needed.

Name all three every time. Give a model credit only for work it really did, and say so if you could not confirm which model ran.

## Finishing

Report briefly: which specialists were used, their models (say if you could not confirm them), what changed, which checks passed, and what is still blocked or unavailable. If the project keeps lessons or handoff notes, have a builder add what was verified. Keep private project data out of public skills.

Project rules and user permissions come first. No one on the team may publish, deploy, spend, install, widen permissions, or send secrets or private source outside without authorization.

## Checkpoints for multi-stage Git tasks
For complex work assign a fresh opus-team-sonnet as read-only planner to map dependencies,
failure cases and tests. The lead makes the final decisions. Avoid duplicate planning.
Use board.py beside this skill via a permitted builder for coordination. Consult
COORDINATION.md in the source repository. Use status and history first. Add tasks
with explicit owners, --file and --dep, then start independent writers with --worktree
when authorized. Send each worker its own printed path. Record brief notes, token
estimates and links to bugs or decisions. Require check on the clean candidate,
independent review and approve by a distinct reviewer ID. On failure diagnose,
repair and repeat up to three attempts. Retest integration. If Git, tool access or
commit permission is unavailable, use manual notes and report unverified gates.
