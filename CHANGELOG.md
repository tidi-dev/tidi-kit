# Changelog

## 2.11.0 (2026-12-14)

From a read of a post by `@poteto` on pushing agent judgment into code you own (x.com/poteto/status/2130046873268334977):
a rule a tool can fail on is checked every time, and a rule in prose is checked only when someone remembers it.

Changed
- **The scribe asks "can a tool decide this?" before it writes a prose rule.** A new rule says what enforces it with
  `*Enforced by:*` (`lint rule`, `test`, `hook` or `prose only`). The field is required on a new proposal and optional
  on `R1` to `R29`. The scribe only proposes the tool; a developer builds it as an ordinary task.
- **`tailor` runs the project's mutation tool in every review** (`/guard`, a plan's `guard-phase`, an `/orc` reviewer)
  when `CLAUDE.md` lists one in the Guards table, in a scratch copy and on the changed files, and reads the surviving
  mutants. `/guard` also runs the other Guards commands. On an `/orc` team the manual mutations stay as the fallback.
- **`/kickoff` proposes Guards** in the plan step, from the stack: the user keeps, changes or drops each one, and every kept guard is a Phase 1 task approved with the plan.
- **The handbook test now checks every entry.** Its entry split matched `R12` but not `DES-1`, `FUNC-1` or `HYG-5`, so
  the Bad and Good check ran on zero entries; it runs on all of them now.

Added
- **A `## Guards` table in `CLAUDE.template.md`**, after Commands, replacing the `Other guards` row: import and
  architecture boundaries, unused exports and dead code, mutation testing, a hostile-input helper, and an `Other` row.
- **Handbook topic `design.md`** with `DES-1` to `DES-4` (make illegal states unrepresentable, a module hides its steps,
  removing legacy code is its own task, change many files with an AST tool).
- `.tidi/tests/test_version.py`: `VERSION`, the README version and the first CHANGELOG heading must agree.

## 2.10.0 (2026-12-13)

From a read of the `andrej-karpathy-skills` `CLAUDE.md`: a short file of checkable, imperative rules works better
than a long one.

Changed
- **`CLAUDE.template.md` has a "How to work" section** before "Stack", so every project's `CLAUDE.md` starts with four
  behavioural rules: think before coding (state assumptions, list readings, ask), simplicity first, surgical changes
  (every changed line traces to the request; remove only your own orphans), and goal-driven execution (turn the task
  into a check, and call it done only after running the command from **Commands**). It opens with the
  caution-over-speed note and closes with how to tell the rules work. A comment tells `/kickoff` to keep the section
  and the file short (about 200 lines), with each rule one sentence an agent can check.

## 2.9.0 (2026-12-05)

From the second HRMS run (parallel clones): a defect in the database test harness (T1.B1) was reported by the reviewer
after the modules built on it had been handed off, so every module was re-reviewed.

Changed
- **A module starts only when the foundation task it needs is approved**, not when it is merely done. The BA writes
  `Depends on: T1.B1 (approved)`, the lead waits for the reviewer's `REVIEW_APPROVED` for that task, and the reviewer
  takes foundation hand-offs before module hand-offs. Modules still run side by side once their foundation piece is
  approved, and they do not wait for each other.

## 2.8.0 (2026-12-05)

Added
- **`analysis.md` in every plan folder.** `tidi wf done` writes `plans/<folder>/analysis.md`: the total time, the time
  of each phase and of each Codex audit round, and for every agent its span, active time, turns, tool calls and tokens
  (input, output, cache read, cache write), plus a total and a table by role. `tidi analysis` prints it at any time
  (`--write`, `--json`). The numbers come from Claude Code's transcript of each agent, read incrementally by the hook
  (`.tidi/scripts/tidi_meter.py`) and kept in `.tidi/runtime/workflows/<id>/meter.json` for the terminal dashboard.
  The file is left out of the plan hash, so writing it never makes an approval stale. Codex runs outside Claude Code,
  so its audit rounds show a duration but no tokens.
- The final report has a `Took:` line.

## 2.7.0 (2026-12-05)

From the HRMS demo run: the lessons its reviews and audits found, turned into rules through the scribe.

Changed
- **Every rule id is `R<n>`** (R for rule), one counter across `dev-rules.md`, `dev-rules-be.md` and `dev-rules-fe.md`
  (`R1` to `R29`). The old `G`, `P`, `B` and `F` prefixes are gone: nobody cloning the kit could tell what they meant.
  The reviewer, PO, BA and developer agents and `docs/dev-rules.md` cite the new ids.
