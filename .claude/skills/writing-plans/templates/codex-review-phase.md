# Phase _N_ — Codex review (always last)

Design: the whole spec. A second reviewer (OpenAI Codex, via the `codex-reviewer` agent) reads everything the
earlier phases built, against `design.md`, `Global Constraints` and `Review Focus`.

**Depends on:** every other phase.

- [ ] **Step 1:** Run `_(lint)_ && _(typecheck)_ && _(unit tests)_` → all pass (Codex reviews a green build).
- [ ] **Step 2:** Run the `codex-reviewer` agent on `plans/<folder>/` → `reports/codex-review.md`.
- [ ] **Step 3: Triage** each finding in the report:
  - `critical` / `high`: fix.
  - `medium`: fix, or record why not in `decisions-log.md`.
  - `low`: fix only if trivial; otherwise list it in the report as accepted.
  - Wrong finding: add a `Note:` under it citing the line that disproves it.
- [ ] **Step 4:** Implement each fix with the implementer agent, test first (failing test that shows the bug, then the fix).
- [ ] **Step 5:** Re-run the Step 1 checks → PASS.
- [ ] **Step 6:** If Step 4 fixed any `critical` or `high`, run `codex-reviewer` again → `reports/codex-review-2.md`.
  Stop after two rounds and ask the user about anything still open.
- [ ] **Step 7:** Commit `_(fix: address codex review)_` (skip if nothing changed).

### Verify (phase gate)

- [ ] Checks pass; no open `critical` or `high` findings.
- **Gate:** show the user the verdict, the findings and what was fixed, accepted or disputed, and get approval.
