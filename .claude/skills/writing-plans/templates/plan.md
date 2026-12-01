# _(Product or feature)_ Implementation Plan

> Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** draft <!-- becomes "approved by the user on <YYYY-MM-DD>" at the approval gate -->

**Goal:** _(one sentence: what this builds, for whom, where it runs)_

**Architecture:** _(2–3 sentences on the approach: request flow, where logic, authorization and data access live)_

**Tech Stack:** _(key technologies and libraries, with major versions)_

**Spec:** `plans/<folder>/design.md` (wins over `BLUEPRINT.md` where they differ). Executors read both, plus `CLAUDE.md` and `DESIGN.md`.

## Global Constraints

<!-- The spec's project-wide requirements, one line each, exact values copied verbatim from the design.
     Every task's requirements implicitly include this section. -->

- Versions (checked _(date)_): _( )_. Pins and why: _( )_.
- Dependencies: nothing beyond this list without asking.
- Names and config: _(app, database, bindings, domains)_.
- Units and formats: _(times, dates, money, IDs)_.
- Copy rules: _(terms to use and avoid)_.
- UI: `DESIGN.md` (visual identity, project choices, accessibility baseline).
- Secrets: never printed, logged or committed.
- Remote actions (push, deploy, remote database, secrets): ask first.

## Review Focus

<!-- The five inputs or failure modes the spec implies but no task's tests exercise that are most likely to
     bite a real user, most likely first. Each names the input and the expected behaviour, and points to the
     task whose tests pin it. -->

1. **_( )_** — _( )_. → Phase _N_ Task _N_.

## Execution

Before Phase 1: `CLAUDE.md`, `DESIGN.md` and the tailored `nextjs-fe-developer` agent exist (`/kickoff` steps 5–6). Implement with `nextjs-fe-developer`. Tasks whose `Depends on` are met run in parallel (one agent each, never two on the same file); the others run one at a time. tick boxes as you go. **No review runs after a numbered phase:** a later phase may change what an earlier one built, so the only review is the `guard-phase`. **No e2e runs after a build phase.** The two closing phases are named, not numbered: `test-phase` (UI work only: the named e2e specs, once) and `guard-phase` (always last: `tailor` simplifies; then `tailor` in `review` mode and `codex-reviewer` run at the same time, independently; the main session reconciles them and fixes once; reports `reports/code-review-guard.md`, `reports/codex-review.md`, `reports/guard-reconcile.md`). Decisions made without the user go in `decisions-log.md`.

## Phases

<!-- Depends on: the phases this one really needs, or "none". Phases with no unmet dependency run in parallel
     (e.g. FE UI against the agreed API contract while BE builds the API). -->

| Phase | What | Depends on | Status | File |
|---|---|---|---|---|
| 1 | _( )_ | none | todo | [implementation-phase-1.md](implementation-phase-1.md) |
| test-phase | Targeted e2e (UI work only; delete the row otherwise) | all numbered phases | todo | [test-phase.md](test-phase.md) |
| guard-phase | simplify, then tailor + Codex review in parallel, reconcile, fix once (always last) | test-phase, or all numbered phases | todo | [guard-phase.md](guard-phase.md) |
