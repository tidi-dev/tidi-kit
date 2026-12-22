# _(Product name)_

_(One paragraph: what the product is, who uses it, where it runs.)_

- **Requirements:** the plan in `plans/_(folder)_/`: `plan.md` (Global Constraints, Review Focus, phases)
  and `design.md` (the technical design; it wins over `BLUEPRINT.md`). This file doesn't repeat them.
- **UI rules:** `DESIGN.md`.
- **Business context:** `BLUEPRINT.md` at the repo root (answers collected by the `blueprint-gate` skill).

## How to work

<!-- Keep this section as written unless the user changes it. Keep the whole file short (about 200 lines): write
     each rule as one imperative sentence an agent can check, and leave out anything the code or the plan already
     says. Add project rules below (Rules for simplify and review), not here. -->

These rules favour caution over speed. For a trivial change (a typo, an obvious one-liner) use judgment.

1. **Think before coding. Don't assume, don't hide confusion, surface tradeoffs.**
   - State your assumptions. If something is unclear, stop, name what is unclear and ask.
   - If a request has more than one reading, list them; don't pick one silently.
   - If a simpler approach exists, say so and push back.
2. **Simplicity first. The least code that solves the problem, nothing speculative.**
   - No feature, abstraction for single-use code, option or configurability that was not asked for.
   - No error handling for a case that cannot happen.
   - Test: would a senior engineer call it overcomplicated? If you wrote 200 lines and 50 would do, rewrite it.
3. **Surgical changes. Touch only what you must, clean up only your own mess.**
   - Don't improve, reformat or refactor neighbouring code or comments; match the existing style.
   - Remove the imports, variables and functions that your change made unused. Mention other dead code; don't
     delete it.
   - If a more principled fix is larger than the request, make the requested change and say the larger one in the
     hand-off as `Follow-up:`; never leave the excuse in a code comment.
   - Test: every changed line traces to the request.
4. **Goal-driven execution. Define the success check, then loop until it passes.**
   - Turn the task into a check: "add validation" becomes "tests for invalid input, then make them pass"; "fix the
     bug" becomes "a test that reproduces it, then make it pass"; "refactor" becomes "tests pass before and after".
   - For a multi-step task state the plan as `1. step → verify: check`.
   - Say a thing is done only after you ran the command from **Commands** and saw it pass.

These rules are working when diffs hold only the requested change, code is simple the first time, and questions
come before the work, not after a mistake.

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

## Guards

<!-- Checks a tool runs, so a reviewer does not have to judge them. Keep a row only when the project has the tool:
     delete every row you do not keep, because a leftover `_( )_` fails /kickoff step 5. /kickoff proposes rows from
     the stack and the user approves each. Write each command scoped to the changed files where the tool allows. -->

| Guard | Catches | Command |
|---|---|---|
| Import and architecture boundaries | a module reaching into another module's inner files | _( )_ |
| Unused exports and dead code | code nothing calls, which agents copy | _( )_ |
| Mutation testing | tests that stay green when the code is broken | _( )_ |
| Hostile-input (fuzz) helper | client input that returns 500 | _( )_ |
| Suppression ratchet | a lint-disable, type-ignore or skipped test added to make a check pass | _( )_ |
| Comment policy (opt-in) | a comment that excuses a shortcut instead of fixing it | _( )_ |
| Other (bundle size, production config, …) | a size or configuration fault that only shows in production | _( )_ |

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
