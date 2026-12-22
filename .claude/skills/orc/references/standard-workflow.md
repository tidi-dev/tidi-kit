# /orc standard workflow (levels 2, 3 and 4)

Follow the steps in order. `tidi` means `python3 .tidi/scripts/tidi_local.py`. Each step ends with something
you can check; do not move on while it is open.

## Before you start

1. **Blueprint.** Run the `blueprint-gate` skill and continue only when it reports Proceed or Skip.
2. **Starting point.** If `tidi wf start` printed "No commit exists yet", ask the user once: "This project has no
   commit, so `git diff` and parallel worktrees have nothing to start from. Create a baseline commit now?"
   On a yes run `tidi baseline` (it prints what it would commit and what it leaves out, such as `.env`), show
   that to the user, then `tidi baseline --yes`. On a no, go on: the kit keeps a file snapshot, the audit works
   from it, and parallel developers are not used.
3. **Plan folder.** Choose `plans/<YYMMDD-HHMM>-<short-kebab-name>/` (local time; get it with a plain
   `date +%y%m%d-%H%M` and then type the folder name out) and record it with the names you will use:
   `tidi wf set --plan-dir plans/<folder> --roster po,ba,<the developers you will use>,reviewer`
   (see "Which developer" below; for example `po,ba,be-developer,fe-developer,reviewer`).
   Keep every `tidi` command plain: one command per call, no `$(…)`, no `${…}`, no `&&` chains. Plain
   commands pass permission checks quietly; clever ones stop and ask the user.
4. **Level 3 and 4: research first.** Start the `researcher` agent as an ordinary subagent (no `name`) with
   the open technical questions and the plan folder; it writes `reports/research-<topic>.md`. The PO reads it.
5. **Level 4: risk first.** Write `plans/<folder>/risk.md` with the user: what could be lost, how each
   high-risk step is undone, what is tested on a copy first, and who says go. Record it:
   `tidi gate set risk APPROVED --by user --evidence plans/<folder>/risk.md`.

## How to start a teammate

A teammate is an Agent call **with a `name`**. That name is its address for `SendMessage`. Take the agent
type and the model from `tidi policy --level <n>`:

| name | subagent_type | notes |
|---|---|---|
| `po` | `po` | |
| `ba` | `ba` | |
| `be-developer` | `be-developer` | server-side tasks; runs everything in Docker |
| `fe-developer` | `fe-developer`, or `nextjs-fe-developer` once `/kickoff` has tailored it | browser-side tasks |
| `developer` | `developer` | only for tasks that are neither (scripts, CI, docs-as-code, config) or when no specialist fits |
| `reviewer` | `tailor` | always in `review` mode |

Every spawn prompt starts with this block, filled in, followed by one line that is specific to the role:

```
You are on an /orc team. Read .claude/skills/orc/references/team-protocol.md first and follow your role's section.
Your name: <name>. Teammates: <every teammate of this workflow, names and roles, the reviewer included even if it
starts a moment later>. The lead is main. Round limit: <n from tidi policy>.
Read .claude/rules/dev-rules.md (and dev-rules-be.md or dev-rules-fe.md for your side) before you start.
Plan folder: plans/<folder>/. Workflow: <workflow id>.
User request, verbatim: "<the request>"
Request file (only if the user gave one; read all of it, it is the request): <path>
```

Things that are true about teammates, so plan for them:

- They are real only in an interactive Claude Code session. In `claude -p` a named agent is an ordinary
  background subagent; direct messages still work there, but there is no teammate panel.
- A teammate that has nothing to do goes idle and wakes when a message arrives. Idle is normal; do not nudge.
  Idle notices that only repeat a hand-off you already received carry nothing new: do not answer them, and do not
  let them restart a conversation. (The kit cannot suppress them; the protocol tells teammates to stay quiet.)
- Their permission prompts appear in **your** session. Answer them or they wait.
- The hook allows at most the configured number of *active* named workers. If a spawn is refused for the
  limit, wait for a worker to go idle and try again; do not work around it.
- They do not survive `/resume` or a closed session. See "Resume".

## Which developer

Decide from the BA's task list (each task says its files and what it is), not from the request's wording alone.
The aim is the fewest workers that keep the work correct.

