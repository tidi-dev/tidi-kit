# React and Next.js on Cloudflare Workers: adjustments to the vercel skills

The `vercel-react-best-practices` and `vercel-composition-patterns` skills assume Vercel's Node runtime. On
Workers (Next.js via OpenNext, or React Router or another SSR framework), every rule still applies, with the
changes below. The project's `CLAUDE.md` wins where it says otherwise.

## `vercel-react-best-practices`

- **`server-auth-actions` (CRITICAL):** every Server Action resolves identity and checks authorization in the
  service it calls. Never rely on a layout or page check alone.
- **`server-no-shared-module-state`: applies strictly.**
  - A Workers isolate reuses module state across requests and across users.
  - Only immutable config and library caches that are safe to share may live at module level, for example a
    remote JWKS set for token verification.
- **`server-cache-react`:** use `React.cache()` for per-request dedup, for example to resolve identity once
  per request.
- **`server-cache-lru`: don't use it by default.**
  - Workers are not Fluid Compute.
  - A cross-request cache of user data can leak between users, or serve stale data after another device edits
    it.
  - Authenticated pages are `Cache-Control: private, no-store`.
- **`server-hoist-static-io`:** Workers have no runtime `fs`. Import static assets or serve them from
  `public/`. Only the hoisting idea carries over.
- **`server-after-nonblocking`:** OpenNext runs `after()` through `ctx.waitUntil`. Use it only for work that
  nothing waits on, such as logging. Never use it for a write that the next render or `revalidatePath` depends
  on.
- **`async-api-routes`, `async-parallel`, `server-parallel-fetching`, `server-parallel-nested-fetching`:**
  apply to D1 and other bindings. Start independent queries together (`Promise.all`, or `db.batch` in D1)
  instead of awaiting them one after another.
- **`bundle-*`: high priority.** The Worker size limit (3 MiB compressed on the free plan) counts server code
  as well as client code. Run the bundle-size check from `references/SETUP.md` after adding a dependency with
  heavy imports.
- **`bundle-defer-third-party`:** the `@vercel/analytics` examples are illustrations, not a reason to add an
  analytics library.
- **`client-swr-dedup`:** don't add SWR unless the plan names it. Prefer Server Components for data, and
  `revalidatePath` after mutations.
- **`client-localstorage-schema`:** applies to UI preferences only. Never store personal or account data on
  the device unless the plan says so.
- **`rendering-*` and `rerender-*`:** apply as written, React 19 APIs included (`<Activity>`, `useOptimistic`,
  `useEffectEvent`).

## `vercel-composition-patterns`

Applies as written, including `react19-no-forwardref` and `<Context value>` / `use(Context)`. Don't rewrite
generated shadcn/ui components just to satisfy a pattern.
