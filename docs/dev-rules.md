# Development rules and the scribe

Source: the Game Cards demo run (`tidi-kit-feedback.md`), where one class of mistake (the form and the API
validating the same field differently) came back in four audit rounds, each time in a slightly different place.
Rules written down once, and read before the work starts, are the cheapest way to stop that.

## The files

| File | Read by | Holds |
|---|---|---|
| `.claude/rules/dev-rules.md` | every developer, the reviewer, the PO and BA | general rules (`R1`-`R10`) and planning rules (`R11`-`R14`) |
| `.claude/rules/dev-rules-be.md` | `be-developer`, `developer` on server work, the reviewer | backend rules (`R15`-`R21`) |
| `.claude/rules/dev-rules-fe.md` | `fe-developer`, `nextjs-fe-developer`, `developer` on browser work, the reviewer | frontend rules (`R22`-`R29`) |

General coding standards (naming, functions, code hygiene, and more over time) are not here. They live in the coding handbook,
`.claude/handbook/`; see [handbook.md](handbook.md).

Every rule is numbered `R1`, `R2`, ... (`R` for rule): one counter for all three files, whatever the file, so an id
means the same thing in every project that has the kit. The scribe gives a new rule the next free number.

Each rule has an id, one sentence, why (the finding that produced it), how to check it, and a status:
`candidate` (from one run; follow it anyway) or `active` (seen in two workflows, rounds of one run count once, or approved by
the user). The files stay short (about 60 lines each) because they are read at every spawn. Rules are **per
project**: each project's copy of the kit has its own, and `install.sh --update` keeps a copy you changed.

A new rule also says what enforces it: `*Enforced by:* <kind> (<what, where>)`, where `<kind>` is `lint rule`,
`test`, `hook` or `prose only`. A type check or a linter is written `lint rule`; when the project has no such tool
yet, keep the kind and say so in the detail, for example `*Enforced by:* lint rule (none installed: add as a task)`.
Never a bare `none installed...` as the kind. A rule a tool can fail on is better than a sentence a person must
remember, so the rule line stays as the pointer and the tool does the checking. The field is required on a new proposal and
optional on `R1`-`R29`, which are not rewritten.

The first rules were the draft from the Game Cards run. `R1`, `R6` and `R7` started as `active`, because the demo showed
them in more than one round; the rest start as `candidate`. That split is a judgement from one run, not a
measurement.

## Who uses them

- **Developers** read them in "Before writing code", cite a rule id when one shaped a decision, and put the
  evidence in the hand-off: the `tree:<hash>`, command output, the mutation they tried (`R3`) and the class they
  swept (`R7`).
- **The reviewer** uses them as a checklist, cites ids in findings, and fills a trace table
  (`requirement | AC | test | mutation`); see `.claude/agents/tailor.md`.
- **The PO and BA** read the planning rules. The BA also runs every operational step in the plan before approving.

## The scribe

`scribe` is a step, not a teammate: one ordinary subagent run, once per workflow, after the audit and before docs
(step 4b of `standard-workflow.md`). A running teammate would cost tokens for nothing; the point of the step is
the end-of-run look at what repeated.

1. **propose** (default): reads the review and audit reports and the current rules, and writes
   `plans/<folder>/reports/rules-proposal.md` and nothing else. A finding an existing rule covers adds a
   `seen` count; a new rule needs a class of mistake, not a single finding; promotion needs two sightings or
   your word; each change is a small diff under its own heading. Before it writes a prose rule it asks "can a
   tool decide this?"; it proposes the tool, and a developer builds it as an ordinary task.
   The reviewer's `Prevent by:` line on each finding is its first answer to that question; the scribe checks it
   against the project's manifest and config before it proposes anything.
2. You approve per heading.
3. **apply**: the scribe is started again with your approval quoted, and edits only `dev-rules*.md` for the
   headings you approved.

Putting a rule into the master kit so every project gets it is a decision for you, made by hand: copy the rule
into the kit's file and run `python3 -m unittest discover -s .tidi/tests`.

## What is and is not verified

Tested (no AI): the files exist, the scribe is wired into the config and its tools cannot run commands, the
agents and the protocol name the rules, the trace-table check, the tree-hash check. Not tested: whether agents
actually follow the rules, and whether the scribe writes good proposals. Both need a live run; see the evidence
table in [orc-design-and-evidence.md](orc-design-and-evidence.md), section 9.