| Task is mostly | Start | Example |
|---|---|---|
| server: API, business logic, database, migration, backend test, container config | `be-developer` | "CRUD APIs for products", "fix transaction handling" |
| browser: component, page, state, form, styling, accessibility, client rendering | `fe-developer` (or the tailored `nextjs-fe-developer`) | "responsive product page", "stop needless re-renders" |
| both | both, with the contract owner named in the task list | "product APIs and UI" |
| neither, or tiny | `developer`, or the lead for level 0 | scripts, CI, config, a docs typo |

- Never start both specialists for a task that touches one side. For a full-stack feature start both
  together, as soon as the BA's task list names a backend track and a frontend track with no shared file: the
  frontend builds layout and components while the backend builds schema and API, and they meet at `contract.md`
  and the API constants file (see `ba.md` steps 2a and 3). The frontend does not wait for the backend's compose files or scaffold.
  Start the second specialist later only when the BA's list gives a stated reason.
- In a framework that mixes both sides in one app (Next.js, Nuxt, SvelteKit), split by responsibility: route
  handlers and data access go to `be-developer`, components go to `fe-developer`. If a task cannot be split
  cleanly, give it to one developer and say so.
- A project whose `/kickoff` tailored `nextjs-fe-developer` keeps using it for UI. Do not run it and
  `fe-developer` on the same task.
- The worker limits count only *active* workers; idle teammates do not count. `limits.max_active_workers` is the
  total (default 10, 0 = no limit) and `limits.max_active_per_role` caps clones of one role (default 5 each for
  `developer`, `be-developer` and `fe-developer`, 0 = no limit). A refused spawn says which limit it hit; wait
  until one is idle, or raise the number in `.tidi/config.json` if the machine has room. Each clone uses
  tokens and memory, so start only as many as the BA's task list has independent modules.
- Model: `sonnet` by default for both; `tidi policy` prints it. `haiku` (`routine_model`) only for formatting, text and
  other repetitive low-risk edits. Escalate with
  `tidi escalate --role be-developer|fe-developer --reason "<evidence>"` after two failed different
  approaches or for the cases the agent file lists.

## Step 1: requirements and plan (PO and BA talk directly)

1. `tidi wf set --phase plan`. Start `po` and `ba` in one message. Tell `ba` to wait for `PLAN_READY`.
2. Wait. The PO writes `design.md` (requirements `R-n`, acceptance criteria `AC-n.m`) and the plan **one file
   at a time**, sending `PLAN_READY` to `ba` as each file is done. The BA reviews each part while the PO writes
   the next (design while the PO writes the plan, phase 1 while it writes phase 2), answers the PO directly
   with `CHANGES_REQUIRED`, and approves after the PO's final `PLAN_READY`. You do not read the plan for them
   and you do not carry messages.
3. If a teammate sends you `CLARIFICATION_REQUIRED`, ask the user the questions as they are. Send the user's
   answer back with `SendMessage` as `CLARIFICATION_RESPONSE`, adding no decision of your own.
4. Each time the BA sends the PO another `CHANGES_REQUIRED` (you see it in `tidi messages`), count it:
   `tidi round plan`. At the limit, stop the loop and show the user the open findings.
5. When `ba` sends you `PLAN_APPROVED`: `tidi gate set plan APPROVED`. The script accepts this only if that
   message from `ba` really exists and is newer than the PO's last `PLAN_READY`. The approved version is now
   frozen: a later edit to the plan files makes the gate stale.
6. **The user approves the plan.** Show the plan path, the requirement list, the BA's task list and the open
   assumptions. When the user says yes, write the approval marker the plan templates ask for, then
   `tidi gate set user_plan APPROVED --by user`. Nothing is built before this.
7. Stop `po` with `TaskStop` (its work is done). Keep `ba`: developers will ask it questions.

**Plan edits after approval.** The user's approval (`user_plan`) is tied only to the requirement and
acceptance-criterion lines of `design.md` (`R-n`, `AC-n.m`). Changing a file list, a test name or a command in
the plan makes the BA's approval stale, not the user's. So: collect wording corrections found during the build
(developers list them in their hand-offs; the BA keeps the list) and apply them in ONE edit at the end of the
build, followed by one BA re-read and one `PLAN_APPROVED`. Do not edit and re-approve after every finding. If a
requirement or an acceptance criterion changes, the user approves that change again (show them only those lines).

## Step 2: build (developer asks BA directly)

