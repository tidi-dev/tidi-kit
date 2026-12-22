#!/usr/bin/env python3
"""What each agent of a workflow used: time, turns, tool calls and tokens (standard library only).

The numbers come from Claude Code's own transcript of every agent. A teammate or helper started in a session has
its transcript at  ~/.claude/projects/<project>/<session id>/subagents/agent-<agent id>.jsonl  (the agent id is the
one the hook already records in the roster), and the lead's own at  ~/.claude/projects/<project>/<session id>.jsonl.
Every assistant line carries `message.usage` and a timestamp.

Reading is incremental: the state of each agent (byte offset, totals) is kept in
.tidi/runtime/workflows/<id>/meter/<agent id>.json, so a hook that fires on every message only reads the new lines.
`.tidi/runtime/workflows/<id>/meter.json` is the summary the terminal dashboard reads. `analysis.md` in the plan
folder is the same data for people (`tidi analysis`, and automatically at `wf done`).

Definitions (also printed at the end of analysis.md):
  span    first to last message of the agent
  active  time the agent was working: the gaps between its messages that are shorter than five minutes. A gap
          longer than that is the agent waiting for a message or for the user, and is not counted.
  input / output   tokens the model read fresh and wrote
  cache read / cache write   tokens re-read from, or put into, Claude's prompt cache (cheaper per token; usually
          the biggest number, because every turn re-reads the conversation so far)
"""
import datetime
import glob
import json
import os
import re
import sys
import time

GAP_SEC = 300          # a longer silence is waiting, not working
SLACK_SEC = 90         # an agent can be registered a little before the workflow's own start time


def claude_home():
    return os.environ.get("TIDI_CLAUDE_HOME") or os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")


def _ts(value):
    try:
        return datetime.datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def agent_transcript(session, agent_id):
    hits = glob.glob(os.path.join(claude_home(), "projects", "*", session, "subagents", f"agent-{agent_id}.jsonl"))
    return hits[0] if hits else ""


def lead_transcript(session):
    hits = glob.glob(os.path.join(claude_home(), "projects", "*", f"{session}.jsonl"))
    return hits[0] if hits else ""


def new_state():
    return {"offset": 0, "first": None, "last": None, "active": 0.0, "turns": 0, "tools": 0,
            "in": 0, "out": 0, "cache_read": 0, "cache_write": 0, "pend_id": "", "pend": [0, 0, 0, 0],
            "models": {}}


def _usage(u):
    return [int(u.get("input_tokens") or 0), int(u.get("output_tokens") or 0),
            int(u.get("cache_read_input_tokens") or 0), int(u.get("cache_creation_input_tokens") or 0)]


def _finish(st):
    """Add the message being read to the totals. A message is written as several lines that repeat its usage;
    the last line is the final count, so it is only added once the next message begins."""
    p = st["pend"]
    st["in"] += p[0]
    st["out"] += p[1]
    st["cache_read"] += p[2]
    st["cache_write"] += p[3]
    st["pend"], st["pend_id"] = [0, 0, 0, 0], ""


def scan(path, st=None, since=None, until=None, whole=False):
    """Read the new lines of a transcript into `st` and return it. `since` and `until` keep only the lines inside a
    time window (used for the lead, whose session can hold earlier work); with a window the whole file is read."""
    st = new_state() if st is None or whole else st
    try:
        size = os.path.getsize(path)
    except OSError:
        return st
    if size < st["offset"]:                     # the file was replaced: start again
        st = new_state()
    with open(path, "rb") as f:
        f.seek(st["offset"])
        data = f.read()
    end = data.rfind(b"\n") + 1                 # a half-written last line waits for the next read
    st["offset"] += end
    for raw in data[:end].splitlines():
        try:
            row = json.loads(raw)
        except ValueError:
            continue
        t = _ts(row.get("timestamp")) if row.get("timestamp") else None
        if t is None or (since and t < since) or (until and t > until):
            continue
        if st["last"] is not None and 0 < t - st["last"] < GAP_SEC:
            st["active"] += t - st["last"]
        st["first"] = t if st["first"] is None else min(st["first"], t)
        st["last"] = t if st["last"] is None else max(st["last"], t)
        msg = row.get("message") if isinstance(row.get("message"), dict) else {}
        if row.get("type") != "assistant" or not isinstance(msg.get("usage"), dict):
            continue
        if msg.get("id") != st["pend_id"]:
            _finish(st)
            st["pend_id"] = msg.get("id") or f"row-{st['offset']}-{t}"
            st["turns"] += 1
            if msg.get("model"):
                st["models"][msg["model"]] = st["models"].get(msg["model"], 0) + 1
        st["pend"] = _usage(msg["usage"])
        for block in msg.get("content") or []:
            if isinstance(block, dict) and block.get("type") == "tool_use":
                st["tools"] += 1
    return st


