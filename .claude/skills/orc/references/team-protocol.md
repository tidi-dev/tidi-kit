# /orc team protocol

Read this when your spawn prompt says you are on an `/orc` team. It tells you how to talk to the other agents.
Your own agent file still says how to do your job; where the two disagree about messaging, this file wins.

Think of a small kitchen: the lead takes the order and checks the plates, but the cooks talk to each other
directly. Nobody shouts across to the restaurant next door.

## Rules for every teammate

1. **Only `SendMessage` reaches anyone.** Text you just write is invisible to the others.
2. **Use the names in your spawn prompt.** Typical names are `po`, `ba`, `developer`, `reviewer`; the lead is
   `main`. Send to one name at a time. Never use `ListAgents`, never message a name that is not in your spawn
   prompt, and never contact another project or session.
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

## Message types

| Type | From → to | Means |
|---|---|---|
| `PLAN_READY` | po → ba | requirements and plan are written; path and version inside |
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

`AUDIT_PASSED` and `AUDIT_FAILED` come from the Codex audit. Codex is a separate program, not a teammate: the
lead runs it and sends each finding to the role that owns it.

## Product Owner (`po`)

1. Write the requirements and the plan in the plan folder your spawn prompt names. Send `PLAN_READY` to `ba`
   with the folder path and the version (`v1`).
2. On `CHANGES_REQUIRED` from `ba`: fix the documents, raise the version, and reply to `ba` with `PLAN_READY`,
   answering each finding id (fixed, and where; or not fixed, and why). If a finding needs a business decision,
   send `CLARIFICATION_REQUIRED` to `main` and tell `ba` you are waiting.
3. You are done when `ba` sends `PLAN_APPROVED`. Do not edit the documents after that unless the lead reopens
   the plan.

## Business Analyst (`ba`)

1. On `PLAN_READY` from `po`: check the requirements and plan against the real code. Send `CHANGES_REQUIRED`
   to `po` with findings `BA-1`, `BA-2`, …, each with the `path:line` that proves it and the correction you
   expect. If nothing is wrong, go to step 3.
2. On the next `PLAN_READY`: check that each finding is really fixed in the files, and look for new problems
   the fix created.
3. When the plan is correct: send `PLAN_APPROVED` to `po` and to `main`, naming the version. In the message to
   `main`, add the task list: task id, files each task owns, what it depends on, the test that proves it, and
   which tasks may run at the same time (only tasks that share no file).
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

1. **Contract first.** The plan or the BA's task list names the contract's owner (normally `be-developer`) and
   the file that holds it (OpenAPI, GraphQL schema, shared types, or the section of `design.md`). The owner
   writes or confirms it before the consumer builds against it. No contract technology is added for this.
2. **Questions** about the contract go straight to the other developer as `CLARIFICATION_REQUIRED`, ids
   `CT-1`, `CT-2`, …; the answer is a `CLARIFICATION_RESPONSE` that names the file and line where the contract
   now says it. Both sides then work from that file, not from the message.
3. **A change** to endpoints, fields, status codes, error shape or auth is announced by the owner as
   `CLARIFICATION_RESPONSE | CT-n | CHANGED …` with the file updated first. The consumer sends `ACK`, updates its
   client, types and tests, and says so. If the change alters a requirement or an acceptance criterion, the
   owner also sends `CLARIFICATION_REQUIRED` to `ba`, which decides or asks the lead.
4. **Missing behaviour** (what the user sees when something fails) is not a contract question: it goes to `ba`.
5. **Reviewer findings** arrive at the developer who owns the file. A finding about the seam between them is sent
   to both, so neither assumes the other fixed it.
6. **Shared files** (contract, shared types, compose file) are edited only by the owner the task names.
7. Never report a message as sent unless `SendMessage` was called. If messaging is unavailable (plain
   `claude -p` without teams), say so to the lead instead of pretending.

## Reviewer (`reviewer`)

1. On `IMPLEMENTATION_READY`: review the real diff, the code around it and the tests. Run the tests yourself.
2. Problems found: `BUG_REPORTED` to `developer` with findings `REV-1`, `REV-2`, …, each with severity (Must
   fix, Should fix, Nice to have), the `path:line`, the concrete failing case and the fix you expect.
3. On `FIX_COMPLETED`: check each fix in the code, run the tests again, and look for what the fix broke.
4. When no Must fix is open: `REVIEW_APPROVED` to `developer` and to `main`, with the test command, its
   result, and any Should fix items left open.
5. Never edit the code under review, and never approve because the developer says it is fixed.
