# Phase _N_ — _(phase name)_

Design: _(the design.md sections this phase implements, e.g. §6.1–§6.3)_.

### Task _N_.1: _(component name)_

**Files:**
- Create: `exact/path/to/file.ts`
- Modify: `exact/path/to/existing.ts:123-145`
- Test: `tests/unit/exact-name.test.ts`

**Depends on:** _(task ids this task really needs, or `none`; tasks with no unmet dependency run in parallel)_

**Interfaces:**
- Consumes: _(what this task uses from earlier tasks: exact signatures)_
- Produces: _(what later tasks rely on: exact names, parameter and return types)_

- [ ] **Step 1: Failing tests** — _(test names and assertions, with the spec's exact values)_
- [ ] **Step 2:** Run `_(test command)_` → FAIL for the expected reason.
- [ ] **Step 3:** Implement `_(signature)_` in `_(file)_`. _(One line on the approach, only when the signature and the test leave a choice.)_
- [ ] **Step 4:** Run `_(test command)_` → PASS.
- [ ] **Step 5:** Commit `_(type: summary)_`.

<!-- Mark steps that need the user or a remote command:
     `→ user` the user does it (a dashboard step, a device check);
     `→ ask`  Claude runs it only after an explicit yes (push, deploy, remote database, secrets). -->

### Verify (phase gate)

- [ ] `_(lint)_ && _(typecheck)_ && _(unit tests)_` pass; _(integration or build commands this phase needs; no e2e in a phase gate)_.
- [ ] `tailor` review → `reports/code-review-phase-_N_.md`; Must and Should fixes applied.
