# Client-side security

Assume everything shipped to the browser can be read and changed, and that stored data may have been written by
another client (R27). Hiding a button is not authorisation; the server decides. The server's own headers and
checks are not yours (the backend developer owns them); report a gap instead of patching around it.

- **SEC-1** Put text on the page as text. Use `textContent`, or the framework's normal escaped output, for anything
  that came from a user, an API or storage. `innerHTML`, `insertAdjacentHTML`, `dangerouslySetInnerHTML` and `v-html`
  take trusted markup only.

  Bad:

  ```ts
  card.innerHTML = `<h2>${project.name}</h2>`;
  ```

  Good:

  ```ts
  const h2 = document.createElement("h2");
  h2.textContent = project.name;
  card.append(h2);
  ```

- **SEC-2** When rich text must render, clean it with a maintained sanitiser library, with an explicit list of allowed
  tags and attributes, as the last step before it is inserted. The built-in HTML Sanitizer API is Limited (no
  Safari), so it cannot be the only path. Do not write your own with a regular expression.

- **SEC-3** Add Trusted Types as defence in depth when the project controls its CSP: `Content-Security-Policy:
  require-trusted-types-for 'script'`, first in report-only mode. Newly available. It makes a stray `innerHTML` throw
  instead of run. The header belongs to whoever owns the server; propose it, do not add it to a client file.

- **SEC-4** Allow only schemes you expect in a URL that goes into `href`, `src`, `action` or `window.open`. Parse it
  with `new URL(value)` and accept `http:` and `https:` (R17). `javascript:`, `data:` and `vbscript:` execute or
  embed content. Check a stored image URL when you display it, because another client may have written it (R27).

  ```ts
  function safeHttpUrl(value: string): string | null {
    if (!URL.canParse(value)) return null;
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : null;
  }
  ```

- **SEC-5** After sign-in, redirect only to a same-origin path. Resolve the target against the current origin and
  compare: `new URL(next, location.origin).origin === location.origin`. A bare check for a leading `/` accepts `//evil.example`
  and `/\evil.example`. Fall back to the home page.

- **SEC-6** `target="_blank"` already implies `noopener` in current browsers, and writing `rel="noopener"` is harmless.
  Add `noreferrer` when the destination must not learn the address of the page.

- **SEC-7** For a message from another window or frame, check `event.origin` against an exact list before reading
  `event.data`, and treat the data as untrusted input. When you post, name the target origin; never `"*"` for
  anything sensitive. Check `event.source` too if you expect one sender.

- **SEC-8** Keep secrets out of the client. Nothing sensitive goes in the bundle, in a public environment variable
  (the ones the build tool exposes to the browser), in a source map, or in a log. A token lives where the project's
  auth design says. Do not move one to `localStorage` for convenience: any script on the page can read it.

- **SEC-9** A third-party script or stylesheet from a CDN carries `integrity="sha384-..."` and `crossorigin="anonymous"`
  when the file is fixed. An iframe from another origin has `sandbox` with the smallest set of permissions and a
  narrow `allow`. Prefer to bundle a file you control over loading one from elsewhere at run time.

- **SEC-10** A request that changes data uses the project's CSRF defence (a token header, or a same-site cookie
  setting the server owns). Do not call an endpoint with `credentials: "include"` to another origin unless the
  contract says so.

- **SEC-11** Ask for a permission (location, notifications, clipboard read) from a user action that explains why, and
  handle a refusal as a normal result. Do not ask on page load.

- **SEC-12** For sign-in, use the browser's credential tools, not your own crypto: `autocomplete="username webauthn"`
  on the field enables passkey autofill (WebAuthn is Widely available), and `autocomplete="current-password"` lets a
  manager fill. Do not hand-roll token checks, hashing or time-zone arithmetic.

- **SEC-13** Log ids and error classes in the client, never emails, tokens or form values. A log line is a copy of the
  data (R21).
