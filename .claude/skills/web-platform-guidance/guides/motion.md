# Motion

Motion tells the user something changed or where something went. It is not decoration (LOOK-12). If `DESIGN.md`
lists no transitions, add none beyond the state feedback in MOTION-3.

- **MOTION-1** Animate `transform` and `opacity` only. Animating `width`, `height`, `top`, `left` or `margin`
  makes the browser lay the page out on every frame. To open a panel, scale or translate it, or use a grid row
  that goes from `0fr` to `1fr`.

- **MOTION-2** Short and plain: 100 to 200 ms for feedback (hover, press, toggle), 200 to 300 ms for something
  entering or leaving, never above about 400 ms. Use ease-out for things that appear and ease-in for things that
  leave. No bounce, overshoot or elastic easing in product UI.

- **MOTION-3** Feedback is allowed without a design decision: a colour or underline change on hover and focus, a
  slight darkening on press, and a transition of that change. Nothing moves, scales or lifts.

- **MOTION-4** Put movement behind the reduced-motion query, so the safe version is the default and the motion is
  the addition. Keep opacity and colour changes under reduced motion; remove translation, scale and parallax.
  Widely available.

  Bad:

  ```css
  .toast { animation: slide-in .4s; }
  @media (prefers-reduced-motion: reduce) { .toast { animation: none; } }
  ```

  Good:

  ```css
  .toast { opacity: 1; }
  @media (prefers-reduced-motion: no-preference) {
    .toast { animation: slide-in .25s ease-out; }
  }
  ```

  Do the same for script: `matchMedia('(prefers-reduced-motion: reduce)').matches` decides
  `scrollIntoView({ behavior })`. In CSS, set `scroll-behavior: smooth` only inside the `no-preference` query.

- **MOTION-5** Animate a dialog, popover or any element that goes between `display: none` and shown with
  `@starting-style` for the entry and `transition-behavior: allow-discrete` for the exit. Newly available: where it
  is missing the element simply appears and disappears, which is a correct result, so no fallback is needed.

  ```css
  dialog { opacity: 0; transition: opacity .2s ease-out, overlay .2s allow-discrete, display .2s allow-discrete; }
  dialog[open] { opacity: 1; }
  @starting-style { dialog[open] { opacity: 0; } }
  ```

  Keep the `@starting-style` block at the top level of a global stylesheet, not inside a scoped one.

- **MOTION-6** Use the View Transition API for a change of view only as an enhancement, after checking that it
  exists, and never so that content is unreachable without it. Same-document and cross-document transitions are
  both Newly available.

  ```ts
  function go(update: () => void) {
    if (!document.startViewTransition || matchMedia("(prefers-reduced-motion: reduce)").matches) return update();
    document.startViewTransition(update);
  }
  ```

- **MOTION-7** Scroll-driven animation (`animation-timeline: scroll()` or `view()`) is for a progress bar or a
  small reveal, not for a story the page cannot be read without. Wrap it in `@supports (animation-timeline:
  scroll())` and under the reduced-motion query. No parallax, no fade-up on every section as it enters.

- **MOTION-8** Show a loading indicator only after the wait is noticeable, about 300 ms; a spinner that flashes for
  80 ms is worse than none. A spinner is for an unknown, short wait. For content whose shape you know (a list, a
  card), use a skeleton of the same dimensions so nothing shifts when the data arrives. Set `aria-busy="true"` on
  the region while it loads. Do not loop an animation that has no state to show.

- **MOTION-9** Never run an animation on first paint of the page, and never delay content to play one. The user
  should read the page the moment it is there.

- **MOTION-10** Drive script animation with the Web Animations API (`element.animate(keyframes, options)`) and
  wait on `animation.finished`, not on `setTimeout` guesses. Cancel it when the element goes away, and guard
  against it finishing after the view changed (R29).

- **MOTION-11** Do not animate layout-affecting changes you can avoid. Reserve the space (CSS-15, PERF-3) so an
  image, an ad or a late block does not push content down while the user reads.
