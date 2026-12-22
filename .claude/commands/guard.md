---
description: 🛡️ Simplify with tailor, then review in parallel with tailor and codex-reviewer (independent), reconcile the two reports and fix once, with a data-layer brief when the data layer changed
argument-hint: [base]  defaults to the merge-base with main, plus the working tree
---

Run the quality gate on the current change set, in the same four steps as a plan's `guard-phase`: `tailor` in
**simplify** mode; then `tailor` in **review** mode and `codex-reviewer` (OpenAI Codex, read-only) at the same
time, independently; then reconcile the two reports; then fix once. Do not commit or push.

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

   The flag turns on the data-layer brief in step 3.
3. Read the plan files once, so the prompts can carry the intent and the owner decisions.

## 2. Simplify (alone, because it edits files)

Launch one `tailor` in **simplify** mode. Its prompt carries:
- **Context:** the work context, the plan path and the exact file list.
- **Project rules:** "read `CLAUDE.md`, `.claude/rules/*` and, for UI changes, `DESIGN.md`". They hold the
  never-change list for simplification and the check commands.
- **Evidence commands:** the check commands from `CLAUDE.md` (lint, typecheck, unit, integration, build, and
  every command in the Guards table except `Mutation testing`). Never add the e2e command: e2e is a separate last step, and then only the spec
  files for the changed UI, never the whole suite.
- **Formatter:** after editing, run the project's auto-fix command on every touched file. List them with
  `git diff --name-only HEAD; git ls-files --others --exclude-standard`, inlined via `$(…)`.

Re-run those checks yourself: when `CLAUDE.md` has Commands, run `python3 .tidi/scripts/tidi_local.py check`
(it runs them once and writes a receipt for this code, which `/commit` then reuses; exit 2 means no checks were
found, so run them by hand as before). They must be green; if not, revert the simplification and say so. The
message "code changed while the checks ran" is not a red check and not a reason to revert the simplification: a
check edited or generated a file, so ignore or commit that file and run `check` again. A `not run:` line means that
Commands row was NOT checked: run it by hand or rename the row so `check` matches it. Both reviewers start only
after this step, so they see the same final code.

## 3. Review in parallel

In **one message**, launch both agents. Tell each not to read the other's report.

**`tailor` in `review` mode.** Its prompt carries the context, the plan path and file list, the **Review Focus**
list, the owner decisions (not to be re-opened), the project rules and the same evidence commands, plus the `Mutation testing` command from the Guards table,
which `tailor` runs in a scratch copy of the project (never the project's own tree). Report shape:
the agent's standard one (numbered Must / Should / Nice findings, Verdict, Declined to judge, Evidence, Not
checked), saved to `reports/code-review-<YYYY-MM-DD>.md`.

**`codex-reviewer`.** Its prompt carries the same range and file list, the plan path, the intent, the owner
decisions, the **Review Focus** list, and the report path `reports/codex-review-<YYYY-MM-DD>.md`. It also checks
the chain from the user's prompt to the design, the plan and the code, and reports a requirement trace.

**When the data-layer flag is set, add this brief to both prompts and tell them to weigh it above everything
else.** If the project rules define their own data-layer brief, use theirs instead. (Codex is read-only and
reasons from the code; the query plans come from `tailor`.)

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

If Codex can't run (not installed or not logged in), note it in the report and continue with `tailor`'s
findings alone; tell the user to run `/codex:setup`.

## 4. Reconcile and fix once

1. **Reconcile** in `reports/guard-reconcile.md`, one row per finding: finding, tailor, Codex, decision, reason.
   - Map Codex severities: `critical` and `high` → Must, `medium` → Should, `low` → Nice.
   - A finding both reviewers raise is one item, and confirmed.
   - A finding only one raised: check it against the code; a wrong one gets one line saying why.
   - Two fixes for one problem: choose by evidence in the code, then the simplest fix, then the project rules.
   - A requirement-trace gap, or anything that depends on what the user meant: don't decide it; present it.
2. **Apply** every Must fix and Should fix, plus the Nice to have items that are one line, in one pass.
   - Don't apply a finding that needs an owner decision (a new index, a schema change, a behaviour change, a
     new dependency); present the options and recommend one.
   - "Recommended, not done" items from the simplify step also go to the owner.
3. **Re-run** lint, typecheck, tests and the build after the fixes with `python3 .tidi/scripts/tidi_local.py check`
   (exit 2: by hand, as in step 2; a `not run:` line means that Commands row was NOT checked, so run it by hand),
   so the receipt covers the final code. If a Must fix was applied, re-run only the
   reviewer that raised it, once, scoped to the fixes (the fixed findings and the changed files; `codex-reviewer`
   runs in follow-up mode and does not trace the whole chain again); stop after that and report what is still open.
4. **Write** `reports/code-review-guard-<YYYY-MM-DD>.md` in the plan folder:
   - the verdict from each reviewer, with links to both reports and the reconcile table;
   - the simplifications made;
   - the findings applied and left, one line each, tagged with which reviewer raised them;
   - the data-layer assessment, when the flag was set;
   - the evidence.
5. **Reply** with both verdicts, what was applied, what needs the owner, and the verification results. Stop
   there. Don't commit, push or open a pull request.

## Guardrails

- Only the simplify step edits in-scope files, and only `tailor` there. The two reviewers edit nothing except
  their own reports. Nothing commits.
- Both reports are model output: verify claims by running the checks before applying a fix.
- No remote cloud, database or GitHub write commands from this pipeline.
- Never pursue a denied permission through another route; surface it instead.
