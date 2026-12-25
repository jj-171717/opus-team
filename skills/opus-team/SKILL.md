---
name: opus-team
description: Route multi-step Claude Code work through Opus as lead, Haiku for discovery and mechanical checks, and Sonnet for implementation and verification. Use for substantial coding, debugging, research, testing, and review.
---

# Opus Team

Default for substantial work. Handle quick answers and trivial one-step tasks directly.
Opus is the lead: understand the goal, decide scope, sequence dependencies, set acceptance checks, and make the final decision. Use native Claude Code subagents rather than extra terminal sessions or API calls.

| Stage | Owner | Deliverable |
| --- | --- | --- |
| Plan | Opus (main session) | Short acceptance checks and task boundaries |
| Search | `opus-team-haiku` | Relevant paths, facts, commands or logs; no broad rereads |
| Edit | `opus-team-sonnet` | Scoped implementation and targeted tests |
| Test | `opus-team-haiku` for routine checks; `opus-team-sonnet` for behavioral or failing tests | Actual results, exit codes, blockers |
| Review | `opus-team-review` (Sonnet), then Opus | Independent findings and final acceptance |

Use the named agents with their model aliases. Do not silently override them. If this session is not running Opus, ask to switch using /model opus or report that the lead model cannot be verified; do not pretend you switched. Avoid extra agents if delegation would cost more than doing the small task directly.
Give a worker a compact packet: goal, relevant files/constraints, permitted actions, acceptance checks, and expected return. Reuse an existing worker for a related follow-up if it saves context; avoid giving each worker the entire conversation. Keep at most two workers active by default, and one writer per file or shared state. Run GUI, live integration, and other scarce-resource tests serially. Project rules and user permissions take precedence. No agent may expand permissions, spend, publish or deploy without applicable authorization.

## Escalation
1. If Haiku's check fails or evidence is ambiguous, ask Sonnet to investigate, with the original output.
2. Sonnet may fix and rerun a confirmed issue once. If it persists, the failure is risky, or requirements conflict, return the diff and evidence to Opus for a decision.
3. Opus decides the next smallest action; never spin through indefinite retries or add a fourth model. Stop when checks pass, a real resource/permission blocker prevents progress, or further effort needs user input.

Keep stable instructions and shared context concise to benefit from available prompt caching. Avoid promises of cache hits or savings. Return only useful evidence; do not duplicate long logs. For every substantial delivery, Opus verifies the changed behavior against the acceptance checks. Mark unrun checks as unverified, not passed. Report succinctly: roles used, changes, verified tests, remaining blockers. If any worker was unavailable, say so instead of inventing a delegation. Never send secrets or private source to an external service or repository without authorization.
