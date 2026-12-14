# Coding handbook

General coding standards that hold in any language and framework. The handbook grows a little at a time,
from published standards and from what you ask for (see `docs/handbook.md`). It is not loaded
automatically. Read this index, then open only the topic files that match your task.

| Topic file | Read it when you | Id prefix |
|---|---|---|
| `naming.md` | name a function, variable or boolean | `NAME-n` |
| `functions.md` | write or change a function: parameters, size, early returns, if/else and switch chains | `FUNC-n` |
| `hygiene.md` | handle duplication, magic numbers and strings, errors, comments, dead code | `HYG-n` |
| `design.md` | shape a type, a module or a boundary, plan a repo-wide change, or remove old code | `DES-n` |

Each entry has an id, one sentence, and a `Bad:` and a `Good:` example, each in its own code block. Every entry was
approved by the user, so there is no status. Every topic file has its own id prefix and its own counter
(`NAME-1`, `NAME-2`, ...), so a topic can grow without touching another file. Cite an id when an entry shaped a decision.
A violation the reviewer finds is a `Should fix`, with the id in the finding.

Rules that came from a finding in this project, and the planning rules, are not here. They are in
`.claude/rules/dev-rules*.md`.
