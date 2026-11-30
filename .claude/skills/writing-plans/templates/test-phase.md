# test-phase — targeted e2e (UI work only, named, not numbered)

Design: the UI behaviour the spec describes. The only place Playwright or any e2e command runs. It runs once,
after every build phase is done and reviewed. No e2e runs during or after an individual build phase.

Leave this phase out when the work changes no UI behaviour or has no e2e specs.

**Depends on:** every build phase.

**Specs to run** (named when the plan is written, from the changed pages and components; never "all"):

- `_(path/to/changed-ui.spec.ts)_`

A spec for new UI is written in the build phase that creates the UI (written there, not run) and run here.

- [ ] **Step 1:** Confirm the list against the change: `git diff --name-only <base>...HEAD`, mapped to the specs that cover those pages or components. Add any spec that is missing from the list above.
- [ ] **Step 2:** Run only those specs: `_(e2e runner)_ <the spec paths above>` → PASS. Never the whole suite, never an "all" or glob that matches unrelated specs.
- [ ] **Step 3:** A failing spec: find the cause first (`systematic-debugging`), fix it test-first, then re-run only that spec.
- [ ] **Step 4:** Commit `_(test: e2e for <feature>)_` (skip if nothing changed).

### Verify (phase gate)

- [ ] The listed specs pass; the full suite was not run.
