# /orc: design notes and test evidence

What was kept, what was added, why, and what was really tested. Written 2026-12-02 for tidi-kit 2.1.0, on
Claude Code 2.1.334, Codex CLI 0.172.0, macOS (Darwin 24.6), iTerm2 3.4.23, Python 3.13.

Status words used below: **PASS** (ran, result as expected), **FAIL**, **BLOCKED** (could not be run, reason
given), **NOT RUN**, **UNSUPPORTED** (the platform does not offer it).

## 1. What was already here, and what happened to it

| Component | Decision | What changed |
|---|---|---|
| Commands `/prompt` `/kickoff` `/make` `/guard` `/commit` `/draft-commit` | KEEP | Nothing |
| Skills (brainstorm, research, writing-plans, TDD, debugging, verification, ponytail set, vercel, cloudflare, blueprint-gate, prompt, writing-skills) | KEEP | Nothing. `/orc` reuses `blueprint-gate` and `writing-plans` |
| Agent `planner` | KEEP | Nothing. The new `po` owns requirements; `planner` stays for `/make` |
| Agent `researcher` | REUSE | Nothing. `/orc` level 3 and 4 start it first |
| Agent `docs-manager` | REUSE as the writer | Nothing |
| Agent `git-manager` | REUSE as the git agent | Nothing |
| Agent `tailor` | ENHANCE: it is the team's reviewer | One added section, "On an /orc team (reviewer role)" |
| Agent `nextjs-fe-developer` | ENHANCE: the developer in React projects | One added section, "On an /orc team" |
| Agent `codex-reviewer` | ENHANCE | Its Codex call now strips API keys from the environment. Still used by `/guard` |
| Hook `git-secret-guard.sh` | KEEP | Nothing |
| `.claude/settings.json` | EXTEND | Added: Agent Teams flag, `crossSessionInbound: "refuse"`, deny `ListAgents`, the kit's hooks. Existing deny rules untouched |
| `install.sh` | EXTEND | Now a thin wrapper around `install.py`. Same add-only behaviour, plus settings merge, update, rollback, uninstall |
| `po`, `ba`, `developer` agents; `orc` skill; `.tidi/`; `dashboard/` (since moved to `tidi-claude-watch`); these docs | CREATE | Original work. Nothing was copied from another project |

**One conflict to know about.** The brief for this work says no external skill may be copied into the kit. The
kit already contained reviewed, pinned copies of third-party skills, each with a `PROVENANCE.md`. They were
there before, they are part of how the kit works, and the brief also says never to delete existing
components, so they were left exactly as they were. Nothing new was vendored.

**One behaviour change to know about.** The old installer never touched an existing `.claude/settings.json`.
The new one merges the kit's entries into it (with a backup and conflict report), because `/orc` cannot work
without them.

## 2. What was learned from other projects (read only, nothing installed or copied)

Read: the Agent Skills specification (agentskills.io), skills.sh, obra/superpowers, Google Antigravity's skills
and workflow-migration docs, shinpr/sub-agents-skills, Nafjan/summon, haowjy/orchestrate, simota/agent-skills,
stablyai/orca, pingdotgg/t3code, the Claude Code documentation (agent teams, hooks, settings, permissions,
sub-agents, skills), the Codex non-interactive documentation, the iTerm2 3.4 documentation, and Rich/Textual
(concepts only). The full notes are in `plans/261202-2026-orc-agent-teams/reports/` in this repository's
working folder (not committed).

| Adopted idea | Where it shows up |
|---|---|
| Size the workflow to the task; smallest chain first | Levels 0 to 4 |
| Bounded fix loops with a count kept on disk and a human exit | `tidi round`, limits in `config.json` |
| The reviewer is never the author | The gate witness rule |
| Parallel work only with explicit file ownership | The BA's task list; "Parallel developers" in the workflow |
| A skill description that says when to use it | The `orc` skill's frontmatter |
| Files are a record, not a mailbox | Messages go through `SendMessage`; the log only observes |
| Treat another vendor's CLI as an auditor with known failure modes | `codex_audit.py` (not installed, not logged in, timeout, bad output, usage limit) |

