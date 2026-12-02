#!/usr/bin/env python3
"""Tidi Kit, project-local state (standard library only, no AI).

Everything here belongs to ONE project: its identity, its single active workflow, its gates and its
event log, all under <project>/.tidi/runtime/ (generated, never committed, never copied).
It is a ledger and a set of checks. It does not deliver messages: agents talk through Claude Code's
own SendMessage; the hook (hook.py) only watches, records and refuses out-of-team recipients.

Usage: python3 .tidi/scripts/tidi_local.py <command> ...   (see `--help`)
"""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid

SCHEMA = 1
PASSING = {"APPROVED", "PASSED", "VERIFIED"}
STATUSES = PASSING | {"PENDING", "RUNNING", "CHANGES_REQUIRED", "FAILED", "BLOCKED", "STALE", "CANCELLED"}
MSG_TYPES = {"PLAN_READY", "CHANGES_REQUIRED", "PLAN_APPROVED", "TASK_ASSIGNED", "CLARIFICATION_REQUIRED",
             "CLARIFICATION_RESPONSE", "IMPLEMENTATION_READY", "BUG_REPORTED", "ACK", "FIX_COMPLETED",
             "REVIEW_APPROVED", "BLOCKED", "AUDIT_FAILED", "AUDIT_PASSED", "HANDOFF"}
# What each gate's approval is tied to. If that content changes, the approval is stale.
GATE_BINDING = {"risk": ("plan",), "plan": ("plan",), "user_plan": ("plan",), "tests": ("code",),
                "review": ("code",), "audit": ("plan", "code"), "docs": ("docs",), "user_release": ("code",)}
# Gates that need an observed message from an independent role (never the author of the work).
GATE_WITNESS = {"plan": ("ba", "PLAN_APPROVED", ("po",), ("PLAN_READY",)),
                "review": ("reviewer", "REVIEW_APPROVED", ("developer", "be-developer", "fe-developer"),
               ("IMPLEMENTATION_READY", "FIX_COMPLETED"))}
SCRIPT_ONLY_GATES = {"tests": "run-tests", "audit": "codex_audit.py"}
SECRET_RE = re.compile(
    r"(-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(-----END [A-Z ]*PRIVATE KEY-----|$)"
    r"|\b(?:sk|pk|rk)[-_][A-Za-z0-9_-]{16,}|\bgh[pousr]_[A-Za-z0-9]{20,}|\bxox[abprs]-[A-Za-z0-9-]{10,}"
    r"|\bAKIA[0-9A-Z]{16}\b|\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}"
    r"|(?i:password|passwd|secret|token|api[_-]?key|authorization)\s*[:=]\s*\S+)")


class TidiError(Exception):
    """A refusal the caller should see as-is (exit code 1)."""


def now():
    return time.time()


def redact(text, limit=None):
    text = SECRET_RE.sub("[REDACTED]", text or "")
    return text if limit is None or len(text) <= limit else text[:limit] + "…"


def _git(cwd, *args):
    try:
        r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def _has_kit(path):
    return os.path.isfile(os.path.join(path, ".tidi", "config.json"))


def find_root(start=None, env=None):
    """The canonical root of the project that owns `start`, or TidiError. Never guesses.

    Order: the directory Claude Code names; the nearest parent holding .tidi/config.json; for a linked
    git worktree, the main working tree. A git repository nested inside a kit project without its own
    kit is refused, because its identity would be ambiguous.
    """
    env = os.environ if env is None else env
    start = os.path.realpath(start or os.getcwd())
    named = env.get("CLAUDE_PROJECT_DIR")
    if named and _has_kit(os.path.realpath(named)):
        return os.path.realpath(named)
    top = _git(start, "rev-parse", "--show-toplevel")
    common = _git(start, "rev-parse", "--path-format=absolute", "--git-common-dir")
    cur = start
    while True:
        if _has_kit(cur):
            if top and os.path.realpath(top) != cur and os.path.realpath(top).startswith(cur + os.sep):
                kit_common = _git(cur, "rev-parse", "--path-format=absolute", "--git-common-dir")
                if not (common and kit_common and os.path.realpath(common) == os.path.realpath(kit_common)):
                    raise TidiError(f"identity: {top} is a separate repository inside {cur} and has no kit of its own")
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    if common:
        main = os.path.dirname(os.path.realpath(common))
        if _has_kit(main):
            return main
    raise TidiError(f"identity: no Tidi Kit found for {start} (expected .tidi/config.json in the project root)")


