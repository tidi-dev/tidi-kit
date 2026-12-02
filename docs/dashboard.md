# The laptop dashboard and iTerm2 setup

The dashboard is one small program, `tidi`, that shows what the agents in your projects are doing. It is a
window, not a control room: it only **reads** each project's own `.tidi/runtime/` files. It never writes into a
project, never sends anything to an agent, never starts or stops work, and no agent can call it. Close it
whenever you like. Every project works the same without it.

It needs Python 3 and nothing else. It is installed once on the laptop, not per project.

## Try it first, without installing

```bash
python3 /path/to/tidi-kit/dashboard/tidi demo
```

This prints a **sample** screen so you can see the layout. Every value in it is invented, and the screen says so
at the top and the bottom. Real views never show sample data.

## Install (optional)

```bash
/path/to/tidi-kit/dashboard/install-dashboard.sh --dry-run    # shows what would happen
/path/to/tidi-kit/dashboard/install-dashboard.sh              # copies one file to ~/.local/bin/tidi
/path/to/tidi-kit/dashboard/install-dashboard.sh --uninstall  # removes it again
```

- It copies **one file**. No sudo, no background service, no change to your shell profile or to Claude Code.
- If a different command called `tidi` already exists, it stops and changes nothing.
- An older copy of the dashboard is backed up as `tidi.bak` before it is replaced.
- If `~/.local/bin` is not on your `PATH`, the script tells you. Either add that folder to `PATH` yourself, pass
  another folder with `--prefix`, or run the dashboard by its full path.
- Uninstalling removes only that one file. Your project list (`~/.config/tidi/projects.json`) stays until you
  delete it.

## Tell it which projects it may show

The dashboard shows only the projects you register. It never scans your disk.

```bash
cd /path/to/project-a && tidi projects add      # register the project you are in
tidi projects add /path/to/project-b            # or by path
tidi projects                                   # list
tidi projects remove /path/to/project-b         # forget one (the project itself is not touched)
```

The list is a small private file (`~/.config/tidi/projects.json`, readable only by you). It holds each
project's id, folder and name. It holds no messages, prompts or tasks.

## Commands

| Command | Shows |
|---|---|
| `tidi status [project]` | One project, once. Default: the project of the folder you are in |
| `tidi messages [project] [-n 40]` | That project's recorded agent messages |
| `tidi watch [project]` | One project, live, refreshed about once a second |
| `tidi watch --all` | All registered projects: one summary line each, **no messages** |
| `tidi projects` | The list you registered |
| `tidi demo` | The labelled sample screen |

`[project]` is a registered name, the start of a project id, or a path. If two projects have the same name,
`tidi` asks for the path or the id instead of guessing. Keys in `watch`: `q` quits; in `--all`, `1`-`9` opens a
project and `a` goes back to the overview.

## What you see

One project (real capture from a test run; the tree is a throwaway sandbox):

```
TIDI | product-service | main | Level 2 standard | phase build | RUNNING | 11m
wf-261202-205235-e892 Task: Add a way to delete a product by its numeric id, and a way to change a product's price to …

AGENTS  really spawned in this workflow (model = what Claude Code reported)
  ba          ba                claude-sonnet-5-5 (asked: sonnet) idle    21:02
  developer   developer         claude-sonnet-5-5 (asked: sonnet) idle    21:03
  reviewer    tailor            claude-sonnet-5-5 (asked: sonnet) idle    21:03
  configured for this level, not started: po, codex, writer, git

LIVE MESSAGES  attempted → sent → answered. Whether the reader has read it is not observable.
  21:03 reviewer → developer     BUG_REPORTED | REV-1..REV-3 | plan v2, tree on 50a05c4 | round 1                 answered
  21:03 developer → reviewer     ACK | REV-1..REV-3 | round 1 | working on it, test first.                        answered
  21:03 developer → reviewer     FIX_COMPLETED | REV-1, REV-2, REV-3 | plan v2, tree on 50a05c4 (uncommitted) |…  answered
  21:03 reviewer → developer     REVIEW_APPROVED | M1 delete-and-reprice | plan v2, tree on 50a05c4 (uncommitt…   sent
  21:03 reviewer → main          REVIEW_APPROVED | M1 delete-and-reprice | plan v2, tree on 50a05c4 (uncommitt…   sent

STAGES plan ✖  build ✔  review ✔  audit ·  docs ·   2/6 gates passed
ROUNDS review 1/3
GATES  plan STALE | user_plan PENDING | tests PASSED | review APPROVED | audit PENDING | docs PENDING
tests: $ python3 -m unittest discover -s tests -> exit 0 in 0.0s | ............... / ---------------------------…

RESOURCES workers active 0 / limit 2 (limit is enforced per project only) | Claude process memory: 362 MB | macOS memory pressure: normal
```

All projects (real capture; two test projects with the same folder name, told apart by id):

```
TIDI | all registered projects   summaries only; open one project to see its messages

   project               id       level       phase    status   agents    gates  last activity  mem     attention
 1 product-service       1ac8eba6 2 standard  build    RUNNING  0 active  2/6    8m ago         -       plan STALE
 2 product-service       9dbb1d17 1 simple    start    RUNNING  0 active  0/1    24s ago        334 MB

macOS memory pressure: normal   (measured; nothing here schedules or limits work across projects)
```

How to read it:

