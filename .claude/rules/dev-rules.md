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

## Code style (every developer, any language)

Language- and framework-neutral. Drawn from public style guides and refactoring catalogues (Google, Microsoft, MDN, Fowler, refactoring.guru).

- **C1 `candidate`** A function name starts with a verb: `getUser`, `sendEmail`. A yes/no function starts with `is` or `can`: `isExpired`, `canEdit`.
- **C2 `candidate`** A variable name is a noun with no type prefix or article: `user`, `orderTotal`, not `sName`, `myCar`.
- **C3 `candidate`** A boolean name starts with `is` or `can`: `isVerifiedProfile`, `canEdit`. Not `has`, `should` or a bare noun; `hasAccess` becomes `isAccessible` (or `canUserAccess` when the subject is a person).
- **C4 `candidate`** A function takes at most 2 parameters; more become one object (options object or DTO) with named fields.
- **C5 `candidate`** A function does one thing and fits on one screen; if its name needs "and", split it.
- **C6 `candidate`** Check the bad cases first and return early; do not wrap the main path in nested `if`.
- **C7 `candidate`** No `if/else` or `switch` chain of 3 or more branches that maps a value to an action (for example 5 statuses): use an object whose keys are the values and whose values are the functions. Two branches are fine.
- **C8 `candidate`** Do not copy logic; extract it once and call it.
- **C9 `candidate`** A magic number or string gets a named constant.
- **C10 `candidate`** Never swallow an error: handle it, log it, or pass it up. No empty `catch`.
- **C11 `candidate`** A comment says why, not what; if it only repeats the code, delete it or rename instead.
- **C12 `candidate`** Delete dead and commented-out code; version control keeps it.

## Planning (PO and BA)

- **P1 `candidate`** Avoid requirements that make two layers re-implement the same validation. Prefer the server as
  the authority and show its messages; keep only trivial client checks. If both must validate, one shared spec.
  *Why:* the "form repeats the server's rules" requirement caused G1's four rounds.
- **P2 `candidate`** Every AC names its test and what would make it fail; every flow names its destination view.
- **P3 `candidate`** Operational and smoke steps are non-destructive and shell-neutral, and the BA runs them
  before approving. Scaffold choices (generator, major versions, files it adds) are named in the plan.