- **The scribe feeds rules only.** It may not edit `.claude/handbook/`, which grows from published standards and from
  what the user asks for. It reads the handbook only to avoid writing a rule the handbook already says.
- **`active` means seen in two workflows** (rounds of one run count once), or approved by the user.
- **Seven new rules from the HRMS run** (`R10` test cleanup deletes only what the run created, `R14` probe what a
  plan names, `R19` stages before a controller, `R20` list rows and total from one snapshot, `R21` logs carry no raw
  error text, `R28` an edit form sends only changed fields, `R29` an async result lands only on the view that
  started it), and wording updates and promotions to existing rules (`R2`, `R3`, `R8`, `R9`, `R12`, `R13`, `R15`,
  `R16`). The scribe merged two draft rules into existing ones and dropped six that 2.5.0 and 2.6.0 already cover
  (plans are not edited by developers, one contract file, scope tier, concurrent-edit policy) or that came from one
  finding in one place.

## 2.6.0 (2026-12-05)

From the HRMS demo run and the review of it: the plan changed four times because building found contract gaps, and
one backend developer ran from the start of the build to the end.

Changed
- **The BA writes the contract.** `plans/<folder>/contract.md` holds every endpoint with its API constant, method
  and path, the error shape, the check order, the concurrent-edit policy and the list of shared files. Developers
  read it and never edit it; a change goes to the BA, who edits it, approves the plan again and tells the
  developers whose task cites that id. The PO no longer writes the contract and keeps counts out of gated text.
  The reviewer checks the code against `contract.md`.
