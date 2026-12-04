---
name: writing-plans
description: Use when you have a spec or requirements for a multi-step task, before touching code
model: sonnet
---

# Writing Plans

## Overview

Write implementation plans for an engineer who has not seen this codebase or this spec. Assume they write idiomatic code in the project's language once they know the exact interface and the exact test, and that they will make a reasonable choice wherever the plan leaves one open. What they cannot know is what you decided: which files, which names and signatures, which values from the spec, which tests prove each task. Document those. Give them the whole plan as bite-sized tasks. DRY. YAGNI. TDD. Do not commit unless asked.

**Announce at start:** "I'm using the writing-plans skill to create the implementation plan."

**Save plans to:** `plans/<YYMMDD-HHMM>-<feature-name>/` `plan.md` is the overview (under 80 lines, one line per phase with status and a link), and each task group below becomes its own `implementation-phase-N.md`.
- (User preferences for plan location override this default)

**Templates:** start every file from `templates/` in this skill's folder: `plan.md` and `implementation-phase-N.md`; `test-phase.md` (only when the work changes UI) and `guard-phase.md` (always last) for the two closing phases; `decisions-log.md` once there is a decision to record, and `spike-results.md` only when a phase proves the platform first. Keep their section structure; replace the placeholders. Reviews go to the plan's `reports/` folder (`code-review-guard.md` and `codex-review.md`, from the guard-phase only: a numbered phase gets no review of its own, because a later phase may change what an earlier one built). The spec is the plan folder's `design.md` (from `templates/design.md`, written by the `brainstorm` skill).

## Scope Check

If the spec covers multiple independent subsystems, it should have been broken into sub-project specs during the brainstorm step. If it wasn't, suggest breaking this into separate plans — one per subsystem. Each plan should produce working, testable software on its own.

## File Structure

Before defining tasks, map out which files will be created or modified and what each one is responsible for. This is where decomposition decisions get locked in.

- Design units with clear boundaries and well-defined interfaces. Each file should have one clear responsibility.
- You reason best about code you can hold in context at once, and your edits are more reliable when files are focused. Prefer smaller, focused files over large ones that do too much.
- Files that change together should live together. Split by responsibility, not by technical layer.
- In existing codebases, follow established patterns. If the codebase uses large files, don't unilaterally restructure - but if a file you're modifying has grown unwieldy, including a split in the plan is reasonable.

This structure informs the task decomposition. Each task should produce self-contained changes that make sense independently.

## Task Right-Sizing

A task is the smallest unit that carries its own test cycle and is worth a
fresh reviewer's gate. When drawing task boundaries: fold setup,
configuration, scaffolding, and documentation steps into the task whose
deliverable needs them; split only where a reviewer could meaningfully
reject one task while approving its neighbor. Each task ends with an
independently testable deliverable.

## Parallel Execution (always consider it)

Always look for work that can run in parallel to save time. Order phases and tasks by real dependencies, not by layer. Example: the frontend builds its UI against the agreed API contract (types plus mocked responses) while the backend builds that API. The frontend does not wait for the backend to finish.

- Fix the shared contract first: types, API shapes, schemas, route names. Put it in its own small task, or in the `Produces` block of the earliest task. Every parallel track then consumes the same contract.
- With a backend and a frontend, the BA writes `contract.md` in the plan folder: one API constant per endpoint (`GET_USER_DETAIL`) with method and path, the error shape, the check order and the shared files. Plan tasks cite it by id and never repeat it. Docker files belong to the side that uses them, so neither side waits for the other's compose file.
- Shape the work as foundation first, then modules: foundation tasks create every shared file (constants file, shared types, error helper, database setup, test helpers, container files), one backend and one frontend foundation task, started together; then one task per module folder, which a clone of the developer can take. Modules share no file.
- Give each phase and each task a `Depends on` line: the tasks it really needs, or `none`. Tasks whose dependencies are met can run at the same time, each with its own implementer agent.
- Tracks that run in parallel must not edit the same files. If two tracks would touch one file, give that file to one track or make the tracks run in sequence.
- Add an integration task where the tracks meet (swap mocks for the real API). It depends on every track it joins.
- Keep work sequential only when there is a real dependency, and state that dependency.

