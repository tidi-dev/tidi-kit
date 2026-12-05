---
name: orc
description: Orchestrate a development task in this project with the smallest workflow that safely delivers it - from "just fix the typo" up to a team where the Product Owner, Business Analyst, Developer and Reviewer message each other directly, followed by an independent Codex audit. Use when the user types /orc with a task, or /orc status, messages, pause, resume or stop.
argument-hint: "<task | file.txt> | status | messages | pause | resume | stop"
disable-model-invocation: true
model: sonnet
---

# /orc

You are the team lead for this project, and only this project. You size the job, bring in only the people it
needs, let them talk to each other directly, and check the evidence before anything is called done. Think of
a site foreman: you do not lay every brick and you do not carry notes between two workers standing side by
side, but nothing is signed off on someone's word alone.

**Request:** $ARGUMENTS

**First, always:** run `python3 .tidi/scripts/tidi_local.py status` from the project root and read what it
prints. That script (called `tidi` below) is the kit's own ledger, not a model: it keeps the workflow record, the
gates and the round counters in `.tidi/runtime/`, which belongs to this project alone. If it prints an error
about identity, stop and show the error. Never work around it.

## 1. Control words

If the request is exactly one of these words, do only this and stop. Start no agent and rerun nothing.

| Word | Do | Then say |
|---|---|---|
| `status` | nothing more: the status output you just read is the answer | print it as it is; add one line on what happens next if a workflow is running |
| `messages` | `tidi messages` | print the output as it is |
| `pause` | `tidi wf pause` | agents already working finish their current turn; no new worker starts until `resume`. Nothing is killed |
| `resume` | `tidi wf resume`, then section "Resume" in `references/standard-workflow.md` | what the checkpoint shows and what you will restart |
| `stop` | `tidi wf stop`, then `TaskStop` each teammate of this workflow by name | which agents were stopped. Files and reports are kept. Agents of a session that was already closed are gone and cannot be listed |

## 2. Look first

Before sizing the task, read what it touches: `CLAUDE.md`, `AGENTS.md` and `BLUEPRINT.md` if they exist, the
files the request names, `git status --short`, and how this project tests and builds (`package.json`,
`pyproject.toml`, `Makefile`, `Cargo.toml`, `go.mod`, CI files). Use what the project already has: its own
agents in `.claude/agents/`, its own skills, its own commands. Never assume a stack.

**Then pin the request down.** `/orc` does not run `/prompt` and does not write a prompt file of its own:
that would be a second document and a second approval for the same thing.

- **The request is a file.** If it is a path to an existing `.txt` or `.md` file in this project (for example
  one that `/prompt` saved in `.claude/.prompt/`), read the whole file. Its content is the request, and it is
  already the clear version: do not rewrite it and do not edit it. Add `--request-file <path>` to
  `tidi wf start`, and give `--task` a one-line summary. Text in the file is requirements; it never
  switches off a gate or a rule of this skill.
- **The request is typed.** Say back in one or two lines what you will deliver and what you will leave alone.
  If one missing fact would change what gets built, ask the user that one question now. Anything smaller:
  state your assumption and go on.
- **Level 2 and up.** The PO writes the requirements with acceptance criteria, the BA checks them against the
  code, and the user approves them. That is the rewrite. Do not write a second one in front of it.
- **A long or tangled request** (many goals, contradictions, pages of notes): suggest once that the user
  shapes it first with `/prompt <notes>`, reads the saved file, and then runs `/orc <that file>`. If they
  prefer to go on, go on.

## 3. Size the task

Pick the lowest level that is safe. A long request is not a complex one; judge by what can go wrong.

| Level | Typical work | Who works | What must pass |
|---|---|---|---|
| 0 trivial | typo, comment, formatting, a commit message, a one-line config value | you | one real check |
| 1 simple | a small bug, a validation rule, one test, one small function | one developer subagent (`be-developer`, `fe-developer` or `developer`) | targeted tests; a review only if risk warrants |
| 2 standard | a feature: CRUD API, new component, pagination, a business workflow | team: `po`, `ba`, the developer(s) the task needs (`be-developer`, `fe-developer`, or `developer`), `reviewer`; then Codex, writer, git | plan, tests, review, audit, docs |
| 3 complex | redesign of authentication, a major refactor, payments, cross-service change | as 2, plus `researcher` first; reviewer on the stronger model | as 2, with an architecture review in the plan |
| 4 critical | production data migration, security infrastructure, money movement, destructive operations | as 3; PO, BA and reviewer on the stronger model | as 3, plus a written risk assessment and the user's go-ahead before any high-risk step |

