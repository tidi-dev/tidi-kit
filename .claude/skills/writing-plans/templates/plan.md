# _(Product or feature)_ Implementation Plan

> Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** draft <!-- becomes "approved by the user on <YYYY-MM-DD>" at the approval gate -->

**Goal:** _(one sentence: what this builds, for whom, where it runs)_

**Architecture:** _(2–3 sentences on the approach: request flow, where logic, authorization and data access live)_

**Tech Stack:** _(key technologies and libraries, with major versions)_

**Spec:** `plans/<folder>/design.md` (wins over `prompt.txt` where they differ). Executors read both, plus `CLAUDE.md` and `DESIGN.md`.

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

Before Phase 1: `CLAUDE.md`, `DESIGN.md` and the tailored `nextjs-fe-developer` agent exist (`/kickoff` steps 5–6). Implement with `nextjs-fe-developer`, one task at a time; after each phase, run the `tailor` agent in `review` mode and write its report to `reports/code-review-phase-<N>.md`; tick boxes as you go. Decisions made without the user go in `decisions-log.md`.

## Phases

| # | Phase | Status | File |
|---|---|---|---|
| 1 | _( )_ | todo | [implementation-phase-1.md](implementation-phase-1.md) |
