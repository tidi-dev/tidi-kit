# /orc standard workflow (levels 2, 3 and 4)

Follow the steps in order. `tidi` means `python3 .tidi/scripts/tidi_local.py`. Each step ends with something
you can check; do not move on while it is open.

## Before you start

1. **Blueprint.** Run the `blueprint-gate` skill and continue only when it reports Proceed or Skip.
2. **Plan folder.** Choose `plans/<YYMMDD-HHMM>-<short-kebab-name>/` (local time; get it with a plain
   `date +%y%m%d-%H%M` and then type the folder name out) and record it with the names you will use:
   `tidi wf set --plan-dir plans/<folder> --roster po,ba,<the developers you will use>,reviewer`
   (see "Which developer" below; for example `po,ba,be-developer,fe-developer,reviewer`).
   Keep every `tidi` command plain: one command per call, no `$(…)`, no `${…}`, no `&&` chains. Plain
   commands pass permission checks quietly; clever ones stop and ask the user.
3. **Level 3 and 4: research first.** Start the `researcher` agent as an ordinary subagent (no `name`) with
   the open technical questions and the plan folder; it writes `reports/research-<topic>.md`. The PO reads it.
4. **Level 4: risk first.** Write `plans/<folder>/risk.md` with the user: what could be lost, how each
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
Your name: <name>. Teammates: <names and roles>. The lead is main. Round limit: <n from tidi policy>.
Plan folder: plans/<folder>/. Workflow: <workflow id>.
User request, verbatim: "<the request>"
Request file (only if the user gave one; read all of it, it is the request): <path>
```

Things that are true about teammates, so plan for them:

- They are real only in an interactive Claude Code session. In `claude -p` a named agent is an ordinary
  background subagent; direct messages still work there, but there is no teammate panel.
- A teammate that has nothing to do goes idle and wakes when a message arrives. Idle is normal; do not nudge.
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

- Never start both specialists for a task that touches one side. Start the second only when its first task is
  ready (for a full-stack feature, when the contract exists).
- In a framework that mixes both sides in one app (Next.js, Nuxt, SvelteKit), split by responsibility: route
  handlers and data access go to `be-developer`, components go to `fe-developer`. If a task cannot be split
  cleanly, give it to one developer and say so.
- A project whose `/kickoff` tailored `nextjs-fe-developer` keeps using it for UI. Do not run it and
  `fe-developer` on the same task.
- The worker limit (`limits.max_active_workers`, default 2) counts only *active* workers; idle teammates do
  not count. A full-stack feature with `ba`, `be-developer`, `fe-developer` and `reviewer` stays within it
  because they wait on each other. Raise the limit in `.tidi/config.json` only if spawns are refused.
- Model: `sonnet` by default for both; `tidi policy` prints it. `haiku` (`routine_model`) only for formatting, text and
  other repetitive low-risk edits. Escalate with
  `tidi escalate --role be-developer|fe-developer --reason "<evidence>"` after two failed different
  approaches or for the cases the agent file lists.

## Step 1: requirements and plan (PO and BA talk directly)

1. `tidi wf set --phase plan`. Start `po` and `ba` in one message. Tell `ba` to wait for `PLAN_READY`.
2. Wait. The PO writes `design.md` (requirements `R-n`, acceptance criteria `AC-n.m`) and the plan, then sends
   `PLAN_READY` to `ba`. The BA checks it against the code and answers the PO directly with
   `CHANGES_REQUIRED` or approves. You do not read the plan for them and you do not carry messages.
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

## Step 2: build (developer asks BA directly)

1. `tidi wf set --phase build`. Start `developer`. Its role line: "Wait for TASK_ASSIGNED from ba." Then
   message `ba`: developers are ready, send the assignments.
2. Default: one developer, tasks in dependency order. Run two developers at once only when the BA's task
   list says the tasks share no file and neither depends on the other; see "Parallel developers" first.
   A back-end and a front-end task that share only a written contract is the usual safe pair.
3. The developer works test-first, asks `ba` directly when the plan is unclear, and sends
   `IMPLEMENTATION_READY` to `reviewer` when the tasks are done. Start `reviewer` when the developer is close
   to done (it needs nothing before that), with the plan folder and the report path
   `plans/<folder>/reports/code-review.md` in its role line.
4. If the developer reports that the plan cannot be built as written, that is a plan change: send it to the
   BA, and if a requirement changes, reopen step 1 for that part (`tidi gate set plan CHANGES_REQUIRED`).

## Step 3: tests and review (developer and reviewer talk directly)

1. `tidi wf set --phase review`. Run the project's tests yourself on the combined work:
   `tidi run-tests -- <the project's test command>`. A red run goes back to the developer.
