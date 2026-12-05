#!/usr/bin/env python3
"""Tidi Kit hook for Claude Code (PreToolUse, PostToolUse, SubagentStart, SubagentStop, TeammateIdle).

It does three things, all inside this one project:
  1. Guard: refuse a SendMessage whose recipient is not an agent of this session (project isolation),
     and refuse new named workers while the workflow is paused, over its worker limit, or the Mac is
     under critical memory pressure.
  2. Roster: remember which agents this session really spawned, with the model Claude Code reported.
  3. Record: append what was observed to .tidi/runtime/events.jsonl for `/orc status` and the dashboard.

It never delivers, edits or replays a message. Exit code 2 blocks the tool call; anything else lets it run.
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tidi_local as T  # noqa: E402
import tidi_meter as M  # noqa: E402

LEAD_NAMES = {"main", "team-lead"}


def block(message):
    print(f"tidi: BLOCKED. {message}", file=sys.stderr)
    return 2


def sender_name(roster, d):
    aid = d.get("agent_id")
    if not aid:
        return "main"
    known = roster.get("agents", {}).get(aid, {})
    return known.get("name") or d.get("agent_type") or aid


def first_line(text):
    for line in (text or "").splitlines():
        if line.strip():
            return line.strip()
    return ""


def msg_type(line):
    """The protocol word a message starts with. Tolerates decoration ("REVIEW_APPROVED.", "**PLAN_READY**:"),
    because a real reviewer wrote "REVIEW_APPROVED. Ran ..." and the approval was not recognised."""
    token = line.split("|")[0].strip().strip("*`#[] ").upper().replace(" ", "_")
    if token in T.MSG_TYPES:
        return token
    head = re.match(r"[\s*`#\[]*([A-Z]+(?:_[A-Z]+)*)", line)
    return head.group(1) if head and head.group(1) in T.MSG_TYPES else ""


def delivery(resp):
    if not isinstance(resp, dict) or not resp.get("success"):
        return "failed"
    text = str(resp.get("message", "")).lower()
    if resp.get("revivedAgentId") or "resuming agent" in text:
        return "woke-recipient"
    if resp.get("queuedForAgent"):
        return "queued"
    if "inbox" in text:
        return "inbox"
    if "main conversation" in text:
        return "lead-queue"
    return "accepted"


def memory_pressure():
    """macOS kernel level: 1 normal, 2 warning, 4 critical. 0 when it cannot be read."""
    fake = os.environ.get("TIDI_TEST_PRESSURE")
    if fake:
        return int(fake)
    try:
        r = subprocess.run(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"],
                           capture_output=True, text=True, timeout=2)
        return int(r.stdout.strip() or 0)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return 0


def on_send_pre(rt, d, session):
    ti = d.get("tool_input") or {}
    to = str(ti.get("to", "")).strip()
    roster = rt.roster(session)
    frm = sender_name(roster, d)
    agents = roster.get("agents", {})
    allowed = set(LEAD_NAMES) | set(agents) | {a.get("name") for a in agents.values() if a.get("name")}
    # Only agents this session really started (or is starting) count. A name that is merely planned could
    # resolve to a session of another project with the same name.
    allowed |= {v.get("name") for v in (roster.get("pending") or {}).values()}
    if to not in allowed and not rt.config.get("isolation", {}).get("allow_cross_session_messages"):
        # Content is deliberately not logged for a refused send.
        rt.append_event({"type": "violation", "kind": "recipient-outside-team", "from": frm, "to": to[:80],
                         "tool_use_id": d.get("tool_use_id")}, session)
        return block(f"'{to}' is not a member of this session's team, so the message was not sent. "
                     "Agents in this project only message their own teammates and the lead (main). "
                     "Tell the lead (main) instead of looking for another route.")
    line = first_line(ti.get("message"))
    rt.append_event({"type": "message", "state": "attempted", "from": frm, "to": to, "msg_type": msg_type(line),
                     "ref": T.redact(line, 160), "tool_use_id": d.get("tool_use_id")}, session)
    return 0


def measure(rt, session, only):
    """Update the time and token numbers of the agents that just did something (reads only new transcript lines)."""
    wf = rt.active(session=session)
    if wf and only:
        M.refresh(rt, wf, only=set(only))


def on_send_post(rt, d, session):
    ti, resp = d.get("tool_input") or {}, d.get("tool_response") or {}
    roster = rt.roster(session)
    line = first_line(ti.get("message"))
    how = delivery(resp)
    limit = rt.config.get("events", {}).get("message_preview_chars", 400)
    rt.append_event({"type": "message", "state": "sent" if how != "failed" else "failed",
                     "from": sender_name(roster, d), "to": str(ti.get("to", "")), "msg_type": msg_type(line),
                     "ref": T.redact(line, 160), "preview": T.redact(ti.get("message", ""), limit),
                     "delivery": how, "msg_id": resp.get("msg_id") if isinstance(resp, dict) else None,
                     "tool_use_id": d.get("tool_use_id")}, session)
    working = {a["agent_id"] for a in roster.get("agents", {}).values() if a.get("state") == "active" and a.get("agent_id")}
    measure(rt, session, working)
    return 0


def on_agent_pre(rt, d, session):
    ti = d.get("tool_input") or {}
    wf = rt.active(session=session)
    if not wf or not ti.get("name"):
        return 0          # ordinary helper subagents are not workflow workers
    if wf["status"] == "PAUSED":
        return block("this workflow is paused, so no new worker starts. Run `/orc resume` first.")
    if memory_pressure() >= 4:
        rt.append_event({"type": "resource", "kind": "memory-pressure-critical", "deferred": ti.get("name")}, session)
        return block("macOS reports critical memory pressure, so no new worker starts now. Close something "
                     "heavy or wait, then try again.")
    lim = rt.config["limits"]
    stale = lim.get("active_stale_minutes", 30) * 60
    verdict = {}

    def reserve(r):
        # Several spawns in one message all reach this hook before any of them has started, so a slot is
        # reserved here, under the lock, and released when the spawn is recorded (or after two minutes).
        now = T.now()
        pending = {k: v for k, v in (r.get("pending") or {}).items() if now - v.get("ts", 0) < 120}
        busy = [a["name"] for a in r.get("agents", {}).values()
                if a.get("name") and a.get("state") == "active" and now - a.get("last", 0) < stale]
        busy += [v["name"] + " (starting)" for v in pending.values()]
        # 0 means no limit. The total counts every active worker; the per-role limit counts clones of one role
        # (be-developer-1, be-developer-2, ...), so five backend clones and five frontend clones can run at once.
        total = lim.get("max_active_workers", 0)
        role = rt.sender_role(ti["name"])
        per_role = (lim.get("max_active_per_role") or {}).get(role, 0)
        same = [n for n in busy if rt.sender_role(n.replace(" (starting)", "")) == role]
        if total and len(busy) >= total:
            verdict["busy"], verdict["limit"] = busy, f"{total} active workers in all"
        elif per_role and len(same) >= per_role:
            verdict["busy"], verdict["limit"] = same, f"{per_role} active {role} workers"
        else:
            pending[d.get("tool_use_id") or f"spawn-{now}"] = {"name": ti["name"], "ts": now}
        r["pending"] = pending
    rt.update_roster(session, reserve)
    if "busy" in verdict:
        return block(f"worker limit: {len(verdict['busy'])} workers are active ({', '.join(verdict['busy'])}); the "
                     f"limit is {verdict['limit']} (.tidi/config.json). Wait until one is idle, then spawn.")
    return 0


def on_agent_post(rt, d, session):
    ti, resp = d.get("tool_input") or {}, d.get("tool_response") or {}
    if not isinstance(resp, dict):
        return 0
    aid = resp.get("agentId") or resp.get("agent_id")
    if not aid:
        return 0
    rec = {"agent_id": aid, "name": ti.get("name") or "", "agent_type": ti.get("subagent_type") or "general-purpose",
           "model_requested": ti.get("model") or "", "model_actual": resp.get("resolvedModel") or "",
           "kind": "teammate" if resp.get("status") == "teammate_spawned" else "subagent",
           "team": resp.get("team_name") or "", "state": "active", "spawned": T.now(), "last": T.now()}

    def add(r):
        r["agents"][aid] = {**r["agents"].get(aid, {}), **rec}
        (r.get("pending") or {}).pop(d.get("tool_use_id"), None)
        r["pid"] = os.environ.get("CLAUDE_PID") or r.get("pid")     # lets the dashboard measure this session's memory
    rt.update_roster(session, add)
    measure(rt, session, {aid})
    wf = rt.active()
    if wf and rec["name"] and not wf.get("sessions"):
        wf["sessions"] = [session]          # a workflow started outside a session belongs to the first one that staffs it
        rt.save(wf)
    rt.append_event({"type": "agent_spawned", **{k: rec[k] for k in
                     ("agent_id", "name", "agent_type", "model_requested", "model_actual", "kind", "team")}}, session)
    return 0


def on_agent_state(rt, d, session, state):
    aid = d.get("agent_id")
    if not aid:
        return 0
    known = aid in rt.roster(session).get("agents", {})
    if not known:
        return 0          # an unnamed helper we never registered; nothing to show
    rt.update_roster(session, lambda r: r["agents"][aid].update(state=state, last=T.now()))
    name = rt.roster(session)["agents"][aid].get("name") or d.get("agent_type") or aid
    rt.append_event({"type": "agent_state", "agent_id": aid, "name": name, "state": state,
                     "via": d.get("hook_event_name")}, session)
    measure(rt, session, {aid})
    return 0


def main():
    raw = sys.stdin.read()
    try:
        d = json.loads(raw)
    except ValueError:
        return 0
    event, tool = d.get("hook_event_name"), d.get("tool_name")
    guard = event == "PreToolUse" and tool in ("SendMessage", "Agent")
    try:
        rt = T.Runtime(T.find_root(d.get("cwd")))
        rt.ensure_identity()
        session = d.get("session_id") or "none"
        if event == "PreToolUse" and tool == "SendMessage":
            return on_send_pre(rt, d, session)
        if event == "PostToolUse" and tool == "SendMessage":
            return on_send_post(rt, d, session)
        if event == "PreToolUse" and tool == "Agent":
            return on_agent_pre(rt, d, session)
        if event == "PostToolUse" and tool == "Agent":
            return on_agent_post(rt, d, session)
        if event == "SubagentStart":
            return on_agent_state(rt, d, session, "active")
        if event in ("SubagentStop", "TeammateIdle"):
            return on_agent_state(rt, d, session, "idle")
        return 0
    except Exception as e:  # noqa: BLE001 - a recorder must never break the session; a guard fails closed
        if guard and tool == "SendMessage":
            return block(f"the project identity could not be verified ({e}), so the message was not sent.")
        print(f"tidi hook: {e}", file=sys.stderr)
        return 0


if __name__ == "__main__":
    sys.exit(main())
