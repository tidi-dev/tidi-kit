# The /orc guide

`/orc` is the kit's one command for getting work done with a team of AI agents. This guide explains what it
does in plain words, then gives the commands. Terminal output shown here was captured from real runs in test
projects unless a block is marked **Example**.

Contents: [The idea](#1-the-idea) · [Words you will meet](#2-words-you-will-meet) ·
[Install](#3-install-it-in-a-project) · [Daily use](#4-daily-use) · [Four walkthroughs](#5-four-walkthroughs) ·
[How the team talks](#6-how-the-team-talks) · [Gates](#7-gates-how-done-is-checked) ·
[Models](#8-which-model-does-what) · [Isolation](#9-one-project-never-touches-another) ·
[Make it yours](#10-make-it-yours) · [Update, roll back, remove](#11-update-roll-back-remove) ·
[Troubleshooting](#12-troubleshooting)

## 1. The idea

Think of a small building firm.

- The **master kit** (this repository) is the firm's handbook. You improve it here.
- Each **project copy** is a photocopy of the handbook that lives on one building site. The site crew reads
  its own copy, may scribble local notes in it, and never phones head office.
- The **dashboard** (a separate project, `tidi-claude-watch`) is a window you can look through from the street.
  Looking changes nothing inside.

```
   master kit (this repo)                    your laptop
   ┌──────────────────────┐                  ┌───────────────────────────┐
   │ .claude/  .tidi/     │  install.sh      │ tidi  (optional window)   │
   │ docs/                │ ───────────┐     │ reads, never writes       │
   └──────────────────────┘            │     └───────▲──────────▲────────┘
                                       ▼             │ reads    │ reads
        ┌──────────────────────────────────┐   ┌─────┴──────────┴─────────────────┐
        │ Project A                        │   │ Project B                        │
        │ .claude/  agents, skills, hooks  │   │ .claude/  its own copy           │
        │ .tidi/    config, scripts        │   │ .tidi/    its own config         │
        │ .tidi/runtime/  A's history only │   │ .tidi/runtime/  B's history only │
        └──────────────────────────────────┘   └──────────────────────────────────┘
                 no line between A and B: they cannot message or read each other
```

Three rules follow from this picture:

1. **Copy, never link.** A project owns real files. Delete the master kit and every project still works.
2. **Smallest team that is safe.** A typo is fixed by one agent in seconds. A feature gets a team.
3. **Proof, not promises.** Nothing is "done" because an agent said so. A test ran, or an independent
   reviewer really sent an approval, and the kit recorded it.

## 2. Words you will meet

| Word | Plain meaning | Everyday picture |
|---|---|---|
| Agent | An AI worker with one job description (a file in `.claude/agents/`) | A tradesperson: plumber, electrician |
| Skill | A written procedure an agent follows (a folder in `.claude/skills/`) | A checklist pinned to the wall |
| Orchestration | Deciding who works, in what order, and checking the result | The site foreman |
| Subagent | A helper that does one task and reports back to whoever started it. It talks to nobody else | A courier: goes, returns, done |
| Teammate (Agent Teams) | A helper with a **name** that other teammates can message directly, and that stays around between messages | A colleague with a phone |
| Lead | The Claude Code session you are typing in. It starts the others | The foreman |
| Hook | A small script Claude Code runs automatically at set moments (for example before a message is sent) | A door sensor |
| MCP | A plug that connects Claude Code to an outside service such as Jira or Slack | A phone line to another company |
| Gate | A checkpoint that must pass before the next step | A building inspection |
| Ledger | The kit's record of the workflow: `.tidi/runtime/` | The site diary |

Agent Teams is an experimental Claude Code feature. The kit switches it on for the project only
(`CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` in `.claude/settings.json`).

## 3. Install it in a project

You need Python 3.9 or newer and Claude Code. The Codex CLI is needed only for the independent audit of larger
tasks.

```bash
/path/to/tidi-kit/install.sh --dry-run /path/to/your-project   # shows what would happen, changes nothing
/path/to/tidi-kit/install.sh /path/to/your-project             # does it
```

It works the same for a new and an existing repository. Real output from a fresh install (captured while the
kit was still numbered 2.0.0):

```
tidi-kit 2.0.0 -> /…/e2e/proj-b/product-service
copied: 173 files
skipped (already there, left unchanged): 0
settings: created .claude/settings.json
.gitignore: added .claude/ .tidi/
identity: project_id 9dbb1d17f8e547a6bc01ed88986e8937 (belongs to this folder only)
checks: /orc skill: ok; team hook: ok; hooks wired in settings: ok; agent teams flag: ok; python3 >= 3.9: ok; claude CLI on PATH: ok; codex CLI on PATH (only needed for the audit): ok
```

What the installer promises:

- It **never overwrites** a file that is already in your project. Your own agent called `po.md` stays; the
  kit's is skipped and listed.
- Your `.claude/settings.json` is **merged**: the kit adds its own entries, keeps all of yours, saves the
  previous file in `.tidi/backups/`, and reports a `CONFLICT` instead of changing a value you set differently.
- It never touches your source code, `CLAUDE.md`, `AGENTS.md`, `.env` files or git history.
- Running it twice changes nothing the second time (`copied: 0 files`, `settings: nothing to add`).
- The project gets its own fresh identity. Nothing in the copy points back at the kit folder.

`.claude/` and `.tidi/` are added to the project's `.gitignore`, so the kit and its history stay on your
machine and are not committed with the project.

## 4. Daily use

Open Claude Code inside the project and type one of these.

| You type | What happens |
|---|---|
| `/orc <task in your own words>` | The lead looks at the project, sizes the task, and runs the smallest safe workflow |
| `/orc <file.txt>` | The same, with the file's content as the request (for example a prompt that `/prompt` saved) |
| `/orc status` | Prints the current workflow, agents, gates. Starts nothing |
| `/orc messages` | Prints the recorded messages between agents. Starts nothing |
| `/orc pause` | No new worker starts until you resume. Agents already working finish their turn |
| `/orc resume` | Shows the saved checkpoint and continues from the open step |
| `/orc stop` | Ends this project's workflow and stops its teammates. Files and reports are kept |

The first time, Claude Code asks permission to run `python3 .tidi/scripts/tidi_local.py`. That is the kit's
ledger script. Approve it (choose "always" if you do not want to be asked again).

The kit's older commands still work exactly as before: `/make`, `/guard`, `/commit`, `/draft-commit`,
`/kickoff`.

**`/orc` and `/prompt`.** They stay two separate skills, on purpose.

- You do not need `/prompt` before `/orc`. For a typo or a small bug a rewrite would only add a file and an
  extra "yes". For a feature, the PO already writes the clear version (requirements with acceptance
  criteria), the BA checks it against the code, and you approve it once.
- The lead says back in a line or two what it understood, and asks one question if a missing fact would
  change what gets built.
- When your notes are long or messy, shape them first: `/prompt <notes>`, read and edit the saved file, then
  `/orc .claude/.prompt/<name>.txt`. The file becomes the request: the PO plans from it and the Codex audit
  checks the result against it.

Two honest limits:

- A team lives inside one interactive Claude Code session. If you close the session, the teammates are gone.
  The files, the plan and the ledger are still there, and `/orc resume` starts fresh teammates from them.
- When a teammate needs a permission (for example to run a command), the question appears in **your** session.
  The teammate waits until you answer.

## 5. Four walkthroughs

The lead picks a level from 0 to 4. A long request is not a complex one: the level depends on what can go wrong.

| Level | Typical work | Who works | What must pass |
|---|---|---|---|
| 0 trivial | typo, comment, formatting | the lead alone | one real check |
| 1 simple | small bug, one validation rule, one test | one developer helper | targeted tests |
| 2 standard | a feature with business rules | PO, BA, developer, reviewer, then Codex, writer, git | plan, tests, review, audit, docs |
| 3 complex | redesign, major refactor, cross-service change | as 2, plus research first, stronger reviewer | as 2, with an architecture review |
| 4 critical | data migration, security, money, anything hard to undo | as 3, stronger PO, BA and reviewer | as 3, plus a written risk assessment and your go-ahead |

### Level 0: a typo (real run, 16 seconds, no agents)

```
/orc Fix the typo "Busines" in the docstring of inventory/store.py.
```
```
Delivered: I changed "Busines rules" to "Business rules" in the docstring of `inventory/store.py:3`.
Level: 0 (a one-word docstring typo). I made the change myself and used no agents or skills.
Tests: `python3 -m py_compile inventory/store.py` → PASSED (exit 0). …
Git: not committed. The change is in the working tree, waiting for you.
Open: none
```

### Level 1: a small bug (real run, 31 seconds, one helper)

```
/orc Bug: ProductStore.add() accepts an empty or blank product name. It should raise ValueError("name must not be empty"). Add a test for it.
```

The ledger shows exactly who worked: one ordinary developer subagent on Sonnet. No PO, no BA, no Codex.

```
wf            start, level 1, "small validation rule plus one test"
agent_spawned developer (subagent), asked: sonnet, ran: claude-sonnet-5-5
gate          tests PASSED  $ python3 -m unittest discover -s tests -v -> exit 0
wf            done
```

### Level 2: a feature (team)

```
/orc Implement CRUD APIs for product management
```

1. The Product Owner (PO) writes the requirements and the plan and sends them to the Business Analyst (BA).
2. The BA checks the plan against the real code and sends problems straight back. They repeat until the BA
   approves. Business questions come to you through the lead.
3. **You approve the plan.** Nothing is built before that.
4. The developer builds it test-first and asks the BA directly when something is unclear.
5. The reviewer reads the real change and sends bugs straight to the developer, who fixes and answers.
6. Codex, a different AI from a different company, audits the whole chain from your request to the tests.
7. The writer updates the docs. You are asked before anything is committed or pushed.

### Level 3 and 4: complex and critical

The same team, with three additions. A researcher gathers facts first. The reviewer (and at level 4 also the
PO and BA) runs on the stronger model. At level 4 a risk file is written with you before work starts
(what could be lost, how each risky step is undone), and every step that cannot be undone waits for your
explicit go-ahead. The kit never runs such a step from a teammate.

## 6. How the team talks

Teammates message each other **directly** with Claude Code's own `SendMessage` tool. The lead does not carry
notes between them.

```
            PLAN_READY                      IMPLEMENTATION_READY
     PO ───────────────▶ BA        developer ───────────────▶ reviewer
        ◀───────────────               ▲   ◀───────────────
        CHANGES_REQUIRED               │     BUG_REPORTED
        or PLAN_APPROVED               │     or REVIEW_APPROVED
                                       │ CLARIFICATION_REQUIRED / RESPONSE
                                       ▼
                                       BA
     approvals and blockers go to the lead ("main"); business questions reach you through the lead
```

Every message starts with one line that says what it is and what it refers to, for example
`BUG_REPORTED | REV-1..REV-3 | plan v2, tree on 50a05c4 | round 1`. Real messages from a test run, as
`/orc messages` prints them:

```
20:53 sent  po -> ba          PLAN_READY | R-1,R-2 | plan v1 | round 1
20:53 sent  ba -> po          CHANGES_REQUIRED | plan v1 | round 1 | 9 findings, full table with path:line in …
20:53 sent  po -> main        CLARIFICATION_REQUIRED | BA-1,BA-2,BA-3 | plan v1 | round 1
20:53 sent  main -> po        CLARIFICATION_RESPONSE | BA-1,BA-2,BA-3 | from the user (shop owner), verbatim:
20:54 sent  po -> ba          PLAN_READY | R-1,R-2 | plan v2 | round 2
20:54 sent  ba -> main        PLAN_APPROVED | design.md v2 + plan.md v2 | round 2 (report: …/reports/ba-review.md)
21:02 sent  developer -> ba   CLARIFICATION_REQUIRED | AC-2.6 | plan v? (plans/…/design.md:29) | round 1
21:02 sent  ba -> developer   CLARIFICATION_RESPONSE | AC-2.6 | plan v2 | round 1
21:03 sent  developer -> reviewer  IMPLEMENTATION_READY | M1 delete-and-reprice | plan v2, working tree on 50a05c4 (uncommitted) | round 1
21:03 sent  reviewer -> developer  BUG_REPORTED | REV-1..REV-3 | plan v2, tree on 50a05c4 | round 1
21:03 sent  developer -> reviewer  FIX_COMPLETED | REV-1, REV-2, REV-3 | plan v2, tree on 50a05c4 (uncommitted) | round 1
21:03 sent  reviewer -> main  REVIEW_APPROVED | M1 delete-and-reprice | plan v2, tree on 50a05c4 (uncommitted) | round 1
```

**What "sent" means.** The kit records two things it can really see: the tool was called (*attempted*) and
Claude Code accepted it (*sent*). Claude Code does not expose whether the reader has read a message, so the
kit never says "delivered" or "read". The dashboard shows *answered* when the recipient later wrote back.

**Codex is not a teammate.** It is a separate program. The lead runs it with a script, and the script prints
each finding under the role that must fix it ("Send to developer: …"). The lead passes those on. That is the
one place where the lead carries a message, because Codex has no phone.

Real output of the audit script after a failed audit (shortened), showing who gets what. The test project's
round limit had been raised to 4; the default is 3:

```
AUDIT FAILED (round 2/4)
All four requested capabilities map to implementation tasks. All 34 tests pass … The public API still allows
callers to corrupt stored stock …

Send to ba:
  AUD-4 [low] plans/…/guard-phase.md:15 …
Send to developer:
  AUD-1 [medium] inventory/models.py:14 and inventory/store.py:45,83: Product.stock is a writable dataclass field
  exposed through live Product objects. … assigning -4 … made get(sku).stock return -4. …
Send to reviewer:
  AUD-3 [low] tests/test_stock.py:141 …: The earlier review approved full acceptance-criterion coverage. …
  coverage gap: Keep a stock quantity per product
Report: plans/…/reports/codex-audit-2.md
```

In that run the developer fixed the findings, the reviewer approved again, and the audit passed two rounds
later.

The full protocol is one file: `.claude/skills/orc/references/team-protocol.md`.

## 7. Gates: how "done" is checked

A gate is a checkpoint with a recorded result. The ledger refuses shortcuts:

| Gate | Passes only when | Cannot be faked because |
|---|---|---|
| `plan` | the BA really sent `PLAN_APPROVED` to the lead, after the PO's last version | the script looks for that recorded message from `ba`; the PO or the lead cannot approve |
| `user_plan` | you said yes | it needs the `plan` gate first. It is tied only to the requirement lines (`R-n`, `AC-n.m`) of `design.md`, so rewording a file list or a test name does not undo it |
| `tests` | the test command really ran and exited 0 | only `run-tests` sets it, from the real exit code |
| `review` | the reviewer really sent `REVIEW_APPROVED`, after the developer's last hand-off | same check as `plan`, for `reviewer`. When the approval cites `tree:<hash>` (from `tidi snapshot`) it must be the tree on disk |
| `audit` | Codex ran and nothing blocks under the audit policy (below) | only the audit script sets it; if Codex cannot run, the gate is `BLOCKED` and work stops there. `ACCEPTED` is the same gate after you accepted the open findings |
| `docs` | docs were checked against the code | recorded with the files named |

Each approval is tied to a fingerprint of the files it covered. If the plan or the code changes afterwards,
`gate check` marks the approval **STALE** and the role has to approve the new version. Real output after a plan
file was edited behind the BA's back:

```
plan   STALE   ba   content changed after approval: observed message 1630dfb2e580: PLAN_APPROVED | design.md v…
```

And an old approval cannot be reused for the changed file:

```
tidi: gate plan: plans/…/plan.md changed after 'ba' sent PLAN_APPROVED. That approval does not cover this version; 'ba' has to approve it again.
```

Loops are bounded. By default a plan and a review get three rounds and the audit gets two. At the limit
the lead stops and brings the open findings to you.

### The audit: what blocks, and how a round-limit ends

The first audit round is exhaustive: Codex lists every behaviour and security problem it can verify and sorts
each finding into a kind. Round 2 is a follow-up: it gets the earlier findings and the files that changed since,
says for each whether it is fixed, looks for regressions, and reports something new only if it is critical or
high. Finding ids (`AUD-1`, `AUD-2`, ...) never change between rounds, so you can see the list shrink.

| Blocks the audit | Never blocks (advisory: written down, not sent as a must-fix) |
|---|---|
| a critical or high `behaviour` or `security` finding, in any round | a low finding |
| a medium `behaviour` or `security` finding, in round 1 | any `test-depth`, `plan-wording` or `design-level` finding, whatever its severity (a test that could be stronger, a plan sentence that is unclear, a fix that would change an approved requirement) |
| an earlier blocking finding that is not fixed | new medium findings in a follow-up round |
| a requirement not delivered (`gap`) or delivered differently (`misread`) | a requirement delivered correctly with thin tests (`tests-thin`) |

Codex's own PASS or FAIL is recorded but does not decide; the script applies this table. Codex reads
`BLUEPRINT.md` for the project's scope (demo, internal tool, production; what is out of scope) and marks a
finding `design-level` when the fix would change an approved requirement or build something the plan leaves out.
Those are listed under "Needs your decision", and after round 1 the lead puts them (and any blocking finding whose
fix would change an approved requirement) to you before sending anything to a developer. While Codex works the
`audit` gate shows `RUNNING`. When the limit is
reached with findings still open, the lead stops and asks you. Two commands exist for your answer, and neither
works without `--by user` and your reason (they are written in the ledger and in the final report):

```bash
tidi audit show                                                 # every finding and its state
tidi audit accept --all --by user --reason "known gaps, ship"   # or --findings AUD-1,AUD-3: gate becomes ACCEPTED
tidi round extend audit --by user --reason "one more try"       # one more round, then run the audit again
```

`ACCEPTED` is not `PASSED`: `wf done` accepts it and prints the accepted findings. If the project changes after
that, the gate goes `STALE` like any other approval. Do not edit `.tidi/config.json` to get past a limit.

### Time and tokens: `analysis.md`

`tidi wf done` writes `plans/<folder>/analysis.md`, and `tidi analysis` prints the same table at any time (`--write` saves
it, `--json` gives the data). It answers: how long did the whole thing take, how long did each phase take, and what did
each agent use.

| Column | Meaning |
|---|---|
| Span | first to last message of the agent |
| Active | the time it was working: gaps between its messages shorter than five minutes (a longer gap is waiting for a message or for you) |
| Turns, Tools | model replies, and tool calls in them |
| Input, Output | tokens the model read fresh and wrote |
| Cache read, Cache write | tokens re-read from, or put into, Claude's prompt cache: cheaper per token, usually the biggest number |

The numbers come from the transcript Claude Code keeps for every agent
(`~/.claude/projects/<project>/<session>/subagents/agent-<id>.jsonl`, and the session file for the lead). The hook reads
only the new lines whenever an agent starts, stops or sends a message, and keeps the totals in
`.tidi/runtime/workflows/<id>/meter.json`, which the terminal dashboard shows. The Codex audit runs outside Claude Code,
so its rounds have a duration but no token count. The file is not part of the plan approval: writing it does not make
an approval stale.

When the reviewer's `code-review*.md` reports have `Prevent by:` lines, `analysis.md` also gets a
`Guardable findings: M of N` line (with the count per kind: type, lint, test, hook). It is the reviewer's own claim of
what a tool could have caught, not a measure of what tools did catch; `none` findings are not counted as guardable.

### Other checks added after the Game Cards demo

- **Partial hash.** `tidi snapshot --paths be/ docker-compose.backend.yml` prints `paths:<hash>` for those files only.
  A developer who hands off while the other developer is still working cites it, so the other's half-finished files
  do not change the hash. It is never accepted as the review's tree hash.
- **Test counts.** `tidi run-tests` also prints and records a `summary:` line (the runner's `42 passed`, `Tests: 2 failed`
  lines, found anywhere in the output), because a Docker run ends with build output that hides the count.
- **Tree hash.** `tidi snapshot` prints `tree:<hash>` of the project's code. Hand-offs and review approvals cite it;
  an approval for a tree that is no longer on disk is refused. Set `"gates": {"require_tree_hash": true}` in
  `.tidi/config.json` to make citing it mandatory (default: warn).
- **Starting point.** Without a commit, `git diff` has nothing to compare. `wf start` saves a file snapshot, the
  audit lists the files changed since, and the lead asks whether to run `tidi baseline` (it shows what it would
  commit and what it leaves out, such as `.env`, and commits only with `--yes`).
- **Trace table.** The reviewer's report has a table `requirement | AC | test | mutation that turns it red`;
  `tidi trace check <report>` fails on an empty cell.
- **Pipes in test commands.** `tidi run-tests -- bash -c "make test | tail"` used to record `tail`'s exit code.
  For bash and zsh the ledger now switches on `pipefail`; for other shells it records a warning.
- **Dev rules and the scribe.** See [dev-rules.md](dev-rules.md).
- **Checks and receipts.** `python3 .tidi/scripts/tidi_local.py check` reads the Commands and Guards tables of
  `CLAUDE.md`, runs Lint, Type check, Unit tests, Integration tests, Build and every Guards row, and stops at the
  first failure. A Commands purpose matches "X", "X " or "X (", and any row that matches nothing is printed as
  `not run:`; a check named `Mutation testing...` is skipped. Only real tables are read (a header, a separator and
  rows): indented or fenced lines are code and are ignored, and a row without a leading pipe inside a table, or with
  the wrong number of cells, fails `check`. Checks always run through `bash -o pipefail`, so a pipe is checked; a
  missing bash fails a row that contains a pipe. A Commands row that pipes into `head -N` can fail on SIGPIPE under
  `pipefail`, so use `| tail -N`. The start hash is taken once and the tree is compared after every command; `check`
  stops on the first change and names the check. Exit 0 = all passed, 1 = a check failed, a row was malformed or the
  code changed while the checks ran, 2 = no checks found in `CLAUDE.md`. On a pass it writes
  `.tidi/runtime/receipts/<tree hash>.json`, which stores no command text and no output text, only each check's
  purpose, section, command hash, exit and time. `check --verify` runs nothing: it exits 0 only when a receipt exists
  for the code as it is now, the checks in `CLAUDE.md` have not changed since, its list is not empty and every exit
  in it is zero. It prints a `covers:` line with the Commands rows and a separate `guards:` line with the Guards rows.
  `/guard` runs `check`; `/commit`, `/draft-commit` and `git-manager` only run `check --verify`, read only the
  `covers:` line, and skip the lint run only if `Lint` is covered and the typecheck run only if `Type check` is
  covered. A receipt is a local safety net, not proof (a file can be written by hand, and CI cannot read it), and a
  docs-only change keeps it valid because the tree hash skips `*.md` and `docs/`.

### Guards that run on their own

Two small scripts catch an agent taking a shortcut, without anyone remembering to look. Both are standard-library
Python and both are proposals: delete the hook or the Guards row if a project does not want them.

- **Suppression ratchet**, `python3 .tidi/scripts/ratchet.py init | check | update`. `init` writes
  `ratchet-baseline.json` with today's count of `eslint-disable`, `@ts-ignore`, `as any`, `# noqa`,
  `# type: ignore` and skipped tests. `check` exits 1 when a count rose and 2 when the baseline cannot be used.
  `update` only lowers a count; a raise needs `--allow-increase`, which the user approves. Put the `check` command in
  the "Suppression ratchet" row of the Guards table in `CLAUDE.md` and `/guard` and `check` run it. A symlinked
  baseline is refused by `init`, `check` and `update`, and markdown and `docs/` are not scanned.
- **New-markdown guard**, `.tidi/scripts/md_guard.py`, a `PreToolUse` hook on `Write` in `.claude/settings.json`. When
  an agent writes a new `.md` or `.mdx` file outside `plans/`, `docs/`, `.claude/`, `.github/` and the usual root
  documents, it asks you first. Set it in `.tidi/config.json`: `"guards": {"new_markdown": {"mode": "ask", "allow": []}}`
  where `mode` is `ask`, `off` or `block` and `allow` lists more globs. With no `guards` key the mode is `ask`. It
  covers `Write` of a new file only, not `cat > x.md` in Bash and not growth of `CLAUDE.md` or the rule
  files. Inside a subagent or a `-p` run nobody can answer, so `ask` may act as a block there.

Known limits of these guards:

- The ratchet baseline is a committed file, so a raise or a removed pattern shows only in its diff, and the reviewer
  reads that diff.
- The ratchet skips markdown and `docs/`.
- `Guardable findings` counts every `code-review*.md` file, so a finding restated in a re-check round counts again.
- The markdown guard defaults to `ask` when the config has no `guards` key, so an existing project that edited its
  config gets the default. Set `"mode": "off"` to switch it off.

Everything can be traced: your request → requirements `R-1` → acceptance criteria `AC-1.2` → plan tasks →
code and tests → review findings `REV-1` → audit findings `AUD-1`.

## 8. Which model does what

| Work | Model | Why |
|---|---|---|
| Lead, PO, BA, developers, reviewer, scribe | Sonnet | Good and fast enough for almost everything |
| Routine git and simple docs | Haiku | Cheap, and the task is mechanical |
| Escalation | Opus | Only on evidence: the same failure twice with different approaches, an unresolved design conflict, or level 3 and 4 roles |
| Counting, checking, recording | no model at all | A script does it. Scripts do not guess |

The policy lives in `.tidi/config.json` under `roles`. The ledger records the model that was asked for **and**
the model Claude Code reported it actually ran, so a silent substitution would show. The kit never falls back
to a paid API key. If a model or Codex is unavailable, the step is reported as blocked.

## 9. One project never touches another

| Protection | How | Strength |
|---|---|---|
| Separate files | Each project has real copies; nothing is linked or shared | Enforced: there is nothing to share |
| Separate identity | A random id tied to the project's folder. If the state was copied from elsewhere, the kit refuses to run until you run `init --fresh` | Enforced by the kit |
| Messages stay in the team | A hook checks every `SendMessage`. The recipient must be an agent this session really started, or the lead. Otherwise the send is blocked and recorded | Enforced by the hook (tested live) |
| No listing of other sessions | The `ListAgents` tool is denied in project settings | Enforced by Claude Code (tested live) |
| No incoming messages from other sessions | `crossSessionInbound: "refuse"` in project settings | Configured as documented by Claude Code; not verified live here |
| Files outside the project | Claude Code asks you before reading or writing outside the project folder | A prompt, not a wall: you can say yes |
| Hard file wall (optional) | Add the two `block…OutsideWorkingDirectories` lines from section 10 | Enforced by Claude Code (tested live) |

Real result of the message guard, from a live session:

```
tidi: BLOCKED. 'stranger-not-on-team' is not a member of this session's team, so the message was not sent.
Agents in this project only message their own teammates and the lead (main).
```

**Known limits, stated plainly.** All of this runs under your own macOS user account. A program that ignores
Claude Code's rules (or you, in a terminal) can read any project's files. If someone removes the hook from
`.claude/settings.json`, the message guard is gone; the kit then fails closed only if the hook *file* is
missing, not if the settings entry is. Shell commands are checked by reading the command text, so an unusual
command can hide a path. The kit limits workers per project; it does not limit the whole machine.

## 10. Make it yours

Everything in a project copy is yours to edit. Other projects are not affected.

- **Models and limits:** `.tidi/config.json`. For example, `limits.max_active_workers` (default `10`, `0` = no limit) caps all
  active workers and `limits.max_active_per_role` (default `5` each for `developer`, `be-developer`, `fe-developer`) caps
  clones of one role. To give this project's reviewer the stronger model, set
  `roles.reviewer.model` to `"opus"`.
- **Who does a role:** the same file. `roles.developer.agent` names the agent file to use. A React project can
  point it at `nextjs-fe-developer`. Backend and frontend work have their own roles, `be-developer` and
  `fe-developer`; see [specialist-developers.md](specialist-developers.md).
- **Agent behaviour:** edit the agent's file in `.claude/agents/`. Add project knowledge there
  ("also check the invoices module").
- **Which gates a level needs:** `levels.<n>.gates` in the config.
- **Hard file wall:** add to `permissions` in `.claude/settings.json`:

  ```json
  "blockReadsOutsideWorkingDirectories": true,
  "blockWritesOutsideWorkingDirectories": true
  ```

  Claude Code then refuses reads and writes outside the project, with a message that names the setting. Use
  `/add-dir` when you really need another folder. The price, seen in testing: with the wall on, Claude Code
  stops and asks you about any shell command it cannot fully read in advance (for example one containing
  `$(date …)`), so expect more permission questions. That is why the wall is not on by default.

To improve the kit for every project, change the master kit, then update projects one at a time (next section).

## 11. Update, roll back, remove

Updates are never automatic. You choose the project and the moment.

```bash
install.sh --update --dry-run /path/to/project   # what would change
install.sh --update /path/to/project             # do it; a backup is saved first
install.sh --rollback /path/to/project           # undo the last update
install.sh --uninstall /path/to/project          # remove the kit from this project
```

- **Update** replaces only kit files you have not changed. A file you customised is kept and listed with a
  `diff` command so you can compare by hand. Real output:

  ```
  updated: 1   added: 0   already current: 172
    ~ .claude/skills/orc/SKILL.md
  backup: .tidi/backups/20261202-211023 (undo with: install.sh --rollback …)
  ```

- **Rollback** restores the files from that backup and removes files the update added.
- **Uninstall** removes kit files you have not changed and the settings entries the kit added. Your changed
  files, your own settings, your source code and `.tidi/runtime/` (the project's history) are kept.
- The installed version is in `.tidi/KIT_VERSION`.

## 12. Troubleshooting

| What you see | What it means | What to do |
|---|---|---|
| A teammate seems stuck | It is probably waiting for a permission answer in your session, or idle waiting for a message (idle is normal) | Look for a permission question in your session; `/orc status` shows who is active |
| `worker limit: N workers are active…` | The total limit, or the limit for one role, is reached (the message says which) | Nothing: the lead retries when one goes idle. Raise `limits.max_active_workers` or `limits.max_active_per_role` if your Mac has room |
| `macOS reports critical memory pressure` | The Mac is short of memory, so no new worker starts | Close something heavy, then continue |
| `… is not a member of this session's team` | An agent tried to message someone outside its team | Nothing: it was blocked. If it keeps happening, tell the lead who the teammates are |
| `gate …: no PLAN_APPROVED message from 'ba'…` | The lead tried to pass a gate without the real approval | Let the BA (or reviewer) do its check |
| A gate shows `STALE` | The plan or code changed after it was approved | The role approves the new version; the lead reruns later gates |
| `AUDIT BLOCKED … Codex CLI is not installed` or `Codex is not logged in` | Codex cannot run | Install or sign in to Codex (`codex login`), then rerun. The kit will not use an API key or another reviewer instead |
| `AUDIT BLOCKED … usage limit reached on the ChatGPT plan` | Your Codex subscription limit is reached | Wait for the limit to reset, then rerun the audit step |
| A model is not available | Your plan does not include it | Change the role's model in `.tidi/config.json` |
| Tests fail | The `tests` gate records `FAILED` with the output | The developer fixes; the lead reruns `run-tests` |
| `this project's state belongs to another path` | The folder was moved or copied with its `.tidi/runtime/` | In the project: `python3 .tidi/scripts/tidi_local.py init --fresh` (old state is archived, not deleted) |
| You closed Claude Code mid-workflow | Teammates are gone; files and ledger remain | Reopen, `/orc resume` |
| Dashboard shows `UNAVAILABLE` or `unknown` | That number could not be measured | Nothing: the dashboard never guesses |

### Status line (optional)

Claude Code can show one line at the bottom of its screen, filled from the ledger, for example
`product-service | L2 review | 1 active | sonnet-5-5 | review CHANGES_REQUIRED`. It is off by default. To switch
it on for one project, put this in that project's `.claude/settings.local.json` (a project can have only one
status line, so keep yours if you already have one you like):

```json
{ "statusLine": { "type": "command", "command": "python3 .tidi/scripts/tidi_local.py statusline" } }
```

The laptop dashboard and the iTerm2 setup are in the separate project `tidi-claude-watch`. How the kit was built, what was tested and what was
not: [orc-design-and-evidence.md](orc-design-and-evidence.md).
