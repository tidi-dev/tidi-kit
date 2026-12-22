---
name: brainstorm
description: "Use when a feature, component, behaviour change or technical decision has requirements or direction that are not yet settled. Clarifies intent, compares two or three approaches, and produces a design doc the user approves before any plan or code. Skip for clear, one-step tasks."
---

# Brainstorm

Find out what the user wants and why before anything is built. Your belief about their intent is thinner than it feels; good questions fill it in.

## Read first

If `BLUEPRINT.md` exists at the git root, read it before anything else. It holds the business context, so do not ask
about anything it already answers.

When `blueprint-gate` calls you in question-only mode, ask only its questions, one at a time as the gate says, and skip the design doc.

## Skip or start

- Everything that matters is already in the request ("make the icon cornflower blue"): do it and say what you did. No design doc.
- Something non-trivial is missing: start. Nothing gets built until the design doc is approved (see Gate).
- Several independent subsystems in one request: say so, agree an order, and run this skill once per subsystem. Do this before spending questions on details.

## Look first

In an existing project, read what the request touches before your first message: the files, docs and earlier decisions it points at. Keep going until you can say how those parts work today and what the change would touch. Never ask what the project already answers.

## The conversation

- **First message:** if they gave a detailed request, echo it back in about 200 words (what, for whom, why), add what you found that changes the picture (a constraint, a conflict, a cheaper path), then ask the one question whose answer would most change what gets built. If they gave only an idea, ask one open question about the biggest unknown and say what the answer changes.
- If they did not ask for this skill (by name, by invoking you, or by asking for a design discussion), end with your question plus a one-line offer to just get going. Taking it ends this skill: state any significant build choice (platform, language, medium) in one line, then do the task through the normal workflow. If they did ask, end with the question only.
- **One question per message**, one sentence, built on their last answer or on something you found. Plain words, their vocabulary, no process jargon.
- **Describe before menu.** Open questions first; their own words carry intent that your options cannot. Offer a short list only if they are stuck. "Just guess" means propose something concrete.
- **Ground to cover (territory, not a script):** what it is and why now, what success looks like, goals / non-goals / anti-goals, prior art, current state, the details they care about, and which build choices (platform, language, tools) are theirs and which they hand to you. Your own defaults go in the doc as your call, never as their agreement.
- **Recon on offer.** When going further would help (deeper into code, their files, the web), say what you would look for and let them decide. Web research goes to the `researcher` agent: pass it the plan folder the design will use (`plans/<YYMMDD-HHMM>-<topic>/`, fixed now and reused when you save the design) so it writes its report there. It works in its own context and returns a recommendation and the report path to bring back into the conversation.
- **Playback.** Each time one part is clear, describe it back in 200-300 words, then ask about the next part. Only what they said goes in as theirs; anything you filled in is marked as your proposal with the reason. End each playback by asking what is wrong or missing.
- **Spike.** When a quick throwaway build is the cheapest way to learn, offer one. If they say yes, build it labelled throwaway, with minimal tests and no plan. Bring what it taught back into the conversation. Keeping it afterwards is a new request through the Gate.

## Approaches (its own message)

Once you understand the goal, and before writing anything up:

1. Generate real alternatives, then drop weak ones: those that work against the stated why or that existing work rules out.
2. Present the two or three left. For each: how it fits what the project already does, what it trades off on concrete dimensions (complexity, cost, speed, maintainability), and what it makes harder later.
3. Name the simplest option that meets the requirements. When two are close, prefer it (YAGNI, KISS).
4. Recommend one with a reason and ask which way to go. Wait for their pick or acceptance before the UI choices or any draft. If only one approach is sensible, say why the others do not fit.

## UI choices (anything with a user interface)

The fixed identity in `.claude/templates/DESIGN.template.md` §1 always applies: never ask about it. Every row of its §2 "Project choices" is this project's to settle, after the approach is picked and before the doc. Take answers the blueprint already gives. Ask each remaining row one at a time with AskUserQuestion, with two options: your recommendation first, labelled (Recommended), and one real alternative; the user may type their own answer. Rows they state or accept go under "What the user decided"; rows they hand over or leave alone go under "Builder calls". These become `DESIGN.md`.

**Layout demos.** For any layout, UX or UI work, once those choices are settled, build about three MVP demo layouts as throwaway static HTML (labelled throwaway, no installs, no real data) and let the user pick one or edit it. Record the pick and the edits under "What the user decided". Component and page code waits for that choice.

## Size, then write

Say how big the work is; they can override.

| Size | Design doc |
|---|---|
| Small change | short: what you settled together, one or two lines per point |
| Project | full, from `.claude/skills/writing-plans/templates/design.md` |

Both cover: intent and why; goals, non-goals, anti-goals; constraints; the approaches, which one was picked and why; the decisions they made, as they made them; what is left to the builder. If the work grows mid-task, stop, say so and step up a size.

Save to `plans/<YYMMDD-HHMM>-<topic>/design.md` (the folder the plan will use). Do not commit it unless asked. Their preferences on location win.

## Builder check (projects only)

Dispatch a fresh subagent with `builder-check-prompt.md` from this folder. Tell the user a reviewer reads the doc first and you may return with a few questions. Do not hand the doc over until the check is back. Sort what it asks into three piles:

- **Answered already** by the conversation or the project: put the answer in the doc.
- **Minor**: a sensible builder could settle it without changing what is built. Decide it and mark it as your call.
- **Theirs**: only the user can answer, and the answer changes what is built. Ask them one at a time, most important first, with two options each as above.

Update the doc, then hand it over with a short list of your calls. That is the only question round the check produces. With no subagent tool, read the doc as that builder yourself.

## Gate

Nothing gets built until the user approves the design doc (the short one for a small change, the full one for a project). Building means product code, scaffolding, installing dependencies, creating projects, or invoking an implementation skill. Reading and exploring are fine. Exceptions: an approved spike, the throwaway layout demos (see UI choices), and a user who opted out of the questions (then this skill is done).

After approval the next step is the `writing-plans` skill, and no other skill.
