# Handbook: functions

How to shape a function: parameters, size, early returns, branching. Language- and framework-neutral; the examples are TypeScript and each rule holds in any language. Drawn from
public style guides and refactoring catalogues (Google, Microsoft, MDN, Fowler, refactoring.guru). Read by every
developer when they write or change code, and by the reviewer. Format and status meanings: see `INDEX.md`.

- **FUNC-1** A function takes at most 2 parameters; more become one object (options object or DTO) with named fields.

  Bad:

  ```ts
  createUser(name, email, role, isActive, team); // which one is the boolean? two strings are easy to swap
  ```

  Good:

  ```ts
  createUser({ name, email, role, isActive, team }); // the call site names every value
  ```

- **FUNC-2** A function does one thing and fits on one screen; if its name needs "and", split it.

  Bad:

  ```ts
  function validateAndSaveAndEmail(order: Order) {
    // check the fields ... write to the database ... send the mail ...
  }
  ```

  Good:

  ```ts
  function placeOrder(order: Order) {
    validateOrder(order);
    saveOrder(order);
    sendReceipt(order);
  }
  ```

- **FUNC-3** Check the bad cases first and return early; do not wrap the main path in nested `if`.

  Bad:

  ```ts
  if (user) {
    if (user.isActive) {
      if (hasStock(item)) {
        // main path
      }
    }
  }
  ```

  Good:

  ```ts
  if (!user) return error("no user");
  if (!user.isActive) return error("inactive");
  if (!hasStock(item)) return error("no stock");
  // main path
  ```

- **FUNC-4** No `if/else` or `switch` chain of 3 or more branches that maps a value to an action (for example 5 statuses): use an object whose keys are the values and whose values are the functions. Two branches are fine.

  Bad:

  ```ts
  if (status === "draft") {
    handleDraft(order);
  } else if (status === "sent") {
    handleSent(order);
  } else if (status === "paid") {
    handlePaid(order);
  } else if (status === "late") {
    handleLate(order);
  } else if (status === "void") {
    handleVoid(order);
  }
  ```

  Good:

  ```ts
  const handlers: Record<Status, (order: Order) => void> = {
    draft: handleDraft,
    sent: handleSent,
    paid: handlePaid,
    late: handleLate,
    void: handleVoid,
  };

  const handler = handlers[status];
  if (!handler) return error(`unknown status: ${status}`); // an unknown value is handled in one place
  handler(order);
  ```