- **Foundation first, then modules.** The BA splits a plan into foundation tasks (every shared file: constants
  file with names and paths, shared types, error helper, database setup, test helpers, each side's Docker files)
  and module tasks (one folder each). `be-developer-1` and `fe-developer-1` start together; as foundation pieces
  finish, the lead starts a clone per module (`be-developer-2`, `be-developer-3`, `fe-developer-2`, ...) in
  worktrees. A clone writes only inside its module and names its compose project after itself.
- **Worker limits.** `limits.max_active_workers` is now the total (default 10, was 2; `0` = no limit) and the new
  `limits.max_active_per_role` caps clones of one role (default 5 each for `developer`, `be-developer`,
  `fe-developer`). A refused spawn says which limit it hit. A project's existing `config.json` keeps its own numbers
  until you change them.

Added
- **Coding handbook** (`.claude/handbook/`, `docs/handbook.md`): general coding standards for any language, collected
  gradually. `INDEX.md` lists the topic files; developers read the index and only the topics that fit; the
  reviewer checks against them. The scribe proposes new entries and edits them after you approve. The code-style
  rules (now `NAME-1`-`NAME-3`, `FUNC-1`-`FUNC-4`, `HYG-1`-`HYG-5`) moved there from `dev-rules.md` (`naming.md`, `functions.md`, `hygiene.md`, each entry with a `Bad:` and a `Good:` example), which keeps its 60-line limit for rules that came from findings.

## 2.5.0 (2026-12-05)

From the HRMS demo run (`tidi-kit-feedback-hrms.md`), the items that held up when checked against the code.

Changed
- **Audit triage.** After audit round 1 the lead puts to the user any finding whose fix would change an approved
  requirement or add an out-of-scope capability, before sending anything to a developer. Plain code defects go
  straight to the developer.
- **`design-level` finding kind.** Codex now reads `BLUEPRINT.md` for the project's scope and marks a finding
  `design-level` when the fix would change an approved requirement or build something left out of scope. It never
  blocks and is printed under "Needs your decision".
- **The `audit` gate is `RUNNING` while Codex works** (it was never set until the end).
- **`.env.example` is readable.** The deny rule `Read(**/.env.*)` is replaced by named secret files (`.env.local`,
  `.env.*.local`, `.env.dev*`, `.env.prod*`, `.env.stag*`, `.env.test*`), and the agents' "never read `.env*`" now
  excepts `.env.example`, `.env.sample` and `.env.template`. A project that already has the old rule keeps it until
  its `.claude/settings.json` is edited by hand (the installer never removes a project's own entries).
- **`tidi run-tests`** prints and records a `summary:` line with the runner's own counts, and shortens a long
  command in the evidence.
- **Developers never edit `plans/`**: a limit in all four developer agents (a stale plan is reported to `ba`).

Added
- `tidi snapshot --paths <folders>`: a `paths:<hash>` for one developer's files, for hand-offs while the other
  developer is still working. Never accepted as the review's `tree:<hash>`.

Not done (checked and left out)
- Dropping idle notices (Claude Code sends them; the kit already asks teammates to stay quiet), end-to-end tests
  at the phase gate (the one-e2e-phase rule is deliberate), a BA-owned contract file (conflicts with 2.4.0, where
  `be-developer` owns the API constants), and the extra rules in the feedback (they go through the scribe).

## 2.4.0 (2026-12-04)

From the HRMS demo run: the frontend waited for the whole backend scaffold because the plan said "Task 1.1 (the
compose files only)", and the BA started only after the PO had written every file.

Changed
- **Backend and frontend run side by side.** The BA splits a partial dependency into its own small task, gives
  each side its own Docker files, and lists a backend track and a frontend track that start together. The lead
  starts both developers together instead of the second one when the first finishes.
- **API constants are mandatory** in a full-stack plan: one upper-snake-case constant per endpoint
  (`GET_USER_DETAIL`). The PO names them, `be-developer` creates the file with empty values and fills each value
  when it adds the route, `fe-developer` uses the names only. The reviewer checks for path literals and empty values.
- **The BA reviews while the PO writes.** The PO sends `PLAN_READY` for each file as it is written
  (`part: design.md`, `part: phase-1`, …, `part: final`). The BA reviews each part at once and approves after the
  final one, with a whole-folder check for traceability.

## 2.3.0 (2026-12-03)

From the Game Cards demo run (`tidi-kit-feedback.md`): the audit never converged (findings per round 10, 6, 3,
3, 4, the last three mostly exotic inputs and test depth), approvals described old trees, and a wording-only
plan edit undid the user's approval. Changes, in the order of the feedback's priority list:

Changed
- **Audit rounds.** The first audit is exhaustive and sorts each finding into `behaviour`, `security`,
  `test-depth` or `plan-wording`. Later rounds are follow-ups: Codex gets the earlier blocking findings and the
  files changed since, says for each whether it is fixed, checks for regressions, and reports something new only
  if critical or high. Finding ids are numbered by the script and stay stable. Default `audit_rounds` is 2 (was 3).
- **What blocks an audit** is decided by the script, not by Codex's own PASS or FAIL. Only `behaviour` and
  `security` findings can block: critical or high in any round, medium in round 1, or one still not fixed; also a
  requirement `gap` or `misread`. Low findings, every `test-depth` and `plan-wording` finding and `tests-thin`
  coverage are advisory.
- `user_plan` and `audit` are tied to the requirement and acceptance-criterion lines of `design.md` (plus code for
  the audit), not to the whole plan. A reworded file list or test name makes the BA's approval stale, not the user's.
- A review approval that cites `tree:<hash>` must match the code on disk (`gates.require_tree_hash` makes citing
  it mandatory; the default only warns).
- `run-tests` no longer records the exit code of `tail` for `bash -c "... | tail"`: pipefail is switched on for
  bash and zsh, and other shells get a warning in the evidence.
- The reviewer (`tailor`) works through a checklist on an `/orc` team: a trace table with a mutation for every
  acceptance criterion, a check that tests can fail, the dev rules, destructive plan steps, the same defect's
  siblings, and a cited tree hash. Developers' hand-offs carry command output, a tree hash, the mutation tried
  and the class swept.
- The reviewer is started before the developers (idle costs nothing), every spawn prompt lists every teammate,
  and teammates are told not to send idle messages that repeat a hand-off.
- PO and BA: no requirement that makes two layers re-implement one validation; scaffold choices named; the BA runs
  the plan's operational steps and reports destructive ones.
- The `blueprint-gate` has a fast path for a request that says it is a simple demo (at most five questions).

Added
- `tidi audit accept` and `tidi round extend`: only with `--by user` and a reason. The audit gate becomes
  `ACCEPTED` (not `PASSED`), `wf done` prints the accepted findings, and nobody edits `config.json` to get past a limit.
- `tidi snapshot` (tree hash), `tidi baseline` (a baseline commit, with a preview, `--yes`, secrets left out and
  a refusal inside someone else's repository), `tidi trace check`, `tidi audit show`.
- `wf start` saves a content snapshot, so a project without a commit still gets a correct change list.
- `.claude/rules/dev-rules.md`, `dev-rules-be.md`, `dev-rules-fe.md` (the draft rules from the feedback) and the
  `scribe` agent that proposes rule changes after a workflow, which the user approves. See `docs/dev-rules.md`.
- Tests: `test_workflow_hardening.py`, new cases in `test_codex_audit.py` and `test_agents.py` (111 in all).

Not done
- Suppressing idle notifications: Claude Code sends them and the kit cannot stop them; only the protocol asks
  teammates to stay quiet.
- A stronger reviewer model at level 2, and measuring findings per round on the next demos: both still open.

## 2.2.1 (2026-12-02)

Removed
- The laptop dashboard (`dashboard/`, `docs/dashboard.md`) and its iTerm2 setup notes moved to their own project,
  `tidi-claude-watch`. Nothing in a project's copy of the kit depended on it. The `statusline` command stays in
  the kit; its short how-to is now in `docs/orc-guide.md`.

## 2.2.0 (2026-12-02)

Added
- Agents `be-developer` and `fe-developer`: backend and frontend specialists that work in any stack. They learn
  the framework from the project (new skill `stack-discovery`) instead of carrying framework rules.
  `be-developer` is Docker-first: dependencies, builds, migrations and tests run in containers, never on the
  host, with project-isolated compose naming and no destructive Docker cleanup without approval.
- `/orc` routing: the BA marks each task `backend`, `frontend` or `other`, and the lead starts only the
  developers needed. Direct contract messages between the two (`CT-n` ids) are described under "Specialist
  developers" in `team-protocol.md`.
- Config roles `be-developer` and `fe-developer` (Sonnet; Haiku for routine edits; Opus on escalation only).
- `docs/specialist-developers.md` and `.tidi/tests/test_agents.py`.

Changed
- The review gate and the Codex audit accept `be-developer` and `fe-developer` (and numbered copies) as
  developers. Nothing else about the gates changed.
- `developer` and `nextjs-fe-developer` keep working as before; `developer`'s description now points to the
  specialists, and `/orc` level 1 and 2 pick the developer that fits the task.

## 2.1.0 (2026-12-02)

Added
- `/orc`: one command that sizes a task (level 0 to 4) and runs the smallest safe workflow, from the lead
  fixing a typo alone to a team (PO, BA, developer, reviewer) that messages directly through Claude Code's
  Agent Teams, followed by an independent Codex audit. Control words: `status`, `messages`, `pause`,
  `resume`, `stop`.
- Agents `po`, `ba` and a stack-neutral `developer`. One shared message protocol
  (`.claude/skills/orc/references/team-protocol.md`).
- `.tidi/`: per-project config (`config.json`), the workflow ledger and quality gates (`tidi_local.py`), the
  hook that keeps messages inside the session's team and records them (`hook.py`), and the Codex audit
  runner (`codex_audit.py`). Python standard library only. Runtime state lives in `.tidi/runtime/` and is
  never copied or committed.
- Installer: `--update` (backs up, keeps files the project changed), `--rollback`, `--uninstall`, a per-project
  version record (`.tidi/KIT_VERSION`) and a fresh project identity.
- `dashboard/tidi`: an optional read-only terminal dashboard for the laptop, with an install script that
  refuses to overwrite another `tidi`.
- Docs: `docs/orc-guide.md`, `docs/dashboard.md`, `docs/orc-design-and-evidence.md`.

Changed
- `install.sh` now delegates to `install.py` and also copies `.tidi/`. An existing `.claude/settings.json` is
  **merged** (kit entries added, yours kept, previous file backed up, conflicts reported). Before, an existing
  settings file was left alone. `.tidi/` is added to the project's `.gitignore` next to `.claude/`.
- `.claude/settings.json`: adds `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`, `crossSessionInbound: "refuse"`,
  a deny rule for `ListAgents`, and the kit's hooks. All earlier deny rules are unchanged.
- `tailor` and `nextjs-fe-developer`: a short section each on how to act as reviewer or developer on an `/orc`
  team. Their existing behaviour is unchanged.
- `codex-reviewer`: its Codex call now removes `OPENAI_API_KEY` and `CODEX_API_KEY` from the environment, so a
  review always runs on the ChatGPT login and never on a paid key.
- `/prompt`: one added line. A saved prompt file can be handed to `/orc <file>` instead of replying "yes".
  `/orc` reads the file as the request (`tidi wf start --request-file`), and the Codex audit checks the result
  against it. The two skills stay separate; `/orc` never runs `/prompt` by itself.

Unchanged
- `/kickoff`, `/make`, `/guard`, `/commit`, `/draft-commit`, every other existing skill and template.

## 2.0.0

- Business blueprint gate. See the git history for this and earlier versions.