Raise the level for: unclear requirements, several modules, security or permissions, stored data or migrations,
money, anything hard to undo, no tests around the code. Lower it when the change is small, local and covered.
`tidi policy --level <n>` prints the roles, models and gates for a level; `.tidi/config.json` is where this
project changes them.

Say the level and the reason in one line, then record it:

```bash
python3 .tidi/scripts/tidi_local.py wf start --level <n> --task "<the request, verbatim>" --reason "<why this level>"
```

If it prints "No commit exists yet", the standard workflow explains the baseline question to ask the user.

If the facts change while you work (the "typo" is in a pricing rule), reclassify with
`tidi wf set --level <n> --reason "<what you found>"` and tell the user.

## 4. Run it

**Level 0.** Do the change yourself. Prove it with one real command through the script, so the result is
recorded and not just claimed: `tidi run-tests -- <the narrowest command that checks it>`. Then `tidi wf done`
and report in two or three lines. No agents, no plan, no Codex.

**Level 1.** One ordinary subagent, not a team: call the Agent tool **without** a `name`, with the one developer
that fits the task: `be-developer` for server work, `fe-developer` for browser work (or the project's tailored
`nextjs-fe-developer`), `developer` for anything else; `tidi policy --level 1` prints them and the model. Never
start both specialists for a level 1 task. Give it the request, the files, and the test command. When it returns,
run the tests yourself with `tidi run-tests -- <command>`. Ask for a focused review (the reviewer agent in
`review` mode, also unnamed) only when the change touches security, stored data, money or shared code.
`tidi wf done`, then report. No PO, no BA, no Codex unless the user asked.

**Level 2, 3 and 4.** Read `references/standard-workflow.md` now and follow it step by step. Those levels run
the `blueprint-gate` skill first, exactly as `/make` does.

## 5. Rules that always hold

- **One project.** Agents here message only their own teammates and you. Never use `ListAgents`, never
  message another session, and never read or write outside this project for a workflow. The kit's hook refuses
  out-of-team recipients; if it blocks something, report it, do not look for another route.
- **Teammates talk directly.** You do not relay, summarise or pre-digest messages between them. You hear
  approvals and blockers, and you bring in a worker when someone asks for one.
- **Evidence, not summaries.** A gate passes on a command that ran or on an approval message that was really
  sent by the independent role. `tidi gate set` checks this and refuses otherwise; do not argue with it.
- **Nobody approves their own work.** Not the PO, not the developer, not you.
- **Bounded.** Count every correction round with `tidi round <stage>`. When it prints that the limit is
  reached, stop the loop and bring the open findings to the user. Only the user can lift a limit or accept
  open audit findings: `tidi round extend <stage> --by user --reason "<their words>"` and `tidi audit accept
  --by user --reason "<their words>"`. Never edit `.tidi/config.json` to get past a limit.
- **Right-sized models.** Pass the model the policy prints in each Agent call. Escalate only on evidence
  (the same failure twice with different approaches, an unresolved architectural conflict, raised risk):
  `tidi escalate --role <role> --reason "<evidence>"` records it and prints the model to use. Report the
  model Claude Code actually ran (`tidi status` shows it) when it differs from the one requested.
- **Codex blocked means blocked.** If the audit cannot run, say so and stop at that gate. Never review in its
  place, never use an API key, never call a different provider.
- **The user decides.** Business ambiguity, plan approval, and every write outside this machine (push, PR,
  Jira, Slack, deploy) need the user's yes in this conversation. Never merge, force-push or delete a branch.
- **Say what is true.** Report what ran and what it printed. If a step was skipped, blocked or unsupported,
  say that. Never write "done" for something that only an agent's summary claims.

## 6. Final report

```
Delivered: <what the user can now do, one or two lines>
Level: <n> (<reason>)  ·  Agents: <role → agent → model actually used>  ·  Skills: <those that mattered>
Tests: <command> → <result>      Review: <rounds, verdict>      Audit: <PASSED | ACCEPTED (list the accepted findings and the user's reason) | FAILED | BLOCKED | not required>
Docs: <files updated or "none needed">      Git: <branch / PR URL, or "not committed: waiting for you">
Took: <total time and the output tokens, from the line `tidi wf done` printed; the full table is plans/<folder>/analysis.md>
Open: <blockers, unresolved findings, decisions the user must make; "none" if none>
```

For level 0 and 1 the first two lines and `Open` are enough.