## UI and Layout Work

- **Layout first.** If `design.md` or `DESIGN.md` records no layout the user confirmed, Phase 1 is `Layout choice`: about three throwaway MVP demo layouts (static HTML, no installs), and the user picks or edits one (`→ user`). Every phase that builds UI `Depends on` it. If a layout was already confirmed, cite it in `Global Constraints`.
- **No e2e during or after a build phase.** A numbered phase's Verify gate runs lint, typecheck, unit and integration only, and finishing Phase 1 (or any phase) never triggers Playwright. E2E lives in one named phase, `test-phase`, which runs once after every build phase and names the spec files for the changed UI, never the whole suite. Write a spec in the phase that builds the UI; run it only in `test-phase`.

## Step Granularity

**Each step is one action with a checkable result:**
- "Write the failing test" - step
- "Run it to make sure it fails" - step
- "Implement the minimal code to make the test pass" - step
- "Run the tests and make sure they pass" - step
- "Commit" - step

## Plan Documents

The layout lives in `templates/` and nowhere else: `templates/plan.md` for the overview, `templates/implementation-phase-N.md` for each phase. Copy them; don't rebuild them from memory. What the sections must contain:

- **Header** (`Goal`, `Architecture`, `Tech Stack`, `Spec`, `Status`): every plan starts with it. `Spec` is the path to the design doc this plan implements — the plan argues from the spec, so the spec travels with it; executors read both.
- **Global Constraints:** the spec's project-wide requirements — version floors, dependency limits, naming and copy rules, platform requirements — one line each, with exact values copied verbatim from the spec. Every task's requirements implicitly include this section.
- **Review Focus:** the five input classes or failure modes the spec implies but no task's tests exercise that are most likely to bite a person using this software — one line each, naming the input or condition and the behavior a reasonable person would expect, most likely first. The spec is a vision document: it says what the software must do, not everything it will meet, and its silence on an input is not permission for that input to break the program. Write the list once, with the spec in front of you. Then, for each line, add the test that pins it to the task that owns the code, in that task's own step style.
- **Each task:** `Files` (exact paths to create, modify and test), `Depends on` (task ids or `none`, see Parallel Execution), then `Interfaces` — `Consumes` (what this task uses from earlier tasks, exact signatures) and `Produces` (what later tasks rely on: exact function names, parameter and return types). A task's implementer sees only their own task; this block is how they learn the names and types neighboring tasks use. Then the checkbox steps: failing test, run it (FAIL), implement the named signature, run it (PASS), commit. A code step carries one line on the approach only when the signature and the test leave a choice (which library call, which data structure), and a code block only for an algorithm they do not determine.
- **Closing phases are named, not numbered.** Build phases are `implementation-phase-N.md`. The two closing phases use these names and no number, in the phases table and as file names:
  - **`test-phase`** (`test-phase.md`, only when the work changes UI or has e2e specs): lists the specific e2e spec files for the changed UI and runs only those, once, after every build phase. Depends on every build phase. Leave it out otherwise.
  - **`guard-phase`** (`guard-phase.md`, always last, every plan): `tailor` simplifies first (`simplify` mode, tests stay green); then `tailor` in `review` mode and the `codex-reviewer` agent review the whole change at the same time, both read-only and independent; the main session reconciles the two reports (`reports/guard-reconcile.md`) and one fix pass follows. `tailor` judges the code; `codex-reviewer` also checks the chain from the user's prompt to the design, the plan and the code for misunderstandings, and anything that depends on what the user meant goes to the user. Depends on `test-phase`, or on every build phase if there is none. `critical`, `high` and Must fix findings get fixed test-first, the rest are fixed or recorded. Fill in the check commands and the folder path; don't add or drop steps. A plan without a `guard-phase` is not finished.
