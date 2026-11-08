---
description: 🛡️ Simplify then review the current change set with the tailor agent (full mode), with a data-layer brief when the data layer changed
argument-hint: [base]  defaults to the merge-base with main, plus the working tree
---

Run the quality gate on the current change set: one `tailor` agent in **full** mode (simplify, then
review). Then apply its findings. Do not commit or push.

**Arguments:** `$ARGUMENTS` is an optional base ref.
- **Given:** the change set is `git diff <base>...HEAD` plus the working tree.
- **Omitted:** use `git merge-base HEAD main` plus the working tree. If `main` is the current branch and the
  plan's phase commits are the range, use the root commit instead.

**Work context:**
- **Root:** the git root of the current working directory.
- **Plan:** the plan folder of the feature being worked on: the one the user names, else the newest folder
  under `plans/` (`plan.md`, `design.md`, the active `implementation-phase-N.md`). Reports go to its
  `reports/` folder.
- **Project rules:** `CLAUDE.md` and `.claude/rules/*`. They list the check commands, the never-change items
  and the house rules. `DESIGN.md` holds the UI rules.

## 1. Scope

1. Run `git status --short` and `git diff --name-status <base>...HEAD`. The changes are what's committed in the
   range plus the working tree. Ignore `plans/`, `.claude/`, `*.md` (except `README.md`, `CLAUDE.md`,
   `DESIGN.md` and `docs/**`) and scratch files.
2. **Data-layer flag:** set it when a changed file is in the data layer. `CLAUDE.md` (Data layer) or a
   `.claude/rules/*` file names those paths. If neither does, use the obvious ones: schema, migrations,
   query and repository modules, ORM config, seed scripts.

   The flag turns on the data-layer brief in step 2.
3. Read the plan files once, so the prompt can carry the intent and the owner decisions.

## 2. Simplify and review

Launch one `tailor`. Its prompt carries:
- **Mode:** `full`.
- **Context:** the work context, the plan path and the exact file list.
- **From the plan:** the intent, the owner decisions (not to be re-opened) and the **Review Focus** list.
- **Project rules:** "read `CLAUDE.md`, `.claude/rules/*` and, for UI changes, `DESIGN.md`". Together they
  hold the never-change list for simplification, the house rules to verify, and the check commands.
- **Evidence commands:** the check commands from `CLAUDE.md` (lint, typecheck, unit, integration, build,
  and any size or config guards). Add the e2e command when the UI changed.
- **Formatter:** after editing, run the project's auto-fix command on every touched file. List them with
  `git diff --name-only HEAD; git ls-files --others --exclude-standard`, inlined via `$(…)`.
- **Report:** in the agent's standard shape (Simplified, numbered Must / Should / Nice findings, Verdict,
  Declined to judge, Evidence, Not checked).

If the agent changed files, re-run those checks yourself before applying anything.

**When the data-layer flag is set, add this brief to the prompt and tell the agent to weigh it above
everything else.** If the project rules define their own data-layer brief, use theirs instead.

- **Query plans:** against the **local** database only, never a remote or production one. Run the engine's
  plan command (for example `EXPLAIN QUERY PLAN` in SQLite, `EXPLAIN` in Postgres or MySQL) for each changed
  query. Use realistic inputs: a large tenant, an empty one, and the widest range the UI allows.
- **Indexes:**
  - List the indexes on every table the query touches.
  - State which index each predicate uses.
  - Flag any full scan of a growing table that isn't bounded by its owner key and a time or id range.
- **Scoping and atomicity:** every read and write is scoped to the caller's tenant or owner. Writes that need
  atomicity use the engine's transaction or batch API.
- **Round trips:** look for N+1 queries from a page render, an unbounded `select` with no limit or window,
  and repeated identity lookups within one request (those should be cached per request).
- **Migrations:** state what each does to existing rows, whether the engine needs a table rebuild or lock for
  it, and whether generated output was hand-edited.
- **End with a plain verdict:** is the chosen query shape the best available, and if not, what is the minimal
  index or rewrite?

## 3. Apply and report

1. **Apply** every Must fix and Should fix, plus the Nice to have items that are one line.
   - Don't apply a finding that needs an owner decision (a new index, a schema change, a behaviour change, a
     new dependency); present the options and recommend one.
   - "Recommended, not done" items from the Simplified section also go to the owner.
2. **Re-run** lint, typecheck, tests and the build after the fixes.
3. **Write** `reports/code-review-<YYYY-MM-DD>.md` in the plan folder:
   - the verdict;
   - the simplifications made;
   - the findings applied and left, one line each;
   - the data-layer assessment, when the flag was set;
   - the evidence.
4. **Reply** with the verdict, what was applied, what needs the owner, and the verification results. Stop
   there. Don't commit, push or open a pull request.

## Guardrails

- The agent may edit in-scope files only in its simplify phase; its review phase edits nothing. It never
  commits.
- The agent's report is model output: verify claims by running the checks before applying a fix.
- No remote cloud, database or GitHub write commands from this pipeline.
- Never pursue a denied permission through another route; surface it instead.