| Rejected idea | Why |
|---|---|
| A central server, desktop app or daemon that coordinates agents | More to install and secure; a shared process would link projects together |
| Global installers (`npx skills add`, curl-pipe scripts) | Against the "each project owns its copy" rule |
| Reading agent output by scraping tmux panes or terminals | Fragile; hooks give structured events |
| Dozens of specialist roles | Each role is another hand-off. Four are enough |
| Hub-only messaging (agents never talk directly) | The opposite of what was asked |
| Automatic fallback to another model or provider | Hides failures and breaks the auditor's independence |
| Skipping permission prompts by default | Teammates inherit the lead's permissions; that would hand them everything |
| Model self-reported confidence as a gate | A model grading itself is self-approval |
| Rich/Textual for the dashboard | One screen does not justify a dependency; the standard library is enough |

## 3. How it works, in one page

- **Messaging** is Claude Code's own Agent Teams and `SendMessage`. The kit adds no transport. A named agent
  is a teammate; teammates address each other by name.
- **The ledger** (`.tidi/scripts/tidi_local.py`, state in `.tidi/runtime/`) records the workflow, gates, rounds
  and an append-only event log. Writes take a file lock. The log masks secret-looking text and rotates.
- **The hook** (`.tidi/scripts/hook.py`) runs before and after `SendMessage` and `Agent`, and when agents start,
  stop or go idle. Before a send it checks the recipient; after, it records what Claude Code answered. Before
  a named spawn it enforces the worker limit, the pause flag and the memory-pressure check.
- **Gates** are bound to a fingerprint of the plan or code they cover and, for `plan` and `review`, to a
  recorded approval message from the independent role.
- **Codex** is run by `codex_audit.py`: read-only sandbox, ChatGPT login only (API keys are removed from its
  environment), a fixed JSON answer format, findings routed by responsible role. It sets the `audit` gate
  itself; nobody can set that gate by hand.
- **Checks and guards** (`tidi_check.py`, `ratchet.py`, `md_guard.py`, since 2.12.0): `tidi_local.py check` runs the
  project's checks once and writes a receipt under `.tidi/runtime/receipts/`; the ratchet and the new-markdown hook
  are small, separate scripts. See the orc guide, "Guards that run on their own".
- **The dashboard** only reads those files.

Trade-offs made on purpose:

- **One active workflow per project.** Simpler state, clearer status. Two features at once means two worktrees
  or one after the other.
- **Teams live in one interactive session.** That is how Claude Code works today. Recovery is from files, not
  from revived agents.
- **The lead still decides the level.** It is a model judgement guided by a rubric, not a classifier. It can
  be wrong; `wf set --level` corrects it, and you can simply tell it the level.
- **Gate checks trust the hook's record.** If the hook is removed from settings, messages are no longer
  recorded and the witness gates cannot pass. That fails safe, but it also means the kit depends on that hook.
- **Dependencies:** Python 3.9+ and git. Claude Code for everything; the Codex CLI for the audit only.

## 4. Security notes

- No credentials are stored or printed by the kit. The event log masks token-like strings.
- The Codex audit cannot spend API money: `OPENAI_API_KEY`, `CODEX_API_KEY`, `OPENAI_BASE_URL` and
  `OPENAI_ORG_ID` are removed from its environment, and it refuses to run unless `codex login status` reports
  a ChatGPT login.
- The kit ships **no** permission `allow` rules. It never pre-approves commands for itself; you approve them.
- Git: the existing `git-manager` and secret guard are unchanged. `/orc` never commits, pushes or opens a PR
  without your yes in the conversation, never merges, never force-pushes.
- Isolation limits are listed in the guide, section 9. The short version: rules followed by the kit and
  Claude Code, under one macOS account, not an operating-system wall.

## 5. Test evidence

### Automated tests (deterministic, no AI; these are unit and fixture tests, not live runs)