2. The reviewer reads the real diff, runs the tests, and sends `BUG_REPORTED` to the developer or approves.
   The developer fixes and answers with `FIX_COMPLETED`. Count each `BUG_REPORTED`: `tidi round review`.
3. When `reviewer` sends you `REVIEW_APPROVED`: run the tests again (`tidi run-tests -- …`), then
   `tidi gate set review APPROVED`. The script checks the message is from the reviewer and newer than the
   developer's last hand-off.

## Step 4: independent audit (Codex is not a teammate)

1. `tidi wf set --phase audit`, then:

   ```bash
   python3 .tidi/scripts/codex_audit.py --review-report plans/<folder>/reports/code-review.md
   ```

   It runs the Codex CLI read-only on the ChatGPT login, in this project only, and sets the `audit` gate
   itself. It usually takes several minutes and stops by itself after nine (`limits.codex_timeout_sec`), so
   give the command a ten-minute timeout (600000 ms) and wait. Silence while it runs is normal.
2. **PASSED:** go to step 5.
3. **FAILED:** the output lists each finding under "Send to <role>". Send each group to that teammate with
   `SendMessage`, first line `AUDIT_FAILED | <ids> | …`:
   - `po`: requirements are wrong. Start a fresh `po` if it was stopped, pointing at the plan folder. The plan
     gates reopen: redo step 1 for the affected requirements, then the steps after it.
   - `ba`: the plan or its check against the code is wrong. Redo the BA approval, then the steps after it.
   - `developer`: fix test-first, then the reviewer re-reviews (step 3).
   - `reviewer`: it missed something; it re-reviews with the finding in hand.

   Changed plan or code makes the earlier approvals stale; `tidi gate check` shows which. Redo those gates,
   then run the audit again. The script stops after the configured number of audit rounds.
4. **BLOCKED:** Codex could not run. Tell the user the reason it printed and stop at this gate. Do not review
   in its place and do not continue to docs or git.

## Step 5: documentation

1. `tidi wf set --phase docs`. If the change needs docs (API, setup, config, examples, README), start the
   `docs-manager` agent as an ordinary subagent (no `name`) with the plan folder and the changed files. If
   nothing needs documenting, say so.
2. Check its report against the code, then `tidi gate set docs VERIFIED --evidence "<files, or 'none needed'>"`.
   If it found the code and the plan disagree, that is not a docs problem: reopen the gate it belongs to.

## Step 6: git (only with the user's yes)

1. `tidi gate check` must print "All required gates pass." Docs-only edits after the audit do not reopen the
   code gates; a code edit does.
2. Show the user the summary and ask whether to commit and open a PR. Only after a yes, use the kit's own
   path: the `git-manager` agent (as `/commit` or `/draft-commit` does). It never pushes to `main`, never
   merges, never force-pushes, and its secret guard stays on.
3. Jira and Slack: only when the user asks and a connector for them is already set up in this session. Read
   the ticket for acceptance criteria at the start; post the summary and PR link at the end, to the ticket or
   channel the user names. Never guess a destination.
4. `tidi wf done`, stop the remaining teammates (`ba`, `developer`, `reviewer`) with `TaskStop`, and give the
   final report from `SKILL.md`.

## Parallel developers

Use two developers only when all of these hold: the BA's task list says the tasks share no file; neither
depends on the other; the shared contract (types, routes, schemas) is already written; and the work is big
enough that waiting matters.

- Name them `developer-1` and `developer-2` (or `be-developer-1`, `be-developer-2`, `fe-developer-1`, …), give each its own task ids and file list, and add
  `isolation: "worktree"` to each Agent call so each works in its own git worktree.
- A worktree does not contain `.claude/` or `.tidi/` (they are not committed). Put the absolute path of this
  project in the spawn prompt and tell the developer to read the kit files and the plan from there.
- A worktree developer makes one checkpoint commit on its own worktree branch when its tasks pass. It never
  pushes.
- Integrate one branch at a time into the main working tree without committing:
  `git merge --squash <branch>` then `git reset -q`. If a merge reports a conflict, stop: the file
  ownership was wrong; give the conflict to the BA.
- After both are in, run the tests on the combined tree (`tidi run-tests -- …`), and only then start review.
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