1. `tidi wf set --phase build`. Start `reviewer` FIRST: its role line is
   "Wait for IMPLEMENTATION_READY; the plan folder is ...; the report path is ...". It has nothing to do yet and
   goes idle at once, so it does not use a worker slot. Then start the developer(s) the BA's task list names, each
   with the full roster in its spawn prompt. Developers started before the reviewer exists cannot message it,
   and then every hand-off goes through you, which the protocol forbids. Role line for a developer: "Wait for
   TASK_ASSIGNED from ba." Then message `ba`: developers are ready, send the assignments.
   (If a spawn is refused for the worker limit, start the rest in the next message, once a teammate is idle.)
2. Default for a small plan: one developer, tasks in dependency order. For a full-stack plan with modules the BA's
   task list is the schedule: start the foundation developers first (`be-developer-1` and `fe-developer-1`, which
   share no file), and as each foundation task the BA names is done, start a clone for each module task that
   depends only on it (`be-developer-2`, `be-developer-3`, `fe-developer-2`, ...), in worktrees. See "Parallel
   developers". The contract, `plans/<folder>/contract.md`, is the BA's; developers read it and never edit it.
3. The developer works test-first, asks `ba` directly when the plan is unclear, and sends
   `IMPLEMENTATION_READY` to `reviewer` when the tasks are done, with the evidence the protocol asks for (tree
   hash, command output, the mutation it tried, the class it swept).
4. If the developer reports that the plan cannot be built as written, that is a plan change: send it to the
   BA, and if a requirement changes, reopen step 1 for that part (`tidi gate set plan CHANGES_REQUIRED`).

## Step 3: tests and review (developer and reviewer talk directly)

1. `tidi wf set --phase review`. Run the project's tests yourself on the combined work:
   `tidi run-tests -- <the project's test command>`. A red run goes back to the developer.
2. The reviewer reads the real diff, runs the tests, works through its checklist (a trace table with a
   mutation for every acceptance criterion, the dev rules, destructive plan steps, the class sweep), and sends
   `BUG_REPORTED` to the developer or approves. The developer fixes and answers with `FIX_COMPLETED`. Count each
   `BUG_REPORTED`: `tidi round review`.
3. When `reviewer` sends you `REVIEW_APPROVED`: run `tidi trace check plans/<folder>/reports/code-review.md`
   (a row with an empty cell means the reviewer approved without the evidence: send it back), run the tests
   again (`tidi run-tests -- …`; give the command itself, not a pipe: a pipe records the last command's exit
   code), then `tidi gate set review APPROVED`. The script checks the message is from the reviewer, newer than
   the developer's last hand-off, and, when the approval cites `tree:<hash>`, that it is the tree on disk now.
4. **Guard candidates.** From `plans/<folder>/reports/code-review.md`, collect the findings whose `Prevent by:` kind
   is `type`, `lint` or `hook` into a `Guard candidates` table (finding id, kind, the check) in your note, and keep
   it for the final report. A kind `test` is not a candidate: the fix already adds that test (R3). Ask the user
   once: add them as a task now (a plan change, so the gates run again), or leave them to the `scribe`, which
   proposes the rule or tool at the end. The default is to leave them. No candidates: say nothing.

## Step 4: independent audit (Codex is not a teammate)

1. `tidi wf set --phase audit`, then:

   ```bash
   python3 .tidi/scripts/codex_audit.py --review-report plans/<folder>/reports/code-review.md
   ```

   It runs the Codex CLI read-only on the ChatGPT login, in this project only, and sets the `audit` gate
   itself. It usually takes several minutes and stops by itself after nine (`limits.codex_timeout_sec`), so
   give the command a ten-minute timeout (600000 ms) and wait. Silence while it runs is normal.
   **How the audit works.** The first round is exhaustive: Codex lists every behaviour and security problem it
   can verify and sorts each finding into a kind (`behaviour`, `security`, `test-depth`, `plan-wording`, `design-level`). Round
   2 is a follow-up: Codex gets the earlier blocking findings and the files that changed since, says for each
   one fixed or not, checks the changed files for regressions, and reports something new only if it is critical
   or high. Finding ids (`AUD-n`) are numbered by the script and never change. What blocks: a critical or high
   behaviour or security finding in any round, a medium one in round 1, a blocking finding still not fixed, and a
   requirement that is not delivered or misread. Everything else (low findings, and every `test-depth`,
   `plan-wording` or `design-level` finding whatever its severity) is **advisory**: printed and written to the
   report, never sent as a must-fix, never failing the audit. A `design-level` finding means the fix would change
   an approved requirement or add something the plan or `BLUEPRINT.md` leaves out of scope (for example
   concurrent-edit protection in a demo); the script lists it under "Needs your decision". Codex reads
   `BLUEPRINT.md` for the project's scope, and judges severity against it. The default is two rounds
   (`limits.audit_rounds`). The script marks the `audit` gate RUNNING while Codex works.