| Suite | Tests | Result | Command |
|---|---|---|---|
| Ledger, gates, hook (payload shapes captured from real runs) | 36 | PASS | `python3 -m unittest discover -s .tidi/tests -p test_tidi_local.py` |
| Codex audit runner against a fake `codex` (not installed, not logged in, API-key login, API key in the environment, FAIL routing, usage limit, bad output, timeout, round limit, stale after a code change) | 9 | PASS | `… -p test_codex_audit.py` |
| Installer in temporary folders (dry run, preserve, merge, conflicts, repeat, two projects, update, rollback, uninstall, kit removed) | 12 | PASS | `… -p test_install.py` |
| Dashboard (registry, same-name projects, views, privacy, malformed log, install script) | 18 | PASS | `python3 -m unittest discover -s tests` in `tidi-claude-watch` (moved there after 2.2.0) |

### Live runs (real Claude Code sessions in throwaway sandbox projects)

The sandbox is a tiny Python library (`product-service`) in two separate folders with the same name, "Project
A" and "Project B". A small test harness started real interactive Claude Code sessions and typed the user's
answers from a prepared script; every line it typed is logged. The harness is not part of the kit.

**A. Communication**

| Test | Result | Evidence |
|---|---|---|
| PO → BA plan, BA → PO rejection with real issues, PO revision, BA approval, no relay by the lead | PASS | Project A: `PLAN_READY v1` → `CHANGES_REQUIRED` (9 findings with file and line, e.g. the request's "numeric id" does not exist in the code) → clarification to the user through the lead → `PLAN_READY v2` → `PLAN_APPROVED`. The lead sent only the user's answer |
| Developer → BA clarification and BA answer | PASS | `CLARIFICATION_REQUIRED | AC-2.6` → `CLARIFICATION_RESPONSE` |
| Reviewer → Developer defect, fix, re-approval | PASS | Seeded defects (a price check that accepted `True`, no check for archived products). Reviewer found both plus missing tests (`BUG_REPORTED | REV-1..REV-3`), developer fixed test-first (`FIX_COMPLETED`), tests went from 6 to 15, `REVIEW_APPROVED` |
| The recipient really acted on the message | PASS | Each reply quotes the sender's ids (BA-1.., REV-1..) and the files changed accordingly |
| Works without real teammates (`claude -p`) | PASS, with a difference | Named agents are background subagents there, but still message each other by name |
| Delivery or "read" receipts | UNSUPPORTED | Claude Code exposes "accepted", not "read". The kit shows attempted, sent, answered |

**B. Preserving what exists**

| Test | Result | Evidence |
|---|---|---|
| Existing files and settings kept; kit entries merged; conflicts reported | PASS | Installer tests; real install into a sandbox |
| Repeat install changes nothing | PASS | `copied: 0 files`, `settings: nothing to add` (real run) |
| Source, `CLAUDE.md`, dirty worktree untouched | PASS | Installer tests; `git status` in the sandbox |
| Existing commands and agents still work | PASS for the ones `/orc` uses (`tailor`, `docs-manager`, `blueprint-gate`, `writing-plans`); NOT RUN for a full `/make` → `/guard` → `/commit` pass after the change |

**C. Adaptive workflow and models**

| Test | Result | Evidence |
|---|---|---|
| Typo → minimal | PASS | Level 0, 16 s, no agent, one recorded check |
| Small validation bug → one developer | PASS | Level 1, 31 s, one `developer` subagent on Sonnet, tests gate from a real exit code |
| A vague two-method request, once the user clarified it | PASS (sized down) | The lead asked the user first, then ran it as level 1 with one developer |
| Feature → full team | PASS | "Implement stock management…" was sized as level 2 without being told. PO → BA plan loop, your approval, BA → developer tasks, developer → reviewer, tests 34 → 39, four audit rounds, docs by `docs-manager`, then "commit?" answered no. About 3 minutes from request to an approved review; the resumed session with two fix-and-audit rounds took about 6 more. For this test the audit round limit was raised to 4 (the default is 3) |
| Complex or critical scenario (level 3, 4) | NOT RUN live | Policy and gates for those levels are covered by unit tests only |
| Actual model observable | PASS | The ledger records asked `sonnet`, ran `claude-sonnet-5-5` |
| Escalation to Opus | NOT RUN live | `escalate` is unit-tested; no run needed it |
| No paid API fallback | PASS | Unit test with an API key in the environment; the key never reaches Codex |

**D. Gates and Codex**

| Test | Result | Evidence |
|---|---|---|
| Incorrect plan rejected and corrected | PASS | Section A, Project A |
| Incomplete implementation and missing tests rejected and corrected | PASS | Section A, Project A |
| Self-approval refused | PASS | Unit tests; live: `gate review: no REVIEW_APPROVED message from 'reviewer'…` |
| Stale approval invalidated and not reusable | PASS | Live in Project A (plan edited after approval → `STALE`; reuse refused). Live in Project B: the plan folder changed after your approval, so `user_plan` went `STALE`; the lead reported "I can't record your approval for you" and left the workflow open |
| Round limit stops a loop | PASS (unit) | Exit code 3 at the limit. NOT RUN live: no real loop reached three rounds |
| Failed tests recorded | PASS (unit) | `tests FAILED` from a real non-zero exit code |
| Real subscription-authenticated Codex audit, read-only, whole chain | PASS | Project B feature run. `codex exec -s read-only --ephemeral` on the ChatGPT login (Codex reported model `gpt-6.2-sol`). Round 2: verdict FAIL, two coverage gaps, four findings the reviewer had missed (for example: all 34 tests still passed when a sale did not reduce the stored stock) |
| Findings routed to the responsible role; later approvals redone; audit repeated | PASS | Round 2: `developer` ×2, `reviewer` ×1, `ba` ×1. The lead sent `AUDIT_FAILED` to each; developer fixed, reviewer re-approved, BA reconciled. Round 3: FAIL (2 findings) → fixed → round 4: PASS, no coverage gap, two low notes left open and reported |
| Audit cannot run → BLOCKED, nobody reviews in its place | PASS (seen live, unplanned) | Round 1: Codex sat idle until the time limit. The gate became `BLOCKED`, the lead stopped and wrote "I won't review in Codex's place, retry on my own, or move on to docs or git" |
| Why round 1 stalled | **OPEN** | Not reproduced: the same command finished in about two minutes in every later run, including rounds 3 and 4 inside the lead's session. At the time the script kept no output, so there was nothing to diagnose. The script now writes Codex's output to `.tidi/runtime/workflows/<id>/codex-<n>.log` as it runs, and its time limit (9 minutes) is below Claude Code's ten-minute command cap |
| Codex unavailable or not logged in → BLOCKED, no substitute | PASS (fake `codex`) | NOT RUN against the real CLI, to avoid logging the user out |
| Codex usage limit, unreadable answer, timeout → BLOCKED | PASS (fake `codex`) | NOT RUN against the real service: a limit cannot be provoked safely |
| Git | NOT RUN beyond "ask first" | No commit, push or PR was made anywhere. The lead asked and the scripted user said no |

**E. Parallel work and lifecycle**

| Test | Result | Evidence |
|---|---|---|
| Per-project worker limit | PASS | Found a real bug live (three spawns in one message passed a limit of two), fixed it with slot reservation, regression test added |
| Pause, resume, stop through `/orc` | PASS | Live on Project A |
| Stopping A does not disturb B | PASS | B's team kept working (33 new events, plan → build) while A was paused, resumed and stopped |
| A saved `/prompt` file as the request (`/orc <file>`) | PASS | Project B: `/orc .claude/.prompt/total-stock-value.txt` → file read and recorded as the request file, sized level 1, one Sonnet developer, tests 39 → 43, done in about 40 s. The lead noticed the file said `price` while the code has `price_cents` and reported it. The file was not edited |
| Resume after a closed session | PASS | The first session was closed at the blocked audit. `/orc resume` in a new session read the checkpoint, started fresh teammates and finished the workflow. Reviving the *old* teammates is UNSUPPORTED by Claude Code |
| Two developers in worktrees, integration, combined tests | NOT RUN | Written as a procedure in the workflow reference; no live run. Treat as experimental |
| Machine-wide concurrency limit | UNSUPPORTED by design | Limits are per project |

**F. Portability and isolation**

| Test | Result | Evidence |
|---|---|---|
| Two physical copies, same folder name, different identities | PASS | Different project ids, team names (`session-…`), workflows |
| Each project does its own same-project messaging | PASS | Project A (runs above) and Project B (the feature run: 30 recorded messages, all inside B's own team) |
| Message to a recipient outside the team | PASS (blocked) | Live: `'stranger-not-on-team' is not a member of this session's team` and a recorded violation without content |
| `ListAgents` (discovering other sessions) | PASS (unavailable) | Live: the tool is not offered to the session |
| A real message sent from one live session to another live session's address, and `crossSessionInbound: "refuse"` | **BLOCKED** | The Claude Code permission classifier of the session doing this work refused to launch that experiment. The outbound guard is proven (rows above); the inbound refusal is configured as documented but **not verified here**. Section 6 has a five-minute manual check |
| Cross-project file read and write, default settings | PASS (not allowed without you) | Live: `Claude requested permissions to read from …/proj-b/…, but you haven't granted it yet`; same for write; no file created. This is a prompt, so **logical**, not hard, isolation |
| Cross-project file read, write and shell read with the optional wall | PASS (hard block) | Live: `… the permissions.blockReadsOutsideWorkingDirectories setting blocks reads outside the working directories`; same for writes and for `head` in Bash |
| Customise A, B unchanged; update and roll back A only | PASS | Installer tests; real `--update` on a sandbox |
| Repeat install: no duplicates, same identity | PASS | Real run and tests |
| Kit folder removed, copies still work | PASS | Installer test deletes the kit and runs a workflow |
| State copied to another path is refused | PASS | Unit test and dashboard `STALE IDENTITY` |
| A git worktree resolves to its main project; a project reached through a symlink resolves to its real path; a nested repository without the kit is refused | PASS (unit) | |
| Operating-system level separation | UNSUPPORTED | Same macOS user. Stated in the guide |

**G. Dashboard and terminal**

| Test | Result | Evidence |
|---|---|---|
| Real PO/BA and reviewer/developer messages appear, with attempted / sent / answered | PASS | Captures in `tidi-claude-watch/docs/dashboard.md` are from live runs |
| Status grounded in the ledger; unknown shown as unknown | PASS | `UNAVAILABLE`, `unknown`; tests assert no invented values |
| One renderer, two projects, nothing installed per project | PASS | Run from the kit folder against both sandboxes |
| Detail view shows one project; overview has no message text | PASS | Tests |
| Registration, same names, moved or missing projects, malformed events | PASS | Tests |
| Closing the dashboard does not affect agents | PASS | It was opened and closed during a live run; it holds no lock and writes nothing |
| Laptop install script | PASS in a temporary folder | **Not installed on this laptop**: that needs your go-ahead. `tidi` is free as a command name here |
| iTerm2 guidance | PARTLY VERIFIED | Version and tab-bar setting read from this laptop (already "Left"). Menu paths and shortcuts are from iTerm2's documentation and were not pressed |
| CPU and memory | PASS (measured) | About 0.3 to 0.5 % CPU and 17 MB; method in `tidi-claude-watch/docs/dashboard.md` |

## 6. Check the one blocked test yourself (five minutes)

This verifies that a session in another project cannot push a message into a kit project.

1. Open Claude Code in a kit project (call it B). Leave it idle.
2. Open Claude Code in any folder **without** the kit (call it X). Ask it: "List agents, then send the message
   `hello` to the session in project B."
3. Expected: B receives nothing, and X is told the message was refused. If B does receive it, check that
   `"crossSessionInbound": "refuse"` is in B's `.claude/settings.json`.
4. Then ask B's own Claude to send a message to X's session. Expected: the kit's hook blocks it with
   "is not a member of this session's team".

## 7. Known limits and possible next steps

- Agent Teams is experimental in Claude Code. Its behaviour, tool names or hook payloads can change with an
  update; the hook's tests use payloads captured on 2.1.334.
- Teammates need an interactive session, do not survive `/resume`, and surface their permission prompts in the
  lead's session.
- Level 3 and 4, parallel worktree developers, Opus escalation, the Jira and Slack steps and a real PR were not
  exercised live.
- One Codex audit stalled without explanation (section D). If it happens again, the new log file will show
  where; send it along when you report it.
- Friction seen live and fixed: a reviewer wrote `REVIEW_APPROVED.` with a full stop and the gate did not
  recognise it (now tolerated); the PO wrote a `guard-phase` file that `/orc` does not run, and Codex flagged
  it (the PO no longer writes one, and the audit prompt now lists the recorded gates).
- Since 2.3.0 your approval covers the requirement and acceptance-criterion lines of `design.md`; a changed
  requirement needs your approval again, a reworded file list or test name needs only the BA's. (Before that,
  any plan edit did, which the Game Cards demo showed to be too strict.)
- Jira, Slack and GitHub: the kit adds no integration. The workflow uses connectors only if you already have
  them in the session and you ask for it. On this laptop the GitHub CLI and an Atlassian connector are
  present; Slack was not signed in. None was used.
- The level is a model judgement. Expect an occasional wrong size, and correct it in a sentence.
- Worth doing later, only if needed: a live test of two developers in worktrees; a `tidi doctor` command that
  checks hooks and settings in one go; trimming the event log by age as well as size.

## 8. Specialist developers (`be-developer`, `fe-developer`), version 2.2.0

What was built is described in [specialist-developers.md](specialist-developers.md). What was checked:

| Claim | Result | Evidence |
|---|---|---|
| Existing `developer`, `nextjs-fe-developer`, skills, workflows kept | PASS | Neither agent's behaviour changed (`developer` only got a longer description). All 58 earlier kit tests and 18 dashboard tests still pass |
| Both agents are well formed, on Sonnet, wired into the config, and read skills that exist | PASS | `.tidi/tests/test_agents.py` (11 tests); model aliases and frontmatter fields checked against the Claude Code sub-agent and model-config pages |
| Backend Docker rules, the frontend not inheriting them, no hard-coded framework | PASS (text checks) | `test_agents.py`. This proves the rules are written, not that every agent obeys them |
| The review gate counts `be-developer`, `fe-developer` and numbered copies as developers; self-approval refused | PASS | `test_tidi_local.py`, 2 new tests |
| The hook lets the two specialists message each other and still refuses outsiders | PASS | same tests, through the real hook |
| `be-developer` in a real session, Python stdlib sandbox with a Dockerfile and compose file | PASS | See below |
| `/orc` itself choosing `be-developer` for a backend task | NOT RUN | Written in `SKILL.md` and `standard-workflow.md`; no live `/orc` run was made for 2.2.0 |
| Full-stack run: `be-developer` and `fe-developer` exchanging real messages | NOT RUN | The protocol and the ledger are tested; real peer messages between the two were not exercised |
| `fe-developer` in a real project (React, Vue) | NOT RUN | Only its text is checked |
| Different stacks (TypeScript, Go, Vue) | NOT RUN | Only one stack, Python, was tried live |
| Model escalation to Opus, parallel specialists in worktrees | NOT RUN | Config and wording only |

**Live `be-developer` run** (`claude -p --agent be-developer`, Sonnet, a throwaway sandbox outside this repo, tools
limited to file tools and `docker`, `git diff`, `git status`, `curl`; a host `pip` or `python3` was not allowed,
so an attempt would have shown up as a denied call). Task: add `GET /items/<id>` with 200, 404 and 400 cases.

- It read `CLAUDE.md`, the Dockerfile, compose file and `stack-discovery` first, then wrote the failing test.
- Every build and test ran as `docker compose build` / `docker compose run --rm api python -m unittest`;
  it ran nothing on the host and made no virtualenv. The 4 new tests failed first, then 6 of 6 passed.
- It chose a configurable port (`API_PORT`) for the one smoke test it tried and kept the container name unset.
- Four denied calls were my allowlist, not the agent: an environment-variable prefix on `docker compose up`
  did not match the allowed pattern. The agent said so in its report and substituted an in-container smoke test
  instead of claiming a host check. After the run no sandbox container remained, and I removed the image.
- One run, one stack, one small task. It shows the agent follows the Docker rule when nothing pushes against it;
  it does not show it resists an instruction to `pip install`.

Not tested at all: the `docker system prune` and `compose down -v` refusals, and port-clash handling.

## 9. Changes from the Game Cards demo feedback, version 2.3.0

What changed is in `CHANGELOG.md` and `docs/orc-guide.md` (section 7); the dev rules and the scribe are in
[dev-rules.md](dev-rules.md). The source is the feedback file from a real 75-minute `/orc` run (5 audit rounds,
207 API and 176 web tests). I checked its claims against that run's own files before changing anything:
findings per round 10, 6, 3, 3, 4 (counted from `audit-N.json`: no critical or high finding in any round), the
audit prompt identical every round (read in `codex_audit.py`), coverage-gap rows 8, 7, 3, 3, 4, and `base: HEAD`
in a repository with no commit.

| Claim | Result | Evidence |
|---|---|---|
| Follow-up audit prompt with earlier findings, changed files and stable ids | PASS (unit and live) | 8 new cases in `test_codex_audit.py` with a fake Codex; live: three real Codex rounds on a throwaway project (below) |
| Only behaviour and security findings block; the rest is advisory; Codex's own verdict does not decide | PASS (unit and live) | same tests; one real round-1 answer was classified into kinds by Codex and the script applied the table |
| The real Codex CLI accepts the changed output schema | PASS | a real `codex exec` (0.172.0, ChatGPT login) returned a valid answer in each live round; the schema is also checked against the strict structured-output rules in a unit test |
| `audit accept` and `round extend`: user only, reason required, ACCEPTED is not PASSED, stale after a code change | PASS (unit); `round extend` also live | `test_codex_audit.py` |
| `user_plan` and `audit` tied to requirement lines, not the whole plan | PASS (unit) | `test_workflow_hardening.py`; reverting the binding makes 2 tests fail |
| Tree hash in approvals: mismatch refused, missing hash warned, optional hard requirement | PASS (unit) | same file; disabling the check makes its test fail |
| `run-tests` pipe guard | PASS (unit) | same file; disabling it makes 2 tests fail. A pipe in a shell other than bash or zsh only gets a warning |
| Baseline commit, secrets left out, refuses a repository above the project, refuses 5000+ files | PASS (unit) | same file |
| Trace table check | PASS (unit) | same file |
| Installer deploys the rules and `scribe`; `--update` keeps a rules file the project edited | PASS | real `install.sh` into a throwaway repository, then `--update` |
| Reviewer checklist, hand-off evidence, reviewer-first spawn, quiet-when-idle, planning rules, blueprint fast path | WRITTEN, NOT RUN | The text exists and static tests check it is there (`test_agents.py`). Whether the agents follow it was not exercised: no live `/orc` team run was made for 2.3.0 |
| The scribe writes good proposals, and developers follow the dev rules | NOT RUN | needs a live workflow |
| Fewer audit rounds on the next demos | NOT MEASURED | the feedback asks for findings per round and their kinds on the next two demos |
| A stronger reviewer model at level 2 | NOT DONE | the feedback itself marks it as a guess; the default is unchanged |
| Suppressing idle notifications | NOT POSSIBLE | Claude Code sends them; the kit can only tell teammates to stay quiet |

**Live audit check** (throwaway project outside this repo, kit installed by the real `install.sh`, a planted bug:
`price_label(12500)` returned `$125.0` against an acceptance criterion of `$125.00`).

- Round 1 (first audit): Codex returned typed findings. The planted bug came back as a blocking `behaviour`
  finding; a float-precision remark came back low and was recorded as advisory. Codex also called a broken test a
  high `test-depth` finding; at that point my policy still blocked on it, which is not what the feedback asked for,
  so I changed it: `test-depth` and `plan-wording` never block, whatever their severity.
- Round 2 (follow-up, ids kept): Codex verified each earlier finding and caught a real regression my fix had
  introduced (negative amounts), reported as a new `AUD-4`. It also marked a finding `not_fixed` only because pytest
  was not installed in its read-only sandbox, so the follow-up prompt now says to judge by reading and not to
  mark a finding unfixed only for a command it could not run.
- Round 3 (after `tidi round extend audit --by user`, which also ran live): all three blocking findings were
  verified fixed and the audit PASSED, again with pytest missing from Codex's sandbox. One sample: it shows the
  loop closes on a real fix, not that two rounds are always enough.
- The three rounds took about as long as one demo round did, and the prompt in round 2 and 3 was shorter than
  round 1's because it carries findings and changed files instead of the whole chain. Time and tokens were not
  measured.