- **AGENTS** lists agents that were really started, with the model Claude Code reported. A name means a
  teammate; `-` means an ordinary helper. Roles that are planned but not started are listed separately, so a
  plan is never shown as a running agent.
- **LIVE MESSAGES** shows the first line of each message. *attempted* = the tool was called. *sent* = Claude
  Code accepted it. *answered* = the recipient later wrote back to the sender. *BLOCKED* = the kit's guard
  refused it. Claude Code does not report whether a message was read, so the dashboard never claims it.
- **STAGES** shows only the stages this level uses: `✔` passed, `✖` needs attention, `●` current, `·` not yet.
  A typo shows one stage, not a long pipeline. There are no percentage bars, because nobody can measure them.
- **GATES** are the recorded results, with the real test command and exit code.
- **RESOURCES**: memory is the measured size of that project's Claude Code process when it can be found,
  otherwise `UNAVAILABLE`. Memory pressure is what macOS reports. Token or subscription usage is not shown,
  because Claude Code does not expose it reliably.
- Anything that cannot be known is shown as `unknown` or `UNAVAILABLE`, never guessed.

## Privacy and limits

- Each project keeps its own event log in `.tidi/runtime/events.jsonl`: time, sender, recipient, the first line
  and a short preview of each message, gate results, agent starts and stops. Things that look like passwords or
  keys are masked before writing. The log rotates at about 5 MB and is ignored by git.
- The all-projects view reads summaries only and does not open message text.
- The dashboard is not a tool inside Claude Code, and the kit gives agents no command for it.
- **Limit:** everything runs under your macOS account. Any program you run could open these files directly. The
  separation between projects is a rule the kit and Claude Code follow, not a wall the operating system
  enforces.

## Measured cost

Measured on this MacBook with `ps` while a real workflow was running, sampling every two seconds:

| View | Time watched | CPU average | CPU peak | Memory |
|---|---|---|---|---|
| `tidi watch <project>` | 40 s | 0.3 % | 2.8 % | 17 MB |
| `tidi watch --all` (2 projects) | 20 s | 0.5 % | 10.7 % (one sample at start-up) | 17 MB |

Method and limits: `ps -o %cpu,rss` of the dashboard process only; short runs, two projects, small logs. For
comparison, one Claude Code session with teammates measured 330 to 360 MB.

## Optional: a status line inside Claude Code

Claude Code can show one line at the bottom of its screen. The kit can fill it from the ledger:

```
product-service | L2 review | 1 active | sonnet-5-5 | review CHANGES_REQUIRED
```

It is off by default, and the installer never touches an existing status line. To switch it on for one
project, put this in that project's `.claude/settings.local.json`:

```json
{ "statusLine": { "type": "command", "command": "python3 .tidi/scripts/tidi_local.py statusline" } }
```

If you already have a status line you like, keep it; a project can have only one.

## iTerm2 setup (checked against iTerm2 3.4.23)

Goal: project names in a list on the left, Claude Code in the middle, the dashboard in a pane on the right.
Everything below uses iTerm2's own settings. Nothing needs a restart, and running sessions are not touched.

```
┌───────────────┬──────────────────────────────────────┬──────────────────────────┐
│ shop-api      │                                      │ TIDI | shop-api | …      │
│ shop-web      │   claude                             │ AGENTS …                 │
│ billing       │   > /orc Add product search          │ LIVE MESSAGES …          │
│ …             │                                      │ GATES …                  │
└───────────────┴──────────────────────────────────────┴──────────────────────────┘
  tabs on the left          Claude Code                    tidi watch
```

1. **Tabs on the left.** iTerm2 → Preferences → Appearance → General → **Tab bar location: Left**.
   On this laptop it is already set that way (the stored setting `TabViewType` reads `2`).
   To keep the list visible with a single tab: Appearance → Tabs → **Show tab bar even when there is only one
   tab**.
2. **Name each tab after its project.** Double-click the tab, or menu Window → Edit Tab Title, and type the
   project name. If programs keep renaming it, switch off Profiles → General → **Applications in terminal may
   change the title** for that profile.
3. **Colour a tab (optional).** Right-click the tab → Tab Color. One colour per project makes the list quick to
   scan.
4. **Switch quickly.** `Cmd+1` … `Cmd+9` jump to a tab by position. `Cmd+Shift+[` and `Cmd+Shift+]` go to the
   previous and next tab.
5. **Dashboard on the right.** In the project's tab press `Cmd+D` to split into left and right panes, then in
   the new pane run `tidi watch`. `Cmd+Option+arrow keys` move between panes. Close the pane with `Cmd+W`; the
   agents do not notice.
6. **Save the layout.** Window → Save Window Arrangement stores tabs and panes. Restoring an arrangement
   reopens the layout and folders, **not** the running programs: start `claude` and `tidi watch` again.

What was checked and what was not: the installed version (3.4.23) and the tab bar setting were read from this
laptop. The menu paths and shortcuts are iTerm2's documented defaults; nobody pressed them here, and wording
can differ slightly between versions (the menu is "Preferences" in 3.4 and "Settings" in newer ones).

**What Claude Code already shows by itself.** Teammates run inside your Claude Code session and their activity
appears there; Claude Code's own documentation describes keys for moving between teammates. Use that first.
The dashboard adds what Claude Code does not show in one place: the message history between agents, the
gates, and several projects at a glance.

Claude Code can also put each teammate in its own iTerm2 pane (`teammateMode`), but that needs an extra
third-party tool and iTerm2's Python API. The kit does not use or require it.