class Runtime:
    def __init__(self, root):
        self.root = os.path.realpath(root)
        self.dir = os.path.join(self.root, ".tidi", "runtime")
        self.events_path = os.path.join(self.dir, "events.jsonl")
        with open(os.path.join(self.root, ".tidi", "config.json")) as f:
            self.config = json.load(f)
        self._ident = None

    # ---- files -------------------------------------------------------------------------------
    @contextlib.contextmanager
    def lock(self):
        os.makedirs(self.dir, mode=0o700, exist_ok=True)
        with open(os.path.join(self.dir, ".lock"), "a") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lk, fcntl.LOCK_UN)

    def _read(self, *parts, default=None):
        try:
            with open(os.path.join(self.dir, *parts)) as f:
                return json.load(f)
        except (OSError, ValueError):
            return default

    def _write(self, data, *parts):
        path = os.path.join(self.dir, *parts)
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        tmp = f"{path}.{os.getpid()}.tmp"
        with open(tmp, "w") as f:
            json.dump(data, f, indent=1)
        os.replace(tmp, path)

    # ---- identity ----------------------------------------------------------------------------
    def ensure_identity(self, fresh=False):
        if self._ident and not fresh:
            return self._ident
        with self.lock():
            ident = self._read("identity.json")
            if ident and ident.get("root") != self.root:
                if not fresh:
                    raise TidiError(
                        f"identity: this runtime was created for {ident.get('root')}, not {self.root}. "
                        "It was copied or moved. Run `python3 .tidi/scripts/tidi_local.py init --fresh` "
                        "to archive it and start a clean identity.")
                ident = None
            if fresh and os.path.isdir(self.dir) and os.path.exists(os.path.join(self.dir, "identity.json")):
                archive = os.path.join(self.root, ".tidi", "runtime-archive", time.strftime("%Y%m%d-%H%M%S"))
                os.makedirs(os.path.dirname(archive), exist_ok=True)
                for name in os.listdir(self.dir):
                    if name != ".lock":
                        os.makedirs(archive, exist_ok=True)
                        shutil.move(os.path.join(self.dir, name), os.path.join(archive, name))
                ident = None
            if not ident:
                ident = {"schema": SCHEMA, "project_id": uuid.uuid4().hex, "root": self.root,
                         "name": os.path.basename(self.root), "created": now(), "kit_version": self.kit_version()}
                self._write(ident, "identity.json")
        self._ident = ident
        return ident

    def kit_version(self):
        try:
            with open(os.path.join(self.root, ".tidi", "KIT_VERSION")) as f:
                return f.read().split()[0]
        except (OSError, IndexError):
            return "unknown"

    # ---- events ------------------------------------------------------------------------------
    def append_event(self, event, session=None):
        ident = self.ensure_identity()
        wf = self.active(session=session)
        rec = {"v": SCHEMA, "id": uuid.uuid4().hex[:12], "ts": round(now(), 3), "project_id": ident["project_id"],
               "wf": wf["id"] if wf else None, "session": session}
        rec.update(event)
        line = json.dumps(rec, ensure_ascii=False) + "\n"
        with self.lock():
            limit = self.config.get("events", {}).get("max_bytes", 5_000_000)
            try:
                if os.path.getsize(self.events_path) + len(line) > limit:
                    os.replace(self.events_path, self.events_path + ".1")
            except OSError:
                pass
            fd = os.open(self.events_path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            try:
                os.write(fd, line.encode())
            finally:
                os.close(fd)
        return rec

    def read_events(self, wf=None, types=None):
        out = []
        for path in (self.events_path + ".1", self.events_path):
            try:
                with open(path, errors="replace") as f:
                    for line in f:
                        try:
                            e = json.loads(line)
                        except ValueError:
                            continue
                        if isinstance(e, dict) and (wf is None or e.get("wf") == wf) \
                                and (types is None or e.get("type") in types):
                            out.append(e)
            except OSError:
                continue
        return out

    # ---- sessions and roster -----------------------------------------------------------------
    def roster(self, session):
        return self._read("sessions", f"{_safe(session)}.json", default={"agents": {}})

    def update_roster(self, session, fn):
        with self.lock():
            r = self._read("sessions", f"{_safe(session)}.json", default={"agents": {}})
            fn(r)
            self._write(r, "sessions", f"{_safe(session)}.json")
        return r

    # ---- workflow ----------------------------------------------------------------------------
    def active(self, session=None, any_status=False):
        """The project's current workflow. With `session`, only if that session belongs to it."""
        wf_id = self._read("active.json", default={}).get("id")
        wf = self._read("workflows", wf_id, "state.json") if wf_id else None
        if not wf or (not any_status and wf["status"] not in ("RUNNING", "PAUSED")):
            return None
        if session and wf.get("sessions") and session not in wf["sessions"]:
            return None
        return wf

    def save(self, wf):
        wf["updated"] = now()
        self._write(wf, "workflows", wf["id"], "state.json")

    def require(self):
        wf = self.active()
        if not wf:
            raise TidiError("no workflow is active in this project")
        return wf

    def start(self, level, task, reason="", plan_dir="", roster=(), session=None, request_file=""):
        self.ensure_identity()
        if request_file:
            full = os.path.realpath(os.path.join(self.root, request_file))
            if not full.startswith(os.path.realpath(self.root) + os.sep):
                raise TidiError(f"request file {request_file} is outside this project")
            if not os.path.isfile(full):
                raise TidiError(f"request file {request_file} does not exist")
            request_file = os.path.relpath(full, os.path.realpath(self.root))
        if str(level) not in self.config["levels"]:
            raise TidiError(f"unknown level {level}")
        if self.active():
            cur = self.active()
            raise TidiError(f"workflow {cur['id']} is {cur['status']} in this project; finish it or run "
                            "`wf stop` first (one active workflow per project)")
        wf = {"schema": SCHEMA, "id": time.strftime("wf-%y%m%d-%H%M%S-") + uuid.uuid4().hex[:4],
              "project_id": self._ident["project_id"], "task": redact(task, 2000), "level": int(level),
              "level_reason": reason, "status": "RUNNING", "phase": "start", "plan_dir": plan_dir,
              "request_file": request_file,
              "roster": list(roster), "sessions": [session] if session else [], "created": now(),
              "base_rev": _git(self.root, "rev-parse", "HEAD") or "",
              "gates": {}, "rounds": {}}
        self.save(wf)
        self._write({"id": wf["id"]}, "active.json")
        self.append_event({"type": "wf", "action": "start", "level": wf["level"], "reason": reason,
                           "task": wf["task"][:300]}, session)
        return wf

    # ---- hashes ------------------------------------------------------------------------------
    def _hash_files(self, paths, plan=False):
        h = hashlib.sha256()
        for rel in sorted(paths):
            full = os.path.join(self.root, rel)
            if os.path.islink(full) or not os.path.isfile(full):
                continue
            h.update(rel.encode() + b"\0")
            with open(full, "rb") as f:
                data = f.read()
            if plan:        # the user's approval marker is written after the BA approves; it is not a plan change
                data = b"\n".join(l for l in data.split(b"\n") if not l.startswith(b"**Status:**"))
            h.update(data)
        return h.hexdigest()[:16]

    def _tracked(self):
        out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=self.root,
                             capture_output=True, text=True)
        if out.returncode == 0:
            return [p for p in out.stdout.split("\0") if p]
        files = []
        for base, dirs, names in os.walk(self.root):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "__pycache__")]
            files += [os.path.relpath(os.path.join(base, n), self.root) for n in names]
        return files

    def bound_files(self, wf):
        skip = (".tidi/", ".claude/", "plans/")
        files = [p for p in self._tracked() if not p.startswith(skip)]
        is_doc = lambda p: p.endswith(".md") or p.startswith("docs/")  # noqa: E731
        plan = []
        pd = wf.get("plan_dir") or ""
        if pd and os.path.isdir(os.path.join(self.root, pd)):
            plan = [os.path.join(pd, n) for n in os.listdir(os.path.join(self.root, pd)) if n.endswith(".md")]
        return {"plan": plan, "code": [p for p in files if not is_doc(p)], "docs": [p for p in files if is_doc(p)]}

    def hashes(self, wf):
        f = self.bound_files(wf)
        return {"plan": self._hash_files(f["plan"], plan=True) if f["plan"] else "none",
                "code": self._hash_files(f["code"]), "docs": self._hash_files(f["docs"])}

    def _changed_after(self, wf, kinds, ts):
        """Bound files modified after `ts` (an approval cannot cover a version written after it)."""
        late = []
        for kind in kinds:
            for rel in self.bound_files(wf)[kind]:
                try:
                    if os.stat(os.path.join(self.root, rel)).st_mtime > ts:
                        late.append(rel)
                except OSError:
                    pass
        return sorted(late)

    # ---- gates -------------------------------------------------------------------------------
    def sender_role(self, name):
        return re.sub(r"[-_ ]?\d+$", "", (name or "").lower())

    def _witness(self, wf, gate):
        role, token, author_roles, handoffs = GATE_WITNESS[gate]
        approval = handoff = None
        for e in self.read_events(wf=wf["id"], types={"message"}):
            if e.get("state") != "sent":
                continue
            sender = self.sender_role(e.get("from"))
            if e.get("msg_type") == token and sender == role and e.get("to") in ("main", "team-lead"):
                approval = e
            elif e.get("msg_type") in handoffs and sender in author_roles:
                handoff = e
        if not approval:
            raise TidiError(f"gate {gate}: no {token} message from '{role}' to the lead has been observed in this "
                            f"workflow. Only '{role}' can approve; the author of the work cannot.")
        if handoff and handoff["ts"] > approval["ts"]:
            raise TidiError(f"gate {gate}: a newer {handoff['msg_type']} from '{handoff['from']}' came after the "
                            f"last {token}; '{role}' has to review that version first.")
        return approval

    def set_gate(self, name, status, by="lead", evidence="", internal=False):
        wf = self.require()
        if status not in STATUSES:
            raise TidiError(f"unknown status {status}; use one of {sorted(STATUSES)}")
        if name in SCRIPT_ONLY_GATES and not internal:
            raise TidiError(f"gate {name} is set only by {SCRIPT_ONLY_GATES[name]}, which runs the check itself")
        if status in PASSING and name in GATE_WITNESS:
            seen = self._witness(wf, name)
            late = self._changed_after(wf, GATE_BINDING[name], seen["ts"])
            if late:
                raise TidiError(f"gate {name}: {', '.join(late[:5])} changed after '{seen['from']}' sent "
                                f"{seen.get('msg_type')}. That approval does not cover this version; "
                                f"'{self.sender_role(seen['from'])}' has to approve it again.")
            by, evidence = seen["from"], evidence or f"observed message {seen['id']}: {seen.get('ref', '')}"
        if status in PASSING and name == "user_plan" and wf["gates"].get("plan", {}).get("status") != "APPROVED":
            raise TidiError("gate user_plan: the BA has not approved this plan yet (gate plan)")
        h = self.hashes(wf)
        wf["gates"][name] = {"status": status, "by": by, "evidence": redact(evidence, 600), "ts": now(),
                             "bound": {k: h[k] for k in GATE_BINDING.get(name, ())}}
        self.save(wf)
        self.append_event({"type": "gate", "gate": name, "status": status, "by": by,
                           "evidence": redact(evidence, 300)})
        return wf["gates"][name]

    def check_gates(self):
        """Mark stale approvals, then say whether every gate this level requires is passing."""
        wf = self.require()
        h = self.hashes(wf)
        rows, ok = [], True
        for name in self.config["levels"][str(wf["level"])]["gates"]:
            g = wf["gates"].get(name)
            if g and g["status"] in PASSING and any(h[k] != v for k, v in g.get("bound", {}).items()):
                g.update(status="STALE", evidence="content changed after approval: " + g.get("evidence", ""))
                self.append_event({"type": "gate", "gate": name, "status": "STALE", "by": "tidi",
                                   "evidence": "content changed after approval"})
            status = g["status"] if g else "PENDING"
            ok = ok and status in PASSING
            rows.append((name, status, g.get("by", "") if g else "", g.get("evidence", "") if g else ""))
        self.save(wf)
        return ok, rows

    def bump_round(self, stage):
        wf = self.require()
        limit = self.config["limits"].get("audit_rounds" if stage == "audit" else "review_rounds", 3)
        n = wf["rounds"].get(stage, 0)
        if n >= limit:
            self.append_event({"type": "round", "stage": stage, "n": n, "limit": limit, "exhausted": True})
            return n, limit, False
        wf["rounds"][stage] = n + 1
        self.save(wf)
        self.append_event({"type": "round", "stage": stage, "n": n + 1, "limit": limit})
        return n + 1, limit, True


