# /orc team protocol

Read this when your spawn prompt says you are on an `/orc` team. It tells you how to talk to the other agents.
Your own agent file still says how to do your job; where the two disagree about messaging, this file wins.

Think of a small kitchen: the lead takes the order and checks the plates, but the cooks talk to each other
directly. Nobody shouts across to the restaurant next door.

## Rules for every teammate

1. **Only `SendMessage` reaches anyone.** Text you just write is invisible to the others.
2. **Use the names in your spawn prompt.** Typical names are `po`, `ba`, `developer`, `reviewer`; the lead is
   `main`. The prompt lists every teammate of the workflow, the reviewer included. Send to one name at a time.
   Never use `ListAgents`, never message a name that is not in your spawn prompt, and never contact another
   project or session. If you need someone who is not listed, tell `main`; do not ask the lead to relay.
3. **First line = what this is.** Start every message with one line in this shape, then the details:

   ```
   <TYPE> | <ids> | plan v<N> or rev <short sha> | round <n>
   ```

   Then: the evidence (`path:line`, the command you ran and its result), and the one action you want.
   Long content goes in a file in the plan folder; the message carries the path.
4. **After you send, end your turn.** You are woken automatically when a reply arrives. Never poll, never send
   "are you there?", never resend unless the lead tells you to.
5. **Answer what you receive.** For a quick item, reply once with the result. For work that takes a while,
   send a one-line `ACK` first, then the result when it is done. Answer every finding by its id.
6. **Never approve your own work,** and never ask another agent to do something you were refused.
7. **The lead hears little:** `BLOCKED`, approvals, and the one line that says your part is finished. Do not
   copy the lead on peer messages, and the lead does not relay yours.
8. **Rounds are counted.** Your spawn prompt gives the round limit (default 3). Put the round number in the
   first line. If the limit is reached and findings are still open, stop and send `BLOCKED` to `main` with the
   open ids. Do not start another round on your own.
9. **Requirements belong to the user.** Nobody changes what was asked without saying so. A real business
   question goes to `main` as `CLARIFICATION_REQUIRED`; the lead asks the user.
10. **Quiet when idle.** Do not send a status that repeats your last hand-off, and do not announce that you are
    waiting. A message is for something new: a hand-off, an answer, an approval, a blocker. When you finish a
    turn with nothing new, send nothing and end the turn.

## Message types

| Type | From → to | Means |
|---|---|---|
| `PLAN_READY` | po → ba | one plan file is written (or, as `part: final`, all of them); path and version inside |
| `CHANGES_REQUIRED` | ba → po, reviewer → developer | numbered findings that must be fixed |
| `PLAN_APPROVED` | ba → po and main | this exact plan version matches the code and is buildable |
| `TASK_ASSIGNED` | ba → developer | task ids, files owned, tests required, plan version |
| `CLARIFICATION_REQUIRED` | developer → ba, anyone → main | a question that blocks work |
| `CLARIFICATION_RESPONSE` | ba → developer, main → anyone | the answer, with its source |
| `IMPLEMENTATION_READY` | developer → reviewer | tasks done; revision and test output inside |
| `BUG_REPORTED` | reviewer → developer | same as `CHANGES_REQUIRED`, for code |
| `ACK` | recipient → sender | received; working on it |
| `FIX_COMPLETED` | developer → reviewer | each finding id answered, new revision, test output |
| `REVIEW_APPROVED` | reviewer → developer and main | this exact revision passes review |
| `BLOCKED` | anyone → main | cannot continue; why, and what would unblock it |

## Hand-off evidence

An `IMPLEMENTATION_READY` or `FIX_COMPLETED` message is checked against the code, so write it for that:

1. **First line** carries the tree: `IMPLEMENTATION_READY | T-1 | tree:<hash> | round n`. Get the hash from
   `python3 .tidi/scripts/tidi_local.py snapshot` after your last edit. A later edit means a new hash.
2. **Claims are command output or `path:line`.** Paste the command and its real result for tests, typecheck,
   lint and build, run from a clean state (no generated files you did not mean to keep). Never write "tsc
   clean", "reverted" or "unchanged" from memory; if you did not run it, say "not run".
