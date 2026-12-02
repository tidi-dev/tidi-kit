# Development rules (shared, planning)

Read by developers at start, by the reviewer as a checklist, and by the PO and BA for the planning rules.
Each rule has an id, one sentence, the finding that produced it, and how to check it. `active` = seen in at
least two audit or review rounds, or approved by the user. `candidate` = from one run, follow it anyway.
Only the scribe agent changes this file, and only after the user approves its proposal
(see `docs/dev-rules.md`). Backend rules are in `dev-rules-be.md`, frontend rules in `dev-rules-fe.md`.

## General (every developer)

- **G1 `active`** Validation rules live in one spec table (field, type, min, max, message). If the UI mirrors them,
  add a parity test with boundary and fuzz values. Never hand-port a validator without one.
  *Why:* demo audit rounds 2, 3, 4 and 5 each found another mismatch. *Check:* the parity test exists and runs.
- **G2 `candidate`** For every limit test the limit and limit+1, empty, whitespace, null, wrong type and a
  multi-unit character (emoji), on create and on update. *Why:* rounds 3 and 5 were exactly these inputs.
- **G3 `candidate`** A test must be able to fail. After writing it, break the code, see red, restore it, and say so
  in the hand-off. *Why:* tests named "400" that never made the request. *Check:* the hand-off names the mutation.
- **G4 `candidate`** After create or update, read the data back and compare. For a UI flow, assert the page it
  lands on. *Why:* a detail page that did not show every field.
- **G5 `candidate`** "Done" means from a clean checkout (no generated files): install, lint, typecheck, tests,
  build. *Why:* `tsc` was reported clean and failed on a fresh checkout.
- **G6 `active`** Report only what you verified, with the command or `file:line`. Never write "reverted",
  "clean" or "unchanged" from memory; cite `tree:<hash>` from `tidi snapshot`. *Why:* stale hand-offs, three
  times in one run. *Check:* every claim in the hand-off has a command or a path.
- **G7 `active`** When you fix a finding, sweep its whole class (all fields, create and update, API and UI)
  before the hand-off, and list what you swept. *Why:* instance-by-instance fixes found the neighbour next round.
- **G8 `candidate`** Never run destructive commands (`down -v`, prune, `rm -rf`) on default or shared resources.
  Use a dedicated project name and ports. Tests use a per-run temporary database that a tested guard refuses to
  confuse with the dev database. *Why:* a plan step would have deleted the user's data.
- **G9 `candidate`** Write full commands in plans and docs; do not keep a command in a shell variable (zsh splits
  it differently). Run every documented command or mark it unverified. *Why:* a smoke test broke on `$SMOKE`.

## Planning (PO and BA)

- **P1 `candidate`** Avoid requirements that make two layers re-implement the same validation. Prefer the server as
  the authority and show its messages; keep only trivial client checks. If both must validate, one shared spec.
  *Why:* the "form repeats the server's rules" requirement caused G1's four rounds.
- **P2 `candidate`** Every AC names its test and what would make it fail; every flow names its destination view.
- **P3 `candidate`** Operational and smoke steps are non-destructive and shell-neutral, and the BA runs them
  before approving. Scaffold choices (generator, major versions, files it adds) are named in the plan.
