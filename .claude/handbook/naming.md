# Handbook: naming

How to name functions, variables and booleans. Language- and framework-neutral; the examples are TypeScript and each rule holds in any language. Drawn from
public style guides and refactoring catalogues (Google, Microsoft, MDN, Fowler, refactoring.guru). Read by every
developer when they write or change code, and by the reviewer. Format and status meanings: see `INDEX.md`.

- **NAME-1** A function name starts with a verb: `getUser`, `sendEmail`. A yes/no function starts with `is` or `can`: `isExpired`, `canEdit`.

  Bad:

  ```ts
  function userData(id: string) {}
  function email(user: User, text: string) {}
  ```

  Good:

  ```ts
  function getUser(id: string) {}
  function sendEmail(user: User, text: string) {}
  function isExpired(token: Token): boolean {}
  ```

- **NAME-2** A variable name is a noun with no type prefix or article: `user`, `orderTotal`, not `sName`, `myCar`.

  Bad:

  ```ts
  const processUser = findUser(id);
  const aCar = loadCar();
  const sName = "Ann";
  ```

  Good:

  ```ts
  const user = findUser(id);
  const car = loadCar();
  const name = "Ann";
  const orderTotal = sum(prices);
  ```

- **NAME-3** A boolean name starts with `is` or `can`: `isVerifiedProfile`, `canEdit`. Not `has`, `should` or a bare noun; `hasAccess` becomes `isAccessible` (or `canUserAccess` when the subject is a person).

  Bad:

  ```ts
  const verified = true;
  const hasAccess = user.role === "admin";
  ```

  Good:

  ```ts
  const isVerifiedProfile = true;
  const canUserAccess = user.role === "admin";
  const canEdit = canUserAccess && !isLocked;
  ```