def totals(st):
    """The state as plain numbers, counting the message still being read."""
    p = st["pend"]
    span = (st["last"] - st["first"]) if st["first"] is not None else 0.0
    return {"first": st["first"], "last": st["last"], "span_sec": round(span), "active_sec": round(st["active"]),
            "turns": st["turns"], "tools": st["tools"], "input": st["in"] + p[0], "output": st["out"] + p[1],
            "cache_read": st["cache_read"] + p[2], "cache_write": st["cache_write"] + p[3],
            "model": max(st["models"], key=st["models"].get) if st["models"] else ""}


# ---- the runtime's cache (read by hooks and by the dashboard) --------------------------------------------------
def _agents_of(rt, wf):
    """(session, agent record) of every agent this workflow started."""
    out = []
    start = (wf.get("created") or 0) - SLACK_SEC
    for session in wf.get("sessions") or []:
        for a in (rt.roster(session).get("agents") or {}).values():
            if a.get("agent_id") and a.get("spawned", 0) >= start:
                out.append((session, a))
    return out


def refresh(rt, wf, only=None):
    """Read what is new in the transcripts of this workflow's agents and rewrite meter.json. `only` (a set of
    agent ids) limits the reading to the agents that just did something. Never raises: a missing transcript is
    just an agent with no numbers yet."""
    try:
        summary = rt._read("workflows", wf["id"], "meter.json", default={}) or {}
        rows = summary.get("agents") or {}
        for session, a in _agents_of(rt, wf):
            aid = a["agent_id"]
            row = rows.get(aid, {})
            if only is not None and aid not in only and row:
                row.update(state=a.get("state", row.get("state", "")))
                rows[aid] = row
                continue
            path = row.get("path") or agent_transcript(session, aid)
            st = rt._read("workflows", wf["id"], "meter", f"{aid}.json") if path else None
            st = scan(path, st) if path else new_state()
            if path:
                rt._write(st, "workflows", wf["id"], "meter", f"{aid}.json")
            rows[aid] = {"agent_id": aid, "name": a.get("name") or "", "agent_type": a.get("agent_type") or "",
                         "kind": a.get("kind") or "", "state": a.get("state") or "", "session": session,
                         "spawned": a.get("spawned"), "path": path, **totals(st)}
        summary = {"workflow": wf["id"], "updated": round(time.time(), 1), "agents": rows}
        rt._write(summary, "workflows", wf["id"], "meter.json")
        return summary
    except Exception as e:  # noqa: BLE001 - measuring must never break a hook or the workflow
        print(f"tidi meter: {e}", file=sys.stderr)
        return {"workflow": wf.get("id"), "agents": {}}


# ---- the analysis ----------------------------------------------------------------------------------------------
def _events(rt, wf):
    return sorted(rt.read_events(wf=wf["id"]), key=lambda e: e.get("ts", 0))


KINDS = ("type", "lint", "test", "hook", "none")
# ASCII only, so a look-alike such as "LİNT" is not a kind. "Prevent by" needs its colon (bold marks and spaces are
# fine around it), and the kind must end at the end of the line, whitespace or one of ( * . , : ; so that "lint-like",
# "lints" and "linté" are not "lint".
_PREVENT = re.compile(r"^[ \t]*[-*]?[ \t]*\**Prevent[ \t]+by\**[ \t]*:[ \t*]*(type|lint|test|hook|none)(?=$|[\s(*.,:;])",
                      re.I | re.M | re.ASCII)


def guardable(plan_abs_dir):
    """Count the reviewer's `Prevent by: <kind>` lines in reports/code-review*.md; None when there are none."""
    by_kind = dict.fromkeys(KINDS, 0)
    for path in sorted(glob.glob(os.path.join(plan_abs_dir, "reports", "code-review*.md"))):
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            continue
        for kind in _PREVENT.findall(text):
            by_kind[kind.lower()] += 1
    total = sum(by_kind.values())
    if not total:
        return None
    return {"total": total, "guardable": total - by_kind["none"], "by_kind": by_kind}


