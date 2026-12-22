# Client script and the platform

Use the built-in APIs before a library, unless the project already has the library (then use it, per
`stack-discovery`). Everything here is Widely available unless a line says otherwise (`support.md`).

- **JS-1** Make every request cancellable, and cancel the one a newer one replaces. This also gives the stale-response
  guard (R29): the old request can no longer write to the view. Give a request a time limit with
  `AbortSignal.timeout(ms)`, and combine signals with `AbortSignal.any([...])`.

  ```ts
  let controller: AbortController | undefined;
  async function load(query: string) {
    controller?.abort();
    controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(8000)]);
    const res = await fetch(`${SEARCH}?${new URLSearchParams({ q: query })}`, { signal });
    if (!res.ok) throw new Error(`search failed: ${res.status}`);
    return res.json();
  }
  ```

  Treat an `AbortError` from your own `abort()` as normal, not as an error to show.

- **JS-2** `fetch` resolves on an HTTP error. Check `res.ok`, read the error body the contract defines, and turn it into a
  message for the user (COPY-2). Do not swallow an exception and render an empty list as if it succeeded. Use the
  endpoint's API constant from the constants file, never a path literal.

- **JS-3** Format with `Intl`, in the user's locale, never by hand: `Intl.DateTimeFormat`, `Intl.NumberFormat` (currency,
  percent, compact), `Intl.RelativeTimeFormat`, `Intl.ListFormat`, `Intl.PluralRules`. Do not build "1 item(s)" or
  "Jan 5th" with string code. Create the formatter once and reuse it; construction is the slow part.

  ```ts
  const money = new Intl.NumberFormat(locale, { style: "currency", currency: "EUR" });
  const ago = new Intl.RelativeTimeFormat(locale, { numeric: "auto" });
  money.format(1234.5);   // "€1,234.50" in en
  ago.format(-1, "day");  // "yesterday"
  ```

- **JS-4** Store and send time as a UTC instant (an ISO 8601 string with `Z`), and convert only when displaying, with the
  time zone the user chose. Do not do offset arithmetic by hand. `Temporal` is Newly available (Chrome, Firefox and
  Safari); use it where the project's browser target allows, and otherwise use `Date` for the instant and `Intl`
  for display. Do not add a date library for formatting.

- **JS-5** Build and read URLs with `URL` and `URLSearchParams`, not string concatenation, so encoding is right. Check
  with `URL.canParse()` before constructing from user input (SEC-4). Keep the state a user would want to share or
  reload (filters, page, tab) in the URL.

- **JS-6** Do not mutate state you were given. Use `toSorted()`, `toReversed()`, `toSpliced()` and `with()` on arrays, and
  `Object.groupBy()` or `Map.groupBy()` to group. Use `structuredClone()` for a deep copy, not
  `JSON.parse(JSON.stringify(x))` (it drops dates, `undefined` and maps, and fails on a cycle).

- **JS-7** Remove listeners with one signal instead of tracking each function: pass `{ signal }` to `addEventListener`,
  and `abort()` once in cleanup. Use `{ once: true }` for a one-shot and `{ passive: true }` for scroll and touch.
  Attach one delegated listener to a list instead of one per row.

  ```ts
  const ac = new AbortController();
  window.addEventListener("keydown", onKey, { signal: ac.signal });
  window.addEventListener("resize", onResize, { signal: ac.signal, passive: true });
  // cleanup: ac.abort();
  ```

- **JS-8** Storage can fail: `localStorage` throws when it is full or disabled. Wrap reads and writes in `try`, give a
  default, and never store anything the user would not want read (SEC-8). Keep only small, non-sensitive preferences
  there; use `IndexedDB` for more. Parse stored JSON defensively, since another version of the app may have written it.

- **JS-9** Use `BroadcastChannel` to keep tabs in step (sign-out, a changed setting). Pause polling and animation while
  `document.visibilityState` is `"hidden"`, and refresh when it becomes visible again.

- **JS-10** Create ids with `crypto.randomUUID()` (secure contexts), not `Math.random()`, for anything that must not
  collide or be guessed. A DOM `id` that links two elements comes from the framework (SKILL.md).

- **JS-11** Do not read layout in a loop that also writes styles, and do not poll for something an event or observer
  announces (PERF-10). Use `requestAnimationFrame` for a visual update and `queueMicrotask` for work that must run
  after the current step.

- **JS-12** Treat the clipboard, share sheet, notifications, geolocation and similar as optional: feature-detect, ask
  from a user action (SEC-11), and give a plain fallback (a selectable text field for copy). The async clipboard is
  Widely available; the Web Share API is Limited.

- **JS-13** Do not use `alert`, `confirm` or `prompt` (DLG-13), and do not use `document.write` or synchronous XHR.
  Do not parse HTML with a regular expression; use `DOMParser` or `<template>` on trusted markup only.

- **JS-14** Keep the type checker honest at the edge: a value from `fetch`, `JSON.parse`, `localStorage`, `postMessage`
  or the URL is `unknown` until a schema (the project's) has checked it. Do not cast it to the type you hoped for.