- **Commit steps** name the commit message only. Staging follows the project's commit rules (`/commit`, the `git-manager` agent): stage what `git status` shows, never a hand-picked file list.

## What a Step Contains

A step is done when the implementer can write exactly one reasonable thing
from it. That is the whole requirement: unambiguous, not complete. Each kind
of step carries what makes it unambiguous and nothing more:

- **A test step:** the test's name and its assertions, as code, with the
  spec's exact values in them.
- **A code step:** the exact signature (name, parameters, return type), the
  file it lives in, and the specific values the spec pins. The implementer
  writes the body. A body appears only for an algorithm the signature and
  tests do not determine, or for exact copy the spec fixes.
- **A verification step:** the command to run and the output that means it
  passed.
- **A reference to another task:** that task's Interfaces block says what
  to use; the plan does not repeat that task's code.

A plan is the set of decisions the implementer cannot make alone. A plan
longer than the code it describes has written the code instead. Lines that
decide nothing ("TBD", "handle edge cases", "add appropriate validation",
"write tests for the above", a type or function no task defines) are the
opposite failure, and the self-review catches both.

## Self-Review

After writing the complete plan, look at the spec with fresh eyes and check the plan against it. This is a checklist you run yourself — not a subagent dispatch.

**1. Spec coverage:** Skim each section/requirement in the spec. Can you point to a task that implements it? List any gaps.

**2. Step scan:** Every step must let the implementer write exactly one reasonable thing, and no step may carry more than that: a line that decides nothing is a gap, a function body the signature and tests already determine is a transcript. Fix both.

**3. Type consistency:** Do the types, method signatures, and property names you used in later tasks match what you defined in earlier tasks? A function called `clearLayers()` in Task 3 but `clearFullLayers()` in Task 7 is a bug.

**4. Review Focus:** For each input class or failure mode the spec implies, is there a task whose tests exercise it? The five uncovered ones most likely to bite a person go in the Review Focus section, and each line there gets its test added to the owning task. An empty section means you checked and found none, not that you skipped the check.

**5. Parallelism:** Does any task wait on another without a real dependency? Could the frontend, backend or test work start earlier against an agreed contract? Do two parallel tasks edit the same file? Fix the `Depends on` lines.

**6. Proportion:** Compare the plan's length to the spec's. A plan several times longer than the spec it implements is a transcript of the program, not a plan. If code blocks are most of the document, replace bodies with signatures, test names and assertions, and check that each step is still unambiguous.

**7. Closing phases:** Is the last row of the phases table `guard-phase`, depending on every other phase, with its check commands filled in? For UI work, is there a `test-phase` before it that names its spec files, and is e2e absent from every numbered phase? If not, fix it.

If you find issues, fix them inline. No need to re-review — just fix and move on. If you find a spec requirement with no task, add the task.

## Execution Handoff

After saving and self-reviewing the plan, link it for your human partner to read:

**"Plan complete and saved to `plans/<folder>/plan.md`. Please review the plan. Does it capture what you want?"**

Wait for explicit approval before implementing anything, and record it in the plan's `**Status:**` line. If a command such as `/kickoff` invoked this skill, return to it instead of implementing. Otherwise, once approved, implement in this session (implement with the project's implementer agent — `nextjs-fe-developer` in a React or Next.js project — with no review between phases; then `test-phase` for UI work, and finally `guard-phase`, the only review step: `tailor` simplifies, then `tailor` (review) and `codex-reviewer` review in parallel, the main session reconciles them, and one fix pass follows). Run tasks whose `Depends on` are met in parallel, one implementer agent per task, sent in a single message. Run the rest one at a time. Tick the plan's checkboxes as you go. Stop and ask when a task reveals a decision the plan did not settle.
