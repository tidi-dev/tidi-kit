# _(Product name)_

_(One paragraph: what the product is, who uses it, where it runs.)_

- **Requirements:** the plan in `plans/_(folder)_/`: `plan.md` (Global Constraints, Review Focus, phases)
  and `design.md` (the technical design; it wins over `BLUEPRINT.md`). This file doesn't repeat them.
- **UI rules:** `DESIGN.md`.
- **Business context:** `BLUEPRINT.md` at the repo root (answers collected by the `blueprint-gate` skill).

## Stack

_(Framework, language, styling, data layer, auth, tests, CI/CD, hosting. Pinned versions and why.)_

## Commands

<!-- Exact scripts. The agents, /commit and /guard run these; write a planned command even if Phase 1 hasn't
     created it yet. Delete rows the project doesn't have. -->

| Purpose | Command |
|---|---|
| Install | _( )_ |
| Dev server | _( )_ |
| Lint | _( )_ |
| Lint auto-fix (on the touched files) | _( )_ |
| Type check | _( )_ |
| Unit tests | _( )_ |
| Integration tests | _( )_ |
| End-to-end tests (last step only; run the spec files for the changed UI, never the whole suite) | _( )_ |
| Build | _( )_ |
| Other guards (bundle size, production config, …) | _( )_ |

## Architecture

<!-- Where things live, one line each: routes and pages, mutations, authorization, domain logic, data
     access, validation schemas, tests. -->

## Data layer

<!-- Paths that count as the data layer (for /guard's data-layer brief), the database engine, how migrations
     are made and applied, and which database commands are local-only. Delete if there is no database. -->

## Rules for simplify and review

### Never change in a simplification (recommend instead)

- _(for example: SQL text, schema and migrations; route paths; public API and action names and their result
  shapes; validation inputs; UI copy; test expectations)_

### House rules to verify in review

- _(project-specific rules: scoping, security, performance budgets, units, copy)_

## Workflow

- **Branches:** a new branch and a PR into `main` for every change; never push to `main`.
  _(Say whether merging deploys.)_
- **Commits:** conventional commits (`feat:`, `fix:`, …), in English, with no AI attribution lines.
- **Plans:** new work starts with `/make` (or `/kickoff` for a new project). Implement with
  `nextjs-fe-developer`, one task per agent, with independent tasks (`Depends on` met) in parallel; no review between phases (the guard-phase is the only review). No e2e or Playwright after a phase: it runs once, in the plan's `test-phase`, on the named specs only. The plan's last phase is the `guard-phase` (`tailor` simplifies, then `tailor` and `codex-reviewer` review in parallel and the main session reconciles them).
- **Ask before:**
  - _(the remote commands: deploys, remote database, secrets, cloud CLIs)_;
  - `git push`;
  - GitHub write commands.

## Secrets

- _(The secret files and variables, by name only, for example `.env.local` and `.dev.vars`.)_ Never read,
  print or commit them. Only `*.example` files are committed.