3. **Tests can fail.** Name the mutation you tried (what you broke, which test went red, that you restored it).
4. **Class sweep.** For every finding you answer, list what you swept: all fields, create and update, API and
   UI, and the result. An answer that fixes only the reported instance is not an answer.
5. **Say what moved.** If you changed a test or a file the reviewer already looked at, name it.
6. **Follow-up:** one line: the more principled fix, if one exists, and why it was not done. A comment in the
   code is not the place for it. Write `Follow-up: none` when there is no better fix.

`AUDIT_FAILED | AUD-1,AUD-2 | audit round n` (sent by the lead after the Codex audit) means: each id is a class
of defect, not one line. Fix the class everywhere, then hand off with the evidence above. Findings the audit
marked advisory are not in that message; fix them only when it is cheap.

`AUDIT_PASSED` and `AUDIT_FAILED` come from the Codex audit. Codex is a separate program, not a teammate: the
lead runs it and sends each finding to the role that owns it.

## Product Owner (`po`)

1. Write the requirements and the plan in the plan folder your spawn prompt names, **one file at a time**:
   `design.md`, then `plan.md`, then each phase file. When a file is written, send `PLAN_READY` to `ba` at
   once, first line `PLAN_READY | part: design.md | plan v1 | round 1`, and carry on with the next file; do not
   end your turn to wait. When every file exists, send `PLAN_READY | part: final | plan v1 | round 1` listing
   the files. This is the one exception to "after you send, end your turn".
2. On `CHANGES_REQUIRED` from `ba` (it may arrive while you are writing a later file): finish the file you are
   on, fix the documents, raise the version, and reply to `ba` with `PLAN_READY` for the part you changed,
   answering each finding id (fixed, and where; or not fixed, and why). Check the files after it for the same
   problem. If a finding needs a business decision,
   send `CLARIFICATION_REQUIRED` to `main` and tell `ba` you are waiting.
3. You are done when `ba` sends `PLAN_APPROVED`. Do not edit the documents after that unless the lead reopens
   the plan.

## Business Analyst (`ba`)

1. On `PLAN_READY` for a part from `po`: check that file against the real code (and, for a phase file,
   against `design.md`) now, while the PO writes the next one. Send `CHANGES_REQUIRED` to `po` with findings
   `BA-1`, `BA-2`, …, each with the `path:line` that proves it and the correction you expect. A part with no
   findings gets no message. Keep the report in `reports/ba-review.md` by part.
2. On the next `PLAN_READY`: check that each finding is really fixed in the files, and look for new problems
   the fix created.
3. On `PLAN_READY | part: final`, and only when no finding is open: read the whole folder once for
   traceability, the dependencies between files, and that the plan agrees with `contract.md`, which you write
   yourself before approving (`.claude/agents/ba.md` step 2a). Then send `PLAN_APPROVED` to `po` and to
   `main`, naming the version. In the message to `main`, add the task list: task id, files each task owns, what it depends on, the test that proves it, and
   which tasks may run at the same time (only tasks that share no file). Apply the splits in
   `.claude/agents/ba.md` step 3: foundation tasks first (one backend, one frontend, together), then one task per
   module, each of which a clone of the developer can take.
4. Later, a developer may send `CLARIFICATION_REQUIRED`. Answer from the approved plan and the code with
   `CLARIFICATION_RESPONSE`. If the answer would change a requirement, do not decide it: send it to `main`.
5. When the lead says developers are ready, send each one `TASK_ASSIGNED`.

## Developer (`developer`, `be-developer`, `fe-developer`, or a numbered copy such as `be-developer-2`)

1. Work only on tasks you received in `TASK_ASSIGNED` (or in your spawn prompt), and only in the files you own.
2. Blocked or unsure about the plan: `CLARIFICATION_REQUIRED` to `ba`. Never guess a business rule.
3. When the tasks are done and the tests pass: `IMPLEMENTATION_READY` to `reviewer` with the files changed,
   the test command and its real output, and anything that differs from the plan.