2. **PASSED** (or ACCEPTED, after the user accepted the open findings): go to step 4b.
3. **FAILED:** the output lists each blocking finding under "Send to <role>" and the advisory ones below.
   **Triage first, after round 1.** Before sending anything, read the list once. If any blocking finding's fix
   would change an approved requirement or acceptance criterion (the `user_plan` gate would go stale), or build a
   capability the plan lists as out of scope, or if the output has a "Needs your decision" list, put those
   findings to the user in one short table (`AUD-n`, what the fix changes, your suggestion) and let them choose
   for each: fix it (a plan change, then the gates again), accept it (a blocking one: `tidi audit accept --findings
   AUD-n --by user --reason "<their words>"`; a `design-level` one is already advisory, so only list it in the
   final report as a known limit), or drop it. Send only the rest to developers. Findings that are plain code
   defects inside the approved requirements need no triage: send them at once. This saves the rounds a
   developer would spend on a finding that cannot be closed without the user.
   Send each group to that teammate with `SendMessage`, first line `AUDIT_FAILED | <ids> | audit round <n>`, and say
   in the message: "each id is a class: fix every field, create and update, API and UI, then hand off with the
   evidence from the protocol":
   - `po`: requirements are wrong. Start a fresh `po` if it was stopped, pointing at the plan folder. The plan
     gates reopen: redo step 1 for the affected requirements, then the steps after it.
   - `ba`: the plan or its check against the code is wrong. Redo the BA approval, then the steps after it.
   - `developer`: fix test-first, then the reviewer re-reviews (step 3).
   - `reviewer`: it missed something; it re-reviews with the finding in hand.

   Changed plan or code makes the earlier approvals stale; `tidi gate check` shows which. Redo those gates,
   then run the audit again. The script stops after the configured number of audit rounds.
   **When the limit is reached with blocking findings still open,** stop and show the user the open findings
   (`tidi audit show`). The user chooses: (a) accept them as known gaps, `tidi audit accept --all --by user
   --reason "<their words>"` (or `--findings AUD-1,AUD-3`), which sets the gate to ACCEPTED and puts the
   findings in the final report, or (b) one more round, `tidi round extend audit --by user --reason "<their
   words>"`, then run the audit again. Only the user's explicit words allow either command. Never edit
   `.tidi/config.json` to get past a limit, and never describe an ACCEPTED audit as passed.
4. **BLOCKED:** Codex could not run. Tell the user the reason it printed and stop at this gate. Do not review
   in its place and do not continue to docs or git.

## Step 4b: rules (scribe)

Once per workflow, after the audit is PASSED or ACCEPTED and before docs. Skip it, and say so, when the review
and the audit found nothing worth learning.

1. Start the `scribe` agent as an ordinary subagent (no `name`) in `propose` mode with the plan folder. It reads
   the review and audit reports and the current rules and writes `plans/<folder>/reports/rules-proposal.md`.
2. Show the user the proposal headings (new rules, promotions, removals, and which rules could go to the kit).
   The user approves per heading. Nothing changes without that.
3. Start `scribe` again in `apply` mode, quoting the user's approval and the headings approved. It edits only
   `.claude/rules/dev-rules*.md`. Moving a rule into the master kit is the user's own step, done by hand.

## Step 5: documentation

1. `tidi wf set --phase docs`. If the change needs docs (API, setup, config, examples, README), start the
   `docs-manager` agent as an ordinary subagent (no `name`) with the plan folder and the changed files. If
   nothing needs documenting, say so.
2. Check its report against the code, then `tidi gate set docs VERIFIED --evidence "<files, or 'none needed'>"`.
   If it found the code and the plan disagree, that is not a docs problem: reopen the gate it belongs to.

## Step 6: git (only with the user's yes)