def build(rt, wf):
    """Everything analysis.md says, as data."""
    summary = refresh(rt, wf)
    events = _events(rt, wf)
    start = wf.get("created") or (events[0]["ts"] if events else time.time())
    done = next((e["ts"] for e in reversed(events) if e.get("type") == "wf" and e.get("action") == "done"), None)
    end = done or time.time()
    paused, since = 0.0, None
    for e in events:
        if e.get("type") != "wf":
            continue
        if e.get("action") == "pause":
            since = e["ts"]
        elif e.get("action") in ("resume", "done", "stop") and since:
            paused += e["ts"] - since
            since = None
    if since:
        paused += end - since
    phases = [("start", start)] + [(e.get("phase"), e["ts"]) for e in events
                                   if e.get("type") == "wf" and e.get("action") == "phase"]
    phase_rows = [{"phase": p, "from": t, "sec": round((phases[i + 1][1] if i + 1 < len(phases) else end) - t)}
                  for i, (p, t) in enumerate(phases)]
    audits, began = [], None
    for e in events:
        if e.get("type") == "gate" and e.get("gate") == "audit":
            if e.get("status") == "RUNNING":
                began = e["ts"]
            elif began:
                audits.append({"round": len(audits) + 1, "status": e.get("status"), "sec": round(e["ts"] - began)})
                began = None
    agents = sorted(summary.get("agents", {}).values(), key=lambda r: r.get("spawned") or 0)
    lead = {}
    for session in wf.get("sessions") or []:
        path = lead_transcript(session)
        if path:
            lead = totals(scan(path, since=start, until=end, whole=True))
            break
    return {"workflow": wf["id"], "task": wf.get("task", ""), "level": wf.get("level"), "plan_dir": wf.get("plan_dir", ""),
            "status": wf.get("status"), "start": start, "end": end, "finished": bool(done),
            "wall_sec": round(end - start), "paused_sec": round(paused), "phases": phase_rows,
            "agents": agents, "lead": lead, "audits": audits, "rounds": wf.get("rounds") or {},
            "guardable": guardable(os.path.join(rt.root, wf["plan_dir"])) if wf.get("plan_dir") else None,
            "generated": round(time.time(), 1)}


def hms(sec):
    sec = int(round(sec or 0))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}h {m:02d}m" if h else (f"{m}m {s:02d}s" if m else f"{s}s")


def num(n):
    n = int(n or 0)
    return f"{n:,}" if n < 10_000 else (f"{n / 1_000_000:.1f}M" if n >= 1_000_000 else f"{n / 1000:.0f}k")


def clock(ts):
    return time.strftime("%H:%M", time.localtime(ts)) if ts else "-"


def label(a):
    return a.get("name") or a.get("agent_type") or a.get("agent_id", "?")


def short(a):
    """`po #d7c2`: the role, and the end of the agent id so two runs of one role can be told apart."""
    return f"{label(a)} #{a['agent_id'][-4:]}" if a.get("agent_id") else label(a)


