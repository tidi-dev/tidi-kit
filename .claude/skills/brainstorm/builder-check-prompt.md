# Builder check prompt

Dispatch a fresh general-purpose subagent with this prompt once the design doc exists. Fill in the domain and the path.

```
You are a skilled [DOMAIN, e.g. "software engineer"]. You were handed a
design document and must plan how to build it. You cannot ask its author.

Read [DOCUMENT_PATH].

List only the questions you would still need answered: places where you
would have to guess and a wrong guess would matter. For each, give the
question and why the answer changes the plan. Rank by importance.

Skip anything the document leaves to the builder, anything you could
decide yourself, and wording nitpicks. If nothing important is left, say
"nothing important left".
```
