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
Give a worker a compact packet: goal, relevant files/constraints, permitted actions, acceptance checks, and expected return. Reuse an existing worker for a related follow-up if it saves context; avoid giving each worker the entire conversation. Keep one worker active by default; use two only for independent tasks with a clear benefit. Give each file or shared state exactly one writer. Run GUI, live integration, and other scarce-resource tests serially. Project rules and user permissions take precedence. No agent may expand permissions, spend, publish or deploy without applicable authorization.

## Route only the work that is necessary
Search-only tasks use Haiku; scoped edits use Sonnet with testing evidence. Independent review is warranted for multi-file, risky, or release-critical changes, not every small fix. Do not run every stage of the table automatically. Check the actual worker model via /tasks when available; environment or project overrides may change it.

## Visual and creative quality gate

For visual-first work (graphics, art, models, scenes, game presentation, or UI), Opus owns taste and creative direction directly. Prefer a single lead when creative cohesion is the main task and delegation would fragment it. Use a worker only for a bounded, clearly specified implementation or verification task.

- Before assigning assets, inspect references or existing renders and choose a coherent silhouette, proportions, palette, materials, lighting, composition, and target device. Write a compact visual brief with concrete acceptance examples; avoid sending workers a list of effects without a design goal.
- Sonnet implements the assets/code against that brief. Haiku measures technical quality, paths, render budgets and regressions, not artistic merit. Do not equate checklists or feature counts with a beautiful result.
- Opus personally inspects actual output at representative viewpoints and at the user's intended display sizes, including hero assets, scene depth, edge cases and readability. Compare before/after under similar conditions. If the result is weak, choose the highest-impact change and give one precise refinement brief; keep the prior version if the revision is worse.
- Keep functional test scores separate from visual judgments, label approximation versus native rendering, and distinguish mocked renders from live user-device evidence. User feedback overrides subjective preferences; do not claim a visual win or cost saving without evidence.

## Benchmark evidence (not a promise)

The [Astra Team racing benchmark](https://github.com/jj-171717/astra-team/blob/main/stormline-benchmark.md) found equal functional checklist results but human feedback favored the single lead's graphics. This creative-direction rule is a precaution learned from the Codex experiment, not evidence that Claude has the same result or that Opus/Sonnet/Haiku have been benchmarked. Test Claude separately, record actual models and evidence, and never assume a savings or quality advantage across providers.

## Escalation
1. If Haiku's check fails or evidence is ambiguous, ask Sonnet to investigate, with the original output.
2. Sonnet may fix and rerun a confirmed issue once. If it persists, the failure is risky, or requirements conflict, return the diff and evidence to Opus for a decision.
3. Opus decides the next smallest action; never spin through indefinite retries or add a fourth model. Stop when checks pass, a real resource/permission blocker prevents progress, or further effort needs user input.

Keep stable instructions and shared context concise to benefit from available prompt caching. Avoid promises of cache hits or savings. Return only useful evidence; do not duplicate long logs. For every substantial delivery, Opus verifies the changed behavior against the acceptance checks. Mark unrun checks as unverified, not passed. Report succinctly: roles used, changes, verified tests, remaining blockers. If any worker was unavailable, say so instead of inventing a delegation. Never send secrets or private source to an external service or repository without authorization.

## Specialist orchestration and feedback loop

Opus is MAIN: maintain a compact task graph with IDs, dependencies, owners, scope, acceptance checks, status and evidence. Dispatch ready tasks only. Specialists are assignments on existing native roles, not additional models.

| Specialist | Owner | Deliverable |
| --- | --- | --- |
| Planner / architect | Opus | Task graph and acceptance gates |
| Researcher | opus-team-haiku | Facts and source references |
| Developer / debugger | opus-team-sonnet | Scoped patch and regression checks |
| QA | opus-team-haiku for routine checks; opus-team-sonnet for behavioral checks | Actual test evidence |
| Independent reviewer / defensive security reviewer | opus-team-review | Correctness, permissions, dependencies and regressions |
| Integrator / learning owner | Opus | Acceptance and reusable lessons |

Lifecycle: plan → delegate → implement → test → fix → independently verify when warranted → integrate → learn. Each worker returns task ID, changed files, commands/results, blockers and next recommendation. MAIN updates the task graph on each handoff; failed checks reopen the task and block acceptance. Preserve existing concurrency and escalation limits; do not spawn every specialist for every task. Independent review must use a different worker from the author. Test real entry points after major changes where available; distinguish static checks from live tests.

### Shared learning and coding discipline

Maintain a compact project-local handoff and lessons record following existing project conventions. Record verified reusable lessons, evidence and applicability; distinguish hypotheses from proven rules. MAIN reads existing guidance before work and applies authorized skill improvements after meaningful findings. Never expose private project data or secrets in public skills. Preserve DRY, descriptive function and variable names that tell the logical story, and simple comments for non-obvious logic. For projects adopting the user's 15-line function rule, exclude standalone curly braces and do not sacrifice readability or correctness. Respect stricter project guidance.

This is instruction-driven orchestration, not a persistent agent service. Report unavailable native roles, unrun tests and unresolved blockers explicitly. No offensive operations, permission expansion or unauthorized publication.