def _safe(name):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", str(name or "none"))[:80]


# ---- rendering (plain text; the laptop dashboard has its own renderer) ---------------------------
def _clock(ts):
    return time.strftime("%H:%M", time.localtime(ts))


def _age(ts):
    m = int((now() - ts) // 60)
    return f"{m}m" if m < 120 else f"{m // 60}h"


def render_status(rt, wf):
    ident = rt.ensure_identity()
    if not wf:
        return f"TIDI | {ident['name']} | no workflow is active\n"
    lv = rt.config["levels"][str(wf["level"])]
    out = [f"TIDI | {ident['name']} | {wf['id']} | Level {wf['level']} {lv['name']} | phase: {wf['phase']} | "
           f"{wf['status']} | {_age(wf['created'])}", f"Task: {wf['task'][:160]}"]
    if wf.get("request_file"):
        out.append(f"Request file: {wf['request_file']}")
    agents = {}
    for s in wf.get("sessions", []):
        agents.update({k: a for k, a in rt.roster(s).get("agents", {}).items()
                       if a.get("spawned", 0) >= wf["created"] - 1})       # not the ones of an earlier workflow
    if agents:
        out.append("AGENTS (real, spawned for this workflow)")
        for a in sorted(agents.values(), key=lambda a: a.get("spawned", 0)):
            model = a.get("model_actual") or "unknown"
            out.append(f"  {a.get('name') or '-':<12} {a.get('agent_type', '?'):<20} {model:<22} "
                       f"{a.get('state', '?'):<8} last {_clock(a.get('last', a.get('spawned', 0)))}")
    else:
        planned = ", ".join(lv["roles"]) or "none (lead only)"
        out.append(f"AGENTS none spawned yet. Planned roles for this level: {planned}")
    gates = []
    for name in lv["gates"]:
        g = wf["gates"].get(name)
        gates.append(f"{name} {g['status'] if g else 'PENDING'}")
    out.append("GATES  " + " | ".join(gates))
    if wf["rounds"]:
        lim = rt.config["limits"]
        out.append("ROUNDS " + " | ".join(
            f"{k} {v}/{lim.get('audit_rounds' if k == 'audit' else 'review_rounds', 3)}"
            for k, v in wf["rounds"].items()))
    return "\n".join(out) + "\n"


def render_statusline(rt, wf):
    """project | phase | active workers | models really running | open findings. Only what the ledger holds."""
    name = os.path.basename(rt.root)
    if not wf or wf["status"] in ("DONE", "STOPPED"):
        return f"{name} | no workflow"
    agents = [a for s in wf.get("sessions", []) for a in rt.roster(s).get("agents", {}).values()
              if a.get("spawned", 0) >= wf["created"] - 1]
    active = [a for a in agents if a.get("state") == "active"]
    models = sorted({(a.get("model_actual") or "unknown").replace("claude-", "") for a in active}) or ["-"]
    bad = [f"{g} {v['status']}" for g, v in wf["gates"].items() if v["status"] in ("CHANGES_REQUIRED", "FAILED", "BLOCKED", "STALE")]
    return (f"{name} | L{wf['level']} {wf['phase']}{' PAUSED' if wf['status'] == 'PAUSED' else ''} | {len(active)} active | "
            f"{', '.join(models)} | {', '.join(bad) if bad else 'no open findings'}")


def render_messages(rt, wf, n=30):
    evs = rt.read_events(wf=wf["id"] if wf else None, types={"message", "violation"})
    sent_ids = {e.get("tool_use_id") for e in evs if e.get("state") == "sent"}
    rows = []
    for e in evs:
        if e["type"] == "violation":
            rows.append(f"{_clock(e['ts'])} BLOCKED    {e.get('from', '?')} -> {e.get('to', '?')}  ({e.get('kind')})")
        elif e.get("state") == "sent" or e.get("tool_use_id") not in sent_ids:
            state = "sent" if e.get("state") == "sent" else e.get("state", "?")
            rows.append(f"{_clock(e['ts'])} {state:<10} {e.get('from', '?')} -> {e.get('to', '?')}  "
                        f"{(e.get('ref') or '')[:110]}")
    if not rows:
        return "No agent messages recorded" + (" for this workflow.\n" if wf else " in this project.\n")
    note = "States: attempted = tool called; sent = Claude Code accepted it. Delivery to the reader is not observable.\n"
    return "\n".join(rows[-n:]) + "\n" + note


# ---- command line ----------------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(prog="tidi_local.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init", help="create this project's identity"); p.add_argument("--fresh", action="store_true")
    sub.add_parser("id", help="print the project identity")
    p = sub.add_parser("policy", help="roles, models and gates for a level"); p.add_argument("--level", type=int)
    p = sub.add_parser("wf", help="workflow ledger")
    p.add_argument("action", choices=["start", "set", "pause", "resume", "stop", "done", "show"])
    p.add_argument("--level", type=int); p.add_argument("--task", default=""); p.add_argument("--reason", default="")
    p.add_argument("--request-file", default="", help="wf start: a file in this project that holds the full request")
    p.add_argument("--plan-dir"); p.add_argument("--phase"); p.add_argument("--roster")
    p = sub.add_parser("round", help="count a correction round; exit 3 at the limit"); p.add_argument("stage")
    p = sub.add_parser("gate", help="set or check quality gates")
    p.add_argument("action", choices=["set", "check"]); p.add_argument("name", nargs="?"); p.add_argument("status", nargs="?")
    p.add_argument("--by", default="lead"); p.add_argument("--evidence", default="")
    p = sub.add_parser("run-tests", help="run a test command and record the real result as the tests gate")
    p.add_argument("command", nargs=argparse.REMAINDER)
    p = sub.add_parser("escalate", help="record a model escalation and print the model to use")
    p.add_argument("--role", required=True); p.add_argument("--reason", required=True)
    p = sub.add_parser("status"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("messages"); p.add_argument("-n", type=int, default=30)
    sub.add_parser("statusline", help="one line for Claude Code's status line (opt-in, see docs/orc-guide.md)")
    a = ap.parse_args(argv)
    session = os.environ.get("CLAUDE_CODE_SESSION_ID")
    try:
        rt = Runtime(find_root())
        if a.cmd == "init":
            print(json.dumps(rt.ensure_identity(fresh=a.fresh), indent=1))
        elif a.cmd == "id":
            print(json.dumps(rt.ensure_identity(), indent=1))
        elif a.cmd == "policy":
            return cmd_policy(rt, a.level)
        elif a.cmd == "wf":
            return cmd_wf(rt, a, session)
        elif a.cmd == "round":
            n, limit, ok = rt.bump_round(a.stage)
            print(f"{a.stage} round {n}/{limit}" if ok else
                  f"{a.stage}: round limit {limit} reached. Stop the loop and report the open findings to the user.")
            return 0 if ok else 3
        elif a.cmd == "gate":
            return cmd_gate(rt, a)
        elif a.cmd == "run-tests":
            return cmd_run_tests(rt, a.command)
        elif a.cmd == "escalate":
            role = rt.config["roles"].get(a.role) or {}
            model = role.get("escalate_model")
            if not model:
                raise TidiError(f"role {a.role} has no escalate_model in .tidi/config.json")
            rt.append_event({"type": "escalation", "role": a.role, "model": model, "reason": redact(a.reason, 300)}, session)
            print(model)
        elif a.cmd == "status":
            rt.ensure_identity()
            wf = rt.active(any_status=True)
            print(json.dumps(wf, indent=1) if a.json else render_status(rt, wf), end="")
        elif a.cmd == "messages":
            rt.ensure_identity()
            print(render_messages(rt, rt.active(any_status=True), a.n), end="")
        elif a.cmd == "statusline":
            print(render_statusline(rt, rt.active(any_status=True)))
        return 0
    except TidiError as e:
        print(f"tidi: {e}", file=sys.stderr)
        return 1


def cmd_policy(rt, level):
    levels = rt.config["levels"]
    for key in ([str(level)] if level is not None else sorted(levels)):
        if key not in levels:
            raise TidiError(f"unknown level {key}")
        lv = levels[key]
        print(f"Level {key} {lv['name']}: {lv['summary']}")
        print(f"  team: {'native Agent Team' if lv['team'] else 'no team'} | gates: {', '.join(lv['gates'])}")
        for role in lv["roles"]:
            r = rt.config["roles"][role]
            model = r.get("escalate_model") if role in lv.get("escalate", []) else r.get("model")
            target = r.get("agent") or r.get("adapter")
            print(f"  {role:<13} -> {target:<28} model: {model or 'Codex default (not set here)'}")
    lim = rt.config["limits"]
    print(f"Limits: {lim['max_active_workers']} active workers, {lim['review_rounds']} correction rounds per review "
          f"stage, {lim['audit_rounds']} audit rounds.")
    return 0


def cmd_wf(rt, a, session):
    if a.action == "start":
        if a.level is None or not a.task:
            raise TidiError("wf start needs --level and --task")
        wf = rt.start(a.level, a.task, a.reason, a.plan_dir or "", _csv(a.roster), session, a.request_file or "")
        print(f"started {wf['id']} (level {wf['level']})")
        return 0
    if a.action == "show":
        print(json.dumps(rt.active(any_status=True) or {}, indent=1))
        return 0
    wf = rt.require()
    if a.action == "set":
        if a.level is not None and a.level != wf["level"]:
            if str(a.level) not in rt.config["levels"]:
                raise TidiError(f"unknown level {a.level}")
            rt.append_event({"type": "wf", "action": "reclassify", "from": wf["level"], "to": a.level,
                             "reason": a.reason}, session)
            wf["level"], wf["level_reason"] = a.level, a.reason
        if a.phase:
            wf["phase"] = a.phase
            rt.append_event({"type": "wf", "action": "phase", "phase": a.phase}, session)
        if a.plan_dir:
            wf["plan_dir"] = a.plan_dir
        if a.roster:
            wf["roster"] = _csv(a.roster)
    else:
        if a.action == "resume" and wf["status"] != "PAUSED":
            raise TidiError(f"workflow is {wf['status']}, not PAUSED")
        wf["status"] = {"pause": "PAUSED", "resume": "RUNNING", "stop": "STOPPED", "done": "DONE"}[a.action]
        if a.action == "done":
            ok, rows = rt.check_gates()
            wf = rt.require()
            if not ok:
                raise TidiError("cannot finish: required gates are not passing: "
                                + ", ".join(f"{n} {s}" for n, s, _, _ in rows if s not in PASSING))
            wf["status"] = "DONE"
        rt.append_event({"type": "wf", "action": a.action}, session)
    if session and session not in wf["sessions"]:
        wf["sessions"].append(session)
    rt.save(wf)
    print(f"{wf['id']}: {wf['status']}, level {wf['level']}, phase {wf['phase']}")
    if a.action == "resume":
        print("Teammates from an earlier session are gone. Spawn fresh ones and point them at the plan folder "
              "and reports; the gates and rounds below are the checkpoint.")
        print(render_status(rt, wf), end="")
    return 0


def cmd_gate(rt, a):
    if a.action == "set":
        if not a.name or not a.status:
            raise TidiError("gate set needs <name> <STATUS>")
        g = rt.set_gate(a.name, a.status.upper(), a.by, a.evidence)
        print(f"gate {a.name}: {g['status']} by {g['by']}")
        return 0
    ok, rows = rt.check_gates()
    for name, status, by, evidence in rows:
        print(f"{name:<13} {status:<17} {by:<10} {evidence[:90]}")
    print("All required gates pass." if ok else "Not ready: every gate above must be APPROVED, PASSED or VERIFIED.")
    return 0 if ok else 1


def cmd_run_tests(rt, command):
    command = command[1:] if command[:1] == ["--"] else command
    if not command:
        raise TidiError("run-tests needs a command after --")
    rt.require()
    started = now()
    try:
        r = subprocess.run(command, cwd=rt.root, capture_output=True, text=True, timeout=1800)
        code, output = r.returncode, (r.stdout + r.stderr)
    except subprocess.TimeoutExpired:
        code, output = 124, "timed out after 1800s"
    except OSError as e:
        code, output = 127, str(e)
    tail = "\n".join(output.strip().splitlines()[-15:])
    evidence = f"$ {' '.join(command)} -> exit {code} in {now() - started:.1f}s | " + tail.replace("\n", " / ")
    rt.set_gate("tests", "PASSED" if code == 0 else "FAILED", by="tidi", evidence=evidence, internal=True)
    print(tail)
    print(f"tests gate: {'PASSED' if code == 0 else 'FAILED'} (exit {code})")
    return 0 if code == 0 else 1


def _csv(value):
    return [x.strip() for x in (value or "").split(",") if x.strip()]


if __name__ == "__main__":
    sys.exit(main())
