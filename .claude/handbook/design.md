# Handbook: design

How to shape a type, a module or a boundary, how to remove old code, and how to change many files at once. Language- and framework-neutral; the examples are TypeScript and each rule holds in any language. Read by every
developer when they write or change code, and by the reviewer. Format and status meanings: see `INDEX.md`.

- **DES-1** Make illegal states unrepresentable: model a value so a wrong combination cannot be built, instead of checking for it later.

  Bad:

  ```ts
  type Order = { status: string; shippedAt?: Date; cancelReason?: string }; // a "shipped" order with no date
  ```

  Good:

  ```ts
  type Order =
    | { status: "open" }
    | { status: "shipped"; shippedAt: Date }
    | { status: "cancelled"; cancelReason: string };
  ```

- **DES-2** A module hides its steps behind a small interface; other code imports only that interface, never the module's inner files.

  Bad:

  ```ts
  import { parse } from "../billing/internal/parse";
  import { applyTax } from "../billing/internal/tax";
  const invoice = applyTax(parse(text)); // the caller must know the steps and their order
  ```

  Good:

  ```ts
  import { createInvoice } from "../billing";
  const invoice = createInvoice(text); // parse and tax stay inside billing
  ```

- **DES-3** Removing a legacy API or pattern is its own task in an approved plan, done in one change with its callers; in any other change, leave it and report it.

  Bad:

  ```ts
  // "add retry to fetchUser": the same diff also deletes legacyFetchUser and edits 14 unrelated callers
  ```

  Good:

  ```ts
  // plan task 4.2 "Remove legacyFetchUser": move every caller to fetchUser, then delete the function
  // any other change: leave it, and say in the hand-off that legacyFetchUser is still there
  ```

- **DES-4** Change many files by editing the syntax tree with an AST tool, not by text search and replace.

  Bad:

  ```ts
  // sed -i 's/getUser(/fetchUser(/g' $(git ls-files '*.ts')  // also rewrites comments, strings and forgetUser(
  ```

  Good:

  ```ts
  // ast-grep run --lang ts --pattern 'getUser($$$ARGS)' --rewrite 'fetchUser($$$ARGS)' --update-all src
  // (without --update-all it only previews)
  // or a ts-morph script, so the imports follow:
  fn.rename("fetchUser");
  await project.save();
  ```
