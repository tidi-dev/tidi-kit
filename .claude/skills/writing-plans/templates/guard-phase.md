# guard-phase — simplify, review in parallel, reconcile, fix (always last, named, not numbered)

Design: the whole spec and the user's original prompt. Two independent read-only reviewers look at everything the
earlier phases built, at the same time: `tailor` in `review` mode judges the code change, and `codex-reviewer`
(OpenAI Codex) also checks the chain from the user's prompt through `design.md` and this plan to the code, so a
misunderstanding anywhere along it is caught. Neither reads the other's report. The main session compares the
two, decides, and fixes once.

**Depends on:** `test-phase` if the plan has one, otherwise every build phase.

- [ ] **Step 1:** Run `_(lint)_ && _(typecheck)_ && _(unit tests)_` → all pass. Do not run e2e here.
- [ ] **Step 2: Simplify.** Run `tailor` in `simplify` mode on this plan's change → summary in
  `reports/guard-simplify.md`. Re-run the Step 1 checks → still green; if not, revert the simplification.
  Simplify edits files, so it finishes before any reviewer starts.
- [ ] **Step 3: Review in parallel.** In one message, start both read-only agents. Tell each not to read the
  other's report:
  - `tailor` in `review` mode → `reports/code-review-guard.md`;
  - `codex-reviewer` on `plans/<folder>/` → `reports/codex-review.md`.
- [ ] **Step 4: Reconcile** in `reports/guard-reconcile.md`, one row per finding: finding, tailor, Codex, decision,
  reason.
  - Raised by both: confirmed; fix it.
  - Raised by one: check it against the code. Wrong: add a `Note:` citing the line that disproves it.
  - Two fixes for one problem: choose by evidence in the code, then the simplest fix, then the project rules.
  - A gap in Codex's requirement trace, or anything that depends on what the user meant: do not decide it. Show
    it to the user.
- [ ] **Step 5: Fix once.** Implement every agreed fix with the implementer agent, test first (a failing test that
  shows the bug, then the fix): `critical`, `high` and Must fix always; `medium` and Should fix, or record why not
  in `decisions-log.md`; `low` and Nice to have only if trivial, otherwise list them as accepted.
- [ ] **Step 6:** Re-run the Step 1 checks → PASS.
- [ ] **Step 7:** If Step 5 fixed any `critical`, `high` or Must fix, re-run only the reviewer that raised it,
  scoped to the fixes (give it the fixed findings and the changed files; `codex-reviewer` runs in follow-up mode
  and does not trace the whole chain again) → `reports/code-review-guard-2.md` or `reports/codex-review-2.md`,
  and reconcile again. Stop after two rounds and
  ask the user about anything still open.
- [ ] **Step 8:** Commit `_(fix: address guard review)_` (skip if nothing changed).

### Verify (phase gate)

- [ ] Checks pass; no open `critical`, `high` or Must fix finding; no unresolved requirement-trace gap.
- **Gate:** show the user both verdicts, the reconcile table, and what was fixed, accepted or disputed, and get
  approval.
