# Handbook: code hygiene

Duplication, magic values, errors, comments and dead code. Language- and framework-neutral; the examples are TypeScript and each rule holds in any language. Drawn from
public style guides and refactoring catalogues (Google, Microsoft, MDN, Fowler, refactoring.guru). Read by every
developer when they write or change code, and by the reviewer. Format and status meanings: see `INDEX.md`.

- **HYG-1** Do not copy logic; extract it once and call it.

  Bad:

  ```ts
  const total1 = price1 * qty1 * (1 - discount) * 1.2;
  const total2 = price2 * qty2 * (1 - discount) * 1.2;
  ```

  Good:

  ```ts
  function lineTotal(price: number, qty: number, discount: number) {
    return price * qty * (1 - discount) * VAT_RATE;
  }
  const total1 = lineTotal(price1, qty1, discount);
  const total2 = lineTotal(price2, qty2, discount);
  ```

- **HYG-2** A magic number or string gets a named constant.

  Bad:

  ```ts
  if (age >= 18) {}
  if (role === "admin") {}
  await sleep(86400);
  ```

  Good:

  ```ts
  const ADULT_AGE = 18;
  const ROLE_ADMIN = "admin";
  const SECONDS_PER_DAY = 86400;

  if (age >= ADULT_AGE) {}
  if (role === ROLE_ADMIN) {}
  await sleep(SECONDS_PER_DAY);
  ```

- **HYG-3** Never swallow an error: handle it, log it, or pass it up. No empty `catch`.

  Bad:

  ```ts
  try {
    await saveOrder(order);
  } catch (e) {} // the order is lost and nobody knows
  ```

  Good:

  ```ts
  try {
    await saveOrder(order);
  } catch (e) {
    logger.error("save failed", e);
    throw e;
  }
  ```

- **HYG-4** A comment says why, not what; if it only repeats the code, delete it or rename instead.

  Bad:

  ```ts
  // add one to i
  i = i + 1;
  ```

  Good:

  ```ts
  // the API counts pages from 1, the UI from 0
  const apiPage = uiPage + 1;
  ```

- **HYG-5** Delete dead and commented-out code; version control keeps it.

  Bad:

  ```ts
  // const oldTotal = price * qty;
  if (false) {
    legacyExport();
  }
  function neverCalled() {}
  ```

  Good:

  ```ts
  // (nothing: `git log` still has the old code)
  ```