1. `tidi gate check` must print "All required gates pass." Docs-only edits after the audit do not reopen the
   code gates; a code edit does. An audit shown as ACCEPTED counts as passing, and the report must say so.
   **Cleanup list.** Before committing, compare `git status --short` (or `tidi status` when there is no commit)
   with the plan's file lists: show the user every file the agents created that the plan does not name, and any
   generated leftovers (scaffold files such as an `AGENTS.md`, test databases, build output not ignored). The
   safety check can refuse an agent's `rm`; the user decides what to delete, and leftovers are named in the final
   report, not hidden. Also show the `Guard candidates` table from Step 3 and any `Follow-up:` lines from the
   developers' hand-offs (the more principled fix that was not done).
2. Show the user the summary and ask whether to commit and open a PR. Only after a yes, use the kit's own
   path: the `git-manager` agent (as `/commit` or `/draft-commit` does). It never pushes to `main`, never
   merges, never force-pushes, and its secret guard stays on.
3. Jira and Slack: only when the user asks and a connector for them is already set up in this session. Read
   the ticket for acceptance criteria at the start; post the summary and PR link at the end, to the ticket or
   channel the user names. Never guess a destination.
4. `tidi wf done` (it prints the accepted audit findings and writes `plans/<folder>/analysis.md`: the total time, and the time,
   turns and tokens of every agent, from Claude Code's transcripts), stop the remaining teammates (`ba`, the developers,
   `reviewer`) with `TaskStop`, and give the final report from `SKILL.md`.

## Parallel developers

Run several developers at once only when the BA's task list says the tasks share no file, none depends on a
task that is not done, the contract (`contract.md`) is written, and the work is big enough that waiting
matters. The usual shape for a full-stack plan:

1. **Wave 1, foundation.** `be-developer-1` and `fe-developer-1` start together. They build the shared files the
   contract lists (the constants file, shared types, error helper, database setup, test helpers, container
   files). They share no file.
2. **Wave 2, modules.** As each foundation task that a module needs is **approved** (you have seen the reviewer's
   `REVIEW_APPROVED` for it; a hand-off that is only "done" is not enough), start one clone per module task, each
   owning one folder: `be-developer-2` for `departments/`, `be-developer-3` for `employees/`, `fe-developer-2`,
   and so on, up to the limits. A clone does not edit the foundation or `contract.md`; if it needs a change it
   asks `ba`, and the foundation developer (still running, or restarted) makes it. Waiting for the approval costs
   a few minutes and saves re-running every module that was built on a defect in the foundation.
3. **Wave 3, integration.** The BA's integration task joins backend and frontend modules, then the tests run on
   the whole tree.

- Give each clone its own task ids and file list, and add `isolation: "worktree"` to each Agent call so each works
  in its own git worktree. Name each clone with its number: `developer-1`, `be-developer-2`, `fe-developer-3`.
- A worktree does not contain `.claude/` or `.tidi/` (they are not committed). Put the absolute path of this
  project in the spawn prompt and tell the developer to read the kit files and the plan from there.
- A worktree developer makes one checkpoint commit on its own worktree branch when its tasks pass. It never
  pushes. Its Docker compose project name contains its own name, with no fixed host port.
- Integrate one branch at a time into the main working tree without committing:
  `git merge --squash <branch>` then `git reset -q`. If a merge reports a conflict, stop: the file
  ownership was wrong; give the conflict to the BA.
- After every branch is in, run the tests on the combined tree (`tidi run-tests -- …`), and only then start
  review. Each clone may cite `paths:<hash>` from `tidi snapshot --paths <its folders>`; the review gate takes
  the whole `tree:<hash>`.
- When unsure, run the tasks one after another. Sequential work is always allowed.

## Resume

A closed or resumed session has lost its teammates; the files and the ledger are still there.

1. `tidi wf resume` prints the checkpoint: phase, gates, rounds. `tidi gate check` shows what is still valid.
2. Start fresh teammates only for the phase that is open. Point them at the plan folder and `reports/`
   instead of retelling history: "The plan in plans/<folder>/ is approved at v<N>; findings so far are in
   reports/…; continue from <phase>."
3. Never mark a gate from memory of the old session. If an approval message is not in this workflow's
   record, the role has to give it again.

## Level 3 and 4 additions

- The PO's design names the architecture choice and the alternatives it rejected; the BA checks it against
  the system as it is. For level 4 the plan includes the rollback of every high-risk step.
- The reviewer (and for level 4 also `po` and `ba`) runs on the stronger model from the policy.
- Level 4: before any step that cannot be undone, stop and get the user's go-ahead, then
  `tidi gate set user_release APPROVED --by user`. Rehearse on a copy first. Never run such a step from a
  teammate.
