# Development rules (shared, planning)

Read by developers at start, by the reviewer as a checklist, by the PO and BA for the planning rules. Each rule has an
id, one sentence, the finding that produced it, how to check it and, for a new rule, what enforces it (`Enforced by:`
lint rule, test, hook, prose only). `active` = seen in two workflows (rounds of one run count once), or approved by
the user. `candidate` = from one run, follow it anyway. Only the scribe agent changes this file, and only after the
user approves its proposal (see `docs/dev-rules.md`). Backend rules: `dev-rules-be.md`; frontend: `dev-rules-fe.md`.

## General (every developer)

- **R1 `active`** Validation rules live in one spec table (field, type, required, min, max, message). If the UI
  mirrors them, add a parity test with boundary and fuzz values. Never hand-port a validator without one.
  *Why:* demo audit rounds 2, 3, 4 and 5 each found another mismatch. *Check:* the parity test exists and runs.
- **R2 `active`** For every limit test the limit and limit+1, empty, whitespace, null, wrong type, a multi-unit
  character (emoji) and a lone surrogate, on create and on update; for a body also zero bytes and padded enum values.
  *Why:* Game Cards rounds 3 and 5; HRMS BA-3, AUD-6, AUD-7, BA note after T1.2 (a surrogate gave a Prisma 500).
  *Check:* each input has a test that names the expected message.
- **R3 `active`** A test must be able to fail. After writing it, break the code, see red, restore it, and say so
  in the hand-off. *Why:* tests named "400" that never made the request; HRMS BA-6, REV-F1, AUD-13, AUD-14, AUD-15.
  *Check:* the hand-off names the mutation and the test that went red.
- **R4 `candidate`** After create or update, read the data back and compare. For a UI flow, assert the page it
  lands on. *Why:* a detail page that did not show every field.
- **R5 `candidate`** "Done" means from a clean checkout (no generated files): install, lint, typecheck, tests,
  build. *Why:* `tsc` was reported clean and failed on a fresh checkout.
- **R6 `active`** Report only what you verified, with the command or `file:line`. Never write "reverted",
  "clean" or "unchanged" from memory; cite `tree:<hash>` from `tidi snapshot` (`paths:<hash>` if others edit too).
  *Why:* stale hand-offs: Game Cards three times, HRMS review T1.2 (145 tests said, 163 run). *Check:* a command or path per claim.
- **R7 `active`** When you fix a finding, sweep its whole class (all fields, create and update, API and UI, test
  helpers, and every file that repeats a number you changed) before the hand-off, and list what you swept.
  *Why:* instance-by-instance fixes found the neighbour next round; HRMS AUD-3 (three rounds), BA-14 and the e2e
  count 3, 5, 7 left in README and phase files. *Check:* the hand-off lists the files grepped.
- **R8 `active`** Never run destructive commands (`down -v`, prune, `rm -rf`) on default or shared resources.
  Use a project name with a per-invocation tag and dedicated ports; tests use a per-run temporary database that a
  tested guard refuses to confuse with the dev database. List what you created and remove your own tagged
  resources before the hand-off, never one you did not create. *Why:* a plan step would have deleted the user's data;
  HRMS BA-8, BA-9, AUD-2, review T3.1 leftovers. *Check:* `docker compose ls --all` before and after shows only your tag.
- **R9 `active`** Write full commands in plans and docs; do not keep a command in a shell variable (zsh splits
  it differently), and write `env VAR=x command`, not `VAR=x command`. Run every documented command or mark it
  unverified. *Why:* a smoke test broke on `$SMOKE`; HRMS BA-11 (`VAR=x cmd` is not shell-neutral).
- **R10 `candidate`** Test cleanup deletes only records this run created: take the id from the create response as soon
  as it is seen (before any step that can throw), only from the expected backend, never by name, token match or a
  literal id. *Why:* HRMS AUD-3 in audits 1, 2 and 3 (three different holes, the last one made by the previous fix),
  REV-F1. *Check:* a test where the action rejects after the create leaves nothing; dropping the tracking turns it red.

## Planning (PO and BA)

- **R11 `candidate`** Avoid requirements that make two layers re-implement the same validation. Prefer the server as
  the authority and show its messages; keep only trivial client checks. If both must validate, one shared spec.
  *Why:* the "form repeats the server's rules" requirement caused R1's four rounds.
- **R12 `active`** Every AC names its test, the exact message for each error input and what would make it fail;
  every flow names its destination view; a red step fails for the stated reason. *Why:* HRMS BA-3, BA-4, BA-6, BA-13
  (BA rounds 1 and 2). *Check:* the BA finds no AC without a test name and an expected message.
- **R13 `active`** Operational and smoke steps are non-destructive and shell-neutral, and the BA runs them
  before approving. Scaffold choices (generator, major versions, files it adds) are named in the plan. Parallel
  owners and repeated runs get distinct project names and ports; smoke runs on a fresh volume. *Why:* HRMS BA-8 to
  BA-11, AUD-2. *Check:* no two commands in the plan share a project name or a host port.

- **R14 `candidate`** Every signature, library call, tool, image or path a plan names is probed against the pinned
  version before the BA signs off, and the probe is cited. *Why:* HRMS BA-1 (`useBodyParser` is not on the
  interface), BA-2, BA-5, BA-10 (no curl in the image) in round 1, BA-13 in round 2. *Check:* a probe line in `ba-review.md`.
