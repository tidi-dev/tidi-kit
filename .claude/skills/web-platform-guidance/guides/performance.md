# Performance

Optimise what the user feels: how fast the main content appears (LCP), whether the page jumps (CLS), and how fast
a tap gets a response (INP). Change something for a measured or obvious reason, and never report a gain you did not
measure (R6). The framework's own image, font and bundle tools come first; use these entries to check what they
produce and where there is none.

- **PERF-1** Tell the browser which image matters. The largest image on the first screen is never `loading="lazy"`
  and gets `fetchpriority="high"` (Newly available; ignored where unsupported, which is safe). Do not mark more than
  one or two images high.

  ```html
  <img src="/cover.avif" width="1200" height="630" fetchpriority="high" alt="">
  ```

- **PERF-2** Every image below the first screen has `loading="lazy"` and `decoding="async"` (lazy loading is Widely
  available). Do not lazy-load an image the user sees on arrival, and do not lazy-load by script what the attribute
  does.

- **PERF-3** Reserve the space of anything that loads late. Give images and video `width` and `height` (or
  `aspect-ratio`), give embeds and ad slots a fixed box, and make a skeleton the same size as the content (CMP-8).
  Never insert content above what the user is reading unless they asked for it.

- **PERF-4** Serve images at the size they are shown. Use `srcset` with `sizes` (and `<picture>` for a different
  crop), AVIF or WebP (both Widely available) with a fallback the project can serve. An icon is an inline SVG or a
  sprite, not a large bitmap.

- **PERF-5** Fonts: self-host, subset, one or two families, `font-display: swap` (or `optional` for a decorative one),
  preload only the files the first screen uses, and set fallback metrics (`size-adjust`, `ascent-override`; Newly
  available) so text does not jump when the font arrives.

- **PERF-6** A slow interaction is usually a long task. Break work above about 50 ms into pieces and give the
  browser a chance to paint between them. `scheduler.yield()` does it (Limited: no Safari), so use it with a
  fallback.

  ```ts
  const yieldToMain = () =>
    "scheduler" in globalThis && "yield" in scheduler
      ? scheduler.yield()
      : new Promise<void>((resolve) => setTimeout(resolve, 0));
  for (const chunk of chunks) { process(chunk); await yieldToMain(); }
  ```

- **PERF-7** Skip the rendering of long content that is off-screen with `content-visibility: auto` and a
  `contain-intrinsic-size` (a placeholder size, so the scrollbar stays steady). Newly available; where unsupported
  the content renders normally. After adding it, check that in-page search and links to anchors inside the skipped
  content still land where they should.

- **PERF-8** Do not ship script for what the platform does: `<details>`, `<dialog>`, `popover`, `position: sticky`,
  `scroll-snap`, `:has()`, `inert`, `loading="lazy"`, `Intl`. Each replaced library removes bytes and a class of bug
  (CSS-8, DLG-1, JS-3).

- **PERF-9** Split what a first visit does not need. Load a heavy, rarely used widget (an editor, a chart library, a map)
  with a dynamic `import()` when the user asks for it. Do not add a utility or date library for something `Intl`,
  `URL` or the array methods already do.

- **PERF-10** Watch with observers, not loops. `IntersectionObserver` for "is it visible", `ResizeObserver` for size,
  `requestAnimationFrame` for a visual update. Mark scroll and touch listeners `{ passive: true }`. Do not read layout
  (`offsetHeight`) and write styles in the same loop; batch the reads, then the writes.

- **PERF-11** A third-party script is `async` or `defer`, never blocking, loaded after the first screen when it can
  be. Add `preconnect` only for an origin the first screen uses, and no more than a few.

- **PERF-12** Measure with the tools the project has: the browser's performance panel, Lighthouse, or the
  `web-vitals` library for field data. Name the measure and the number in the hand-off. When you have no browser, say
  "not measured".