def render_md(d):
    wall, active = d["wall_sec"], sum(a["active_sec"] for a in d["agents"])
    work = max(wall - d["paused_sec"], 1)
    lines = [f"# Analysis: {d['task'][:90]}", "",
             f"Workflow `{d['workflow']}` · level {d['level']} · plan `{d['plan_dir'] or 'none'}` · "
             f"{'finished' if d['finished'] else 'still running at'} {time.strftime('%Y-%m-%d %H:%M', time.localtime(d['end']))}",
             "", "## Time", "", "| | |", "|---|---|",
             f"| Total, start to {'done' if d['finished'] else 'now'} | **{hms(wall)}** |"]
    if d["paused_sec"]:
        lines.append(f"| Of which paused | {hms(d['paused_sec'])} |")
    lines += [f"| Teammates' and helpers' active time added up | {hms(active)} ({active / work:.1f}x the wall clock; more than 1x "
              "means agents worked at the same time) |", "", "| Phase | From | Took |", "|---|---|---|"]
    lines += [f"| {p['phase']} | {clock(p['from'])} | {hms(p['sec'])} |" for p in d["phases"]]
    if d["audits"]:
        lines += ["", "| Codex audit | Result | Took |", "|---|---|---|"]
        lines += [f"| round {a['round']} | {a['status']} | {hms(a['sec'])} |" for a in d["audits"]]
        lines.append("\nCodex runs outside Claude Code, so its tokens are not measured here.")
    lines += ["", "## Agents", "",
              "| Agent | Model | Started | Span | Active | Turns | Tools | Input | Output | Cache read | Cache write |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    tot = dict(span_sec=0, active_sec=0, turns=0, tools=0, input=0, output=0, cache_read=0, cache_write=0)
    for a in d["agents"]:
        lines.append(f"| {short(a)} | {a['model'].replace('claude-', '') or '-'} | "
                     f"{clock(a.get('first'))} | {hms(a['span_sec'])} | {hms(a['active_sec'])} | {a['turns']} | {a['tools']} | "
                     f"{num(a['input'])} | {num(a['output'])} | {num(a['cache_read'])} | {num(a['cache_write'])} |")
        for k in tot:
            tot[k] += a[k]
    L = d["lead"]
    if L:
        lines.append(f"| lead (this session, inside the workflow) | {L['model'].replace('claude-', '') or '-'} | "
                     f"{clock(L.get('first'))} | {hms(L['span_sec'])} | {hms(L['active_sec'])} | {L['turns']} | {L['tools']} | "
                     f"{num(L['input'])} | {num(L['output'])} | {num(L['cache_read'])} | {num(L['cache_write'])} |")
        for k in tot:
            tot[k] += L[k]
    lines.append(f"| **Total** | | | | **{hms(tot['active_sec'])}** | {tot['turns']} | {tot['tools']} | **{num(tot['input'])}** | "
                 f"**{num(tot['output'])}** | {num(tot['cache_read'])} | {num(tot['cache_write'])} |")
    roles = {}
    for a in d["agents"] + ([dict(L, name="lead", agent_type="lead", agent_id="lead")] if L else []):
        r = roles.setdefault(label(a), dict(runs=0, active_sec=0, input=0, output=0, cache_read=0, cache_write=0))
        r["runs"] += 1
        for k in ("active_sec", "input", "output", "cache_read", "cache_write"):
            r[k] += a[k]
    lines += ["", "## By role", "", "| Role | Runs | Active | Input | Output | Cache read | Cache write |", "|---|---|---|---|---|---|---|"]
    lines += [f"| {k} | {v['runs']} | {hms(v['active_sec'])} | {num(v['input'])} | {num(v['output'])} | {num(v['cache_read'])} | "
              f"{num(v['cache_write'])} |" for k, v in sorted(roles.items(), key=lambda kv: -kv[1]["active_sec"])]
    if d["rounds"]:
        lines += ["", "## Rounds", "", ", ".join(f"{k} {v}" for k, v in sorted(d["rounds"].items()))]
    g = d.get("guardable")
    if g:
        k = g["by_kind"]
        lines += ["", "## Guardable findings", "",
                  f"Guardable findings: {g['guardable']} of {g['total']} (type {k['type']}, lint {k['lint']}, "
                  f"test {k['test']}, hook {k['hook']})",
                  "", "This is the reviewer's own claim of what a tool could have caught, not a measure of what tools did catch."]
    lines += ["", "## How to read this", "",
              "- **Span** is from an agent's first to its last message. **Active** is the time it was working: gaps between its "
              "messages shorter than five minutes. A longer gap is the agent waiting for a message or for you, and is not counted.",
              "- **Input** and **Output** are the tokens the model read fresh and wrote. **Cache read** and **Cache write** are "
              "tokens re-read from, or put into, Claude's prompt cache: cheaper per token, and usually the biggest number, because "
              "every turn re-reads the conversation so far.",
              "- A role that appears several times (for example `po`) was started again for each change to the plan.",
              "- Numbers come from Claude Code's transcripts of each agent. An agent whose transcript could not be found shows zeros.",
              ""]
    return "\n".join(lines)


def write(rt, wf):
    d = build(rt, wf)
    rt._write(d, "workflows", wf["id"], "analysis.json")
    path = ""
    if wf.get("plan_dir") and os.path.isdir(os.path.join(rt.root, wf["plan_dir"])):
        path = os.path.join(wf["plan_dir"], "analysis.md")
        with open(os.path.join(rt.root, path), "w") as f:
            f.write(render_md(d))
    return d, path