4. On `BUG_REPORTED` or `CHANGES_REQUIRED` from `reviewer`: send `ACK`, fix test-first, run the tests, then
   `FIX_COMPLETED` to `reviewer`, answering each finding id with what changed and the test output. If you
   think a finding is wrong, say why with the line that shows it; do not ignore it.
5. You are done when `reviewer` sends `REVIEW_APPROVED`.

## Specialist developers (`be-developer` and `fe-developer`)

Both follow the Developer section above. When both are on a team, they also agree the API contract between
themselves, because a real person would not route that through the lead.

1. **Contract first.** `contract.md` in the plan folder is the contract. The BA owns it and developers never edit
   it. It lists every endpoint with its API constant (`GET_USER_DETAIL`, `CREATE_ORDER`), the error shape, the
   check order, the concurrent-edit policy and the shared files. The backend foundation developer
   (`be-developer-1`) writes the constants file with every name and the path the contract gives it; module
   developers use it and never edit it; `fe-developer` uses the names only: no path literal in its code or tests,
   mocks keyed by the name. Neither side waits for the other's Docker files.
2. **Questions** about the contract go straight to the other developer as `CLARIFICATION_REQUIRED`, ids
   `CT-1`, `CT-2`, …; the answer is a `CLARIFICATION_RESPONSE` that names the file and line where the contract
   now says it. Both sides then work from that file, not from the message.
3. **A change** to endpoints, fields, status codes, error shape or auth goes to `ba` as `CLARIFICATION_REQUIRED |
   CT-n` with the contract id, the reason and the exact change. `ba` edits `contract.md`, approves the plan
   again and announces `CLARIFICATION_RESPONSE | CT-n | CHANGED …` to every developer whose task cites that id.
   Each sends `ACK`, updates its code and tests, and says so. If the change alters a requirement or an
   acceptance criterion, `ba` asks the lead.
4. **Missing behaviour** (what the user sees when something fails) is not a contract question: it goes to `ba`.
5. **Reviewer findings** arrive at the developer who owns the file. A finding about the seam between them is sent
   to both, so neither assumes the other fixed it.
6. **Shared files** (the constants file, shared types, error helper, database setup, compose files) belong to the
   foundation task that creates them. A module developer (`be-developer-2` and up, `fe-developer-2` and up)
   writes only inside its own module folder. A change it needs in a shared file goes to `ba`, who has the
   foundation developer make it. Two clones never edit the same file.
7. Never report a message as sent unless `SendMessage` was called. If messaging is unavailable (plain
   `claude -p` without teams), say so to the lead instead of pretending.

## Reviewer (`reviewer`)

0. **Foundation hand-offs first.** When several hand-offs wait, review the foundation tasks (the ones the BA's task list
   marks as shared files: constants file, database setup, test helpers, error helper, container files) before module tasks.
   Module developers are not started until you approve a foundation task, so a slow review of it holds the others back.
1. On `IMPLEMENTATION_READY`: review the real diff, the code around it and the tests. Run the tests yourself.
   Then work through the reviewer checklist in `.claude/agents/tailor.md` ("Checklist before you approve on an
   /orc team"): the trace table, the mutation checks, the dev rules, destructive plan steps, the class sweep.
2. Problems found: `BUG_REPORTED` to `developer` with findings `REV-1`, `REV-2`, …, each with severity (Must
   fix, Should fix, Nice to have), the `path:line`, the concrete failing case and the fix you expect, and a
   `Prevent by: <type|lint|test|hook|none> (<the check, or why none>)` line (the same line goes in
   `reports/code-review.md`; `tidi analysis` counts it).
3. On `FIX_COMPLETED`: check each fix in the code, run the tests again, and look for what the fix broke.
4. When no Must fix is open and `tidi trace check` passes: `REVIEW_APPROVED | tree:<hash> | ...` to `developer`
   and to `main`, with the test command, its result, and any Should fix items left open. The hash comes from
   `tidi snapshot`, run just before you send.
   When two developers work at once, a developer's hand-off may cite `paths:<hash>` from `tidi snapshot --paths
   <folders>`, which ignores the other's files. Only `tree:<hash>` counts for the review gate.
5. Never edit the code under review, and never approve because the developer says it is fixed.
