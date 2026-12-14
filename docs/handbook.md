# The coding handbook

General coding standards that hold in any language and framework, collected a little at a time. Examples: a
function name starts with a verb, a function takes at most two parameters, a chain of three or more branches that
maps a value to an action becomes an object keyed by the value.

## Where it lives

```
.claude/handbook/
  INDEX.md        one line per topic file: what it covers and when to read it
  naming.md       NAME-n: names of functions, variables, booleans
  functions.md    FUNC-n: parameters, size, early returns, if/else and switch chains
  hygiene.md      HYG-n: duplication, magic values, errors, comments, dead code
  design.md       DES-n: types, modules and boundaries, removing old code, repo-wide changes
```

It is separate from `.claude/rules/` on purpose. Claude Code loads everything in `rules/` at the start of every
session, so those files stay short (about 60 lines). The handbook is **not** loaded automatically and has no
total size limit: an agent reads `INDEX.md` (a few lines), then opens only the topic files that fit its task.
A topic file stays under about 150 lines; split one that grows past that by hand.

Every entry is one sentence plus a `Bad:` and a `Good:` example, each in its own fenced ```` ```ts ```` block, so a
developer and the reviewer read the same thing. Example (`FUNC-1`, at most 2 parameters):

- **FUNC-1** A function takes at most 2 parameters; more become one object.

  Bad:

  ```ts
  createUser(name, email, role, isActive, team);
  ```

  Good:

  ```ts
  createUser({ name, email, role, isActive, team });
  ```

## Who uses it

- **Developers** (`developer`, `be-developer`, `fe-developer`, `nextjs-fe-developer`) read the index and the topics that
  fit the task before writing code, and cite an id when an entry shaped a decision.
- **The reviewer** (`tailor`) checks the changed code against the topics that fit. A violation is a `Should fix`
  with the id in the finding.

## How it grows

The handbook holds standards, not lessons from bugs. It grows from published style guides (research, for example with
the `researcher` agent) and from what you ask for, and you approve each entry before it goes in. The scribe does
**not** write to it: the scribe turns bugs the reviewer and the audit found into rules (`R1`, `R2`, ...) in
`.claude/rules/dev-rules*.md`; see [dev-rules.md](dev-rules.md).
Entries have no status: nothing goes in without your approval, so every entry is one you accepted.
Each topic file has its own id prefix and counter (`NAME-1`, `FUNC-1`, ...), so one can grow without renumbering
another. A new topic is a new file with an `INDEX.md` line and its own id prefix.

Handbooks are per project, like the dev rules: `install.sh --update` keeps a copy you changed. To give every project
an entry, copy it into the kit's handbook by hand and run `python3 -m unittest discover -s .tidi/tests`.

## What goes where

| It is | Put it in |
|---|---|
| a standard that holds in any language (naming, function size, errors, tests, design of types and modules, API design, UI behaviour) | the handbook |
| a mistake this project's reviews or audits found (for example a PATCH that changed fields it was not sent) | `.claude/rules/dev-rules*.md`, written by the scribe, ids `R<n>` |
| a planning rule for the PO and BA | `.claude/rules/dev-rules.md` (`P`) |
