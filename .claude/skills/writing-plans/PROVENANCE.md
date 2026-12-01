# Provenance: writing-plans

- **Upstream:** https://github.com/obra/superpowers, `skills/writing-plans/`.
- **Commit:** `2ce8aa15d05bd57213e6f746f953aafb7ded7a8b` (2026-10-21, v7.0.1).
- **License:** MIT, Copyright (c) 2025 Jesse Vincent.

## Local edits

- Plan location changed from `docs/superpowers/plans/<date>-<name>.md` to this repo's `plans/<YYMMDD-HHMM>-<name>/` folder convention.
- "Frequent commits" and the worktree note removed.
- The required-sub-skill header line and the whole "Execution Handoff" section (subagent-driven-development / executing-plans) replaced with: ask for explicit approval, then implement in-session with the project's implementer agent (`nextjs-fe-developer` for React/Next.js), with no review between phases (only the plan's guard-phase reviews).
- The `.claude/rules/primary-workflow.md` and `.claude/rules/documentation-management.md` references were dropped.
- tidi-kit: a **Templates** paragraph pointing at the local `templates/` folder (`plan.md`, `design.md`, `implementation-phase-N.md`, `decisions-log.md`, `spike-results.md`).
- tidi-kit 1.0.1: the "Plan Document Header" and "Task Structure" example blocks (with their Python/pytest sample and per-file `git add`) were replaced by a "Plan Documents" section that points to `templates/`. Guidance for each section is kept in prose. Commit steps defer staging to the project's commit rules.
- Approval is recorded in the plan's `**Status:**` line, and a calling command such as `/kickoff` takes over after approval instead of implementing.

## Upstream skills deliberately not installed

From the same Superpowers commit: `using-superpowers` and its SessionStart hook (injects a mandatory-skill preamble that conflicts with `.claude/rules`); `executing-plans` and `subagent-driven-development` ("do not pause to check in" posture); `diagnosing-superpowers` (reads session transcripts, creates GitHub issues); `requesting-code-review` and `receiving-code-review` (covered by the local `tailor` agent); `using-git-worktrees`, `finishing-a-development-branch`, `dispatching-parallel-agents`.
