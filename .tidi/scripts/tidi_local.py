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
# ACCEPTED is only ever written by `tidi audit accept`: the user took the open audit findings as known gaps.
PASSING = {"APPROVED", "PASSED", "VERIFIED", "ACCEPTED"}
STATUSES = PASSING | {"PENDING", "RUNNING", "CHANGES_REQUIRED", "FAILED", "BLOCKED", "STALE", "CANCELLED"}
MSG_TYPES = {"PLAN_READY", "CHANGES_REQUIRED", "PLAN_APPROVED", "TASK_ASSIGNED", "CLARIFICATION_REQUIRED",
             "CLARIFICATION_RESPONSE", "IMPLEMENTATION_READY", "BUG_REPORTED", "ACK", "FIX_COMPLETED",
             "REVIEW_APPROVED", "BLOCKED", "AUDIT_FAILED", "AUDIT_PASSED", "HANDOFF"}
# What each gate's approval is tied to. If that content changes, the approval is stale.
# "plan" is every plan file (the BA approves exactly that text); "reqs" is only the requirement and
# acceptance-criterion lines of design.md, so rewording a file list or a test name does not undo the user's
# approval of WHAT is built. Without a design.md that has R-n / AC-n.m lines, "reqs" is the whole plan.
GATE_BINDING = {"risk": ("plan",), "plan": ("plan",), "user_plan": ("reqs",), "tests": ("code",),
                "review": ("code",), "audit": ("reqs", "code"), "docs": ("docs",), "user_release": ("code",)}
REQ_LINE = re.compile(r"^[\s>*|#\-]*(R-\d+|AC-\d+\.\d+)\b")
TREE_RE = re.compile(r"\btree[:=\s]+([0-9a-f]{16})\b", re.I)
SNAPSHOT_SKIP = (".tidi/", ".claude/")
SNAPSHOT_MAX_BYTES, SNAPSHOT_MAX_FILES = 2_000_000, 20000
SECRET_FILE_RE = re.compile(r"(^|/)(\.env(\..*)?|\.dev\.vars|\.npmrc|\.netrc|credentials(\.json)?|id_(rsa|ed25519|ecdsa)[^/]*"
                            r"|[^/]*\.(pem|key|p12|pfx))$", re.I)
# Audit findings: only these kinds can fail an audit. The rest are written down but never block.
AUDIT_KINDS = ("behaviour", "security", "test-depth", "plan-wording", "design-level")
BLOCKING_KINDS = ("behaviour", "security")     # test-depth, plan-wording and design-level are never blocking
DECISION_KINDS = ("design-level",)             # listed for the user to decide (fix, accept or ask), not sent to a developer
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
        # A content snapshot of the project as it is NOW. A project with no commit has nothing for `git diff` to
        # compare against, and uncommitted work that existed before the workflow is not part of its change.
        self._write(self.snapshot_files(), "workflows", wf["id"], "base-files.json")
        self.append_event({"type": "wf", "action": "start", "level": wf["level"], "reason": reason,
                           "task": wf["task"][:300], "base_rev": wf["base_rev"][:12]}, session)
        return wf

    # ---- snapshots -----------------------------------------------------------------------------
    def snapshot_files(self):
        """{relative path: short content hash} of the project's own files (not .tidi or .claude)."""
        out = {}
        for rel in sorted(self._tracked()):
            if rel.startswith(SNAPSHOT_SKIP):
                continue
            full = os.path.join(self.root, rel)
            if os.path.islink(full) or not os.path.isfile(full):
                continue
            if len(out) >= SNAPSHOT_MAX_FILES:
                out["…truncated"] = str(SNAPSHOT_MAX_FILES)
                break
            try:
                size = os.path.getsize(full)
                if size > SNAPSHOT_MAX_BYTES:
                    out[rel] = f"big:{size}:{int(os.stat(full).st_mtime)}"     # too big to read; size and mtime stand in
                    continue
                with open(full, "rb") as f:
                    out[rel] = hashlib.sha256(f.read()).hexdigest()[:12]
            except OSError:
                continue
        return out

    @staticmethod
    def diff_files(old, new):
        """(added, modified, deleted) path lists between two snapshots."""
        old, new = old or {}, new or {}
        return (sorted(set(new) - set(old)), sorted(p for p in new if p in old and old[p] != new[p]),
                sorted(set(old) - set(new)))

    # ---- hashes ------------------------------------------------------------------------------
    def _hash_files(self, paths, plan=False):
        h = hashlib.sha256()
        for rel in sorted(paths):
            full = os.path.join(self.root, rel)
            if os.path.islink(full) or not os.path.isfile(full):
                continue
            h.update(os.fsencode(rel) + b"\0")
            try:
                with open(full, "rb") as f:
                    data = f.read()
            except OSError as e:
                raise TidiError(f"cannot read {redact(rel)} to hash the project's code: {e.strerror or type(e).__name__}")
            if plan:        # the user's approval marker is written after the BA approves; it is not a plan change
                data = b"\n".join(l for l in data.split(b"\n") if not l.startswith(b"**Status:**"))
            h.update(data)
        return h.hexdigest()[:16]

    def _tracked(self):
        try:    # bytes, decoded with the file system's own rule, so a name that is not UTF-8 survives
            out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=self.root,
                                 capture_output=True)
        except OSError as e:
            raise TidiError(f"cannot list the project's files with git: {e.strerror or type(e).__name__}")
        if out.returncode == 0:
            return [os.fsdecode(p) for p in out.stdout.split(b"\0") if p]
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
            # analysis.md is written after the work and describes it; it is not part of what anyone approved
            plan = [os.path.join(pd, n) for n in os.listdir(os.path.join(self.root, pd))
                    if n.endswith(".md") and n != "analysis.md"]
        return {"plan": plan, "code": [p for p in files if not is_doc(p)], "docs": [p for p in files if is_doc(p)]}

    def _reqs_hash(self, wf):
        """Hash of only the requirement (R-n) and acceptance-criterion (AC-n.m) lines of design.md, or None."""
        pd = wf.get("plan_dir") or ""
        try:
            with open(os.path.join(self.root, pd, "design.md"), errors="replace") as f:
                text = f.read()
        except OSError:
            return None
        keep, take = [], False
        for line in text.splitlines():
            if REQ_LINE.match(line):
                keep.append(" ".join(line.split()))
                take = True
            elif take and line[:1] in (" ", "\t") and line.strip():      # an indented continuation of that line
                keep.append(" ".join(line.split()))
            else:
                take = False
        return hashlib.sha256("\n".join(keep).encode()).hexdigest()[:16] if keep else None

    def hashes(self, wf):
        f = self.bound_files(wf)
        plan = self._hash_files(f["plan"], plan=True) if f["plan"] else "none"
        return {"plan": plan, "reqs": self._reqs_hash(wf) or plan,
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
        if status == "ACCEPTED" and not internal:
            raise TidiError("ACCEPTED is written only by `tidi audit accept`, after the user accepts the findings")
        if status in PASSING and name in GATE_WITNESS:
            seen = self._witness(wf, name)
            late = self._changed_after(wf, GATE_BINDING[name], seen["ts"])
            if late:
                raise TidiError(f"gate {name}: {', '.join(late[:5])} changed after '{seen['from']}' sent "
                                f"{seen.get('msg_type')}. That approval does not cover this version; "
                                f"'{self.sender_role(seen['from'])}' has to approve it again.")
            by, evidence = seen["from"], evidence or f"observed message {seen['id']}: {seen.get('ref', '')}"
            if name == "review":
                evidence += self._tree_note(wf, seen)
        if status in PASSING and name == "user_plan" and wf["gates"].get("plan", {}).get("status") != "APPROVED":
            raise TidiError("gate user_plan: the BA has not approved this plan yet (gate plan)")
        h = self.hashes(wf)
        wf["gates"][name] = {"status": status, "by": by, "evidence": redact(evidence, 600), "ts": now(),
                             "bound": {k: h[k] for k in GATE_BINDING.get(name, ())}}
        self.save(wf)
        self.append_event({"type": "gate", "gate": name, "status": status, "by": by,
                           "evidence": redact(evidence, 300)})
        return wf["gates"][name]

    def _tree_note(self, wf, approval):
        """A review approval may cite `tree:<hash>` (from `tidi snapshot`). If it does, it must match the tree now."""
        cited = TREE_RE.search(approval.get("ref") or "") or TREE_RE.search(approval.get("preview") or "")
        now_tree = self.hashes(wf)["code"]
        if cited and cited.group(1).lower() != now_tree:
            raise TidiError(f"gate review: the approval is for tree {cited.group(1).lower()}, but the project's code is "
                            f"tree {now_tree} now. Something changed after the reviewer looked; run `tidi snapshot`, "
                            "and the reviewer approves that tree again.")
        if not cited and self.config.get("gates", {}).get("require_tree_hash"):
            raise TidiError("gate review: the approval cites no `tree:<hash>` and this project requires one "
                            "(.tidi/config.json gates.require_tree_hash). The reviewer runs `tidi snapshot` and cites it.")
        return f" | tree {now_tree}" if cited else " | WARNING: the approval cited no tree hash"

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

    def round_limit(self, stage, wf):
        base = self.config["limits"].get("audit_rounds" if stage == "audit" else "review_rounds", 3)
        return base + (wf.get("round_extra") or {}).get(stage, 0)

    def bump_round(self, stage):
        wf = self.require()
        limit = self.round_limit(stage, wf)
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
        out.append("ROUNDS " + " | ".join(
            f"{k} {v}/{rt.round_limit(k, wf)}"
            for k, v in wf["rounds"].items()))
    reg = (wf.get("audit") or {}).get("findings") or {}
    if reg:
        c = {st: sum(1 for f in reg.values() if f["state"] == st) for st in ("open", "accepted", "fixed", "advisory")}
        out.append("AUDIT FINDINGS " + " | ".join(f"{k} {v}" for k, v in c.items() if v))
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
    p = sub.add_parser("round", help="count a correction round (exit 3 at the limit), or `round extend <stage>`")
    p.add_argument("stage"); p.add_argument("target", nargs="?", help="with `extend`: the stage to give one more round")
    p.add_argument("--by", default=""); p.add_argument("--reason", default="")
    p = sub.add_parser("audit", help="`audit show`, or `audit accept` to close with findings the user accepts")
    p.add_argument("action", choices=["show", "accept"]); p.add_argument("--findings", default="")
    p.add_argument("--all", action="store_true", help="accept every open blocking finding")
    p.add_argument("--by", default=""); p.add_argument("--reason", default="")
    p = sub.add_parser("snapshot", help="print `tree:<hash>` of the project's code; hand-offs and approvals cite it")
    p.add_argument("--paths", nargs="+", default=[], help="hash only the code under these folders or files "
                   "(prints `paths:<hash>`, a partial hash that is never a tree hash)")
    p = sub.add_parser("analysis", help="time and tokens per agent: prints the table, `--write` saves plans/<folder>/analysis.md")
    p.add_argument("--write", action="store_true"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("baseline", help="commit the project as it is, so diffs and worktrees have a starting point")
    p.add_argument("--yes", action="store_true", help="really commit (the user said yes)")
    p.add_argument("--init", action="store_true", help="also run `git init` when this folder is not a repository")
    p = sub.add_parser("trace", help="`trace check <report.md>`: the reviewer's trace table has no empty row")
    p.add_argument("action", choices=["check"]); p.add_argument("file")
    p = sub.add_parser("gate", help="set or check quality gates")
    p.add_argument("action", choices=["set", "check"]); p.add_argument("name", nargs="?"); p.add_argument("status", nargs="?")
    p.add_argument("--by", default="lead"); p.add_argument("--evidence", default="")
    p = sub.add_parser("run-tests", help="run a test command and record the real result as the tests gate")
    p.add_argument("command", nargs=argparse.REMAINDER)
    p = sub.add_parser("check", help="run the project's checks from CLAUDE.md once and write a receipt for this code; "
                       "`--verify` only asks whether a passing receipt matches the code as it is now")
    p.add_argument("--verify", action="store_true")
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
            if a.stage == "extend":
                return cmd_round_extend(rt, a, session)
            n, limit, ok = rt.bump_round(a.stage)
            print(f"{a.stage} round {n}/{limit}" if ok else
                  f"{a.stage}: round limit {limit} reached. Stop the loop and report the open findings to the user. "
                  f"The user can allow one more round (`tidi round extend {a.stage} --by user --reason ...`)"
                  + (" or accept the open findings (`tidi audit accept ...`)." if a.stage == "audit" else "."))
            return 0 if ok else 3
        elif a.cmd == "audit":
            return cmd_audit(rt, a, session)
        elif a.cmd == "analysis":
            return cmd_analysis(rt, a)
        elif a.cmd == "snapshot":
            return cmd_snapshot(rt, session, a.paths)
        elif a.cmd == "baseline":
            return cmd_baseline(rt, a.yes, a.init, session)
        elif a.cmd == "trace":
            return cmd_trace_check(a.file, rt)
        elif a.cmd == "gate":
            return cmd_gate(rt, a)
        elif a.cmd == "run-tests":
            return cmd_run_tests(rt, a.command)
        elif a.cmd == "check":
            return cmd_check(rt, a, session)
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
    per = ", ".join(f"{r} {n or 'no limit'}" for r, n in (lim.get("max_active_per_role") or {}).items())
    print(f"Limits: {lim['max_active_workers'] or 'no limit on'} active workers"
          + (f" (per role: {per})" if per else "") + f", {lim['review_rounds']} correction rounds per review "
          f"stage, {lim['audit_rounds']} audit rounds (the user can extend or accept; see `tidi audit`, `tidi round extend`).")
    return 0


def cmd_wf(rt, a, session):
    if a.action == "start":
        if a.level is None or not a.task:
            raise TidiError("wf start needs --level and --task")
        wf = rt.start(a.level, a.task, a.reason, a.plan_dir or "", _csv(a.roster), session, a.request_file or "")
        print(f"started {wf['id']} (level {wf['level']})")
        if not wf["base_rev"]:
            print("No commit exists yet, so `git diff` has no starting point and parallel worktrees cannot be made. "
                  "The kit saved a file snapshot as the starting point. If the user agrees, `tidi baseline --yes` "
                  "commits the project as it is (it shows what it would commit first, without --yes).")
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
    if a.action == "done":
        for f in ((wf.get("audit") or {}).get("findings") or {}).values():
            if f["state"] == "accepted":
                print(f"  accepted by {f['accepted']['by']}: {f['id']} [{f['severity']}, {f['kind']}] {f['where']}: "
                      f"{f['problem'][:100]} (reason: {f['accepted']['reason']})")
        adv = sum(1 for f in ((wf.get("audit") or {}).get("findings") or {}).values() if f["state"] == "advisory")
        if adv:
            print(f"  {adv} advisory audit finding(s) did not block; they are listed in the audit reports.")
    if a.action == "done":
        try:
            import tidi_meter as M
            d, path = M.write(rt, wf)
            print(f"  took {M.hms(d['wall_sec'])}; time and tokens per agent: {path or 'tidi analysis'}")
        except Exception as e:  # noqa: BLE001 - the report must never stop a finished workflow
            print(f"  (analysis not written: {e})")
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
    command, warning = _pipe_guard(command)
    started = now()
    try:
        r = subprocess.run(command, cwd=rt.root, capture_output=True, text=True, timeout=1800)
        code, output = r.returncode, (r.stdout + r.stderr)
    except subprocess.TimeoutExpired:
        code, output = 124, "timed out after 1800s"
    except OSError as e:
        code, output = 127, str(e)
    tail = "\n".join(output.strip().splitlines()[-15:])
    summary = _test_summary(output)
    shown = " ".join(command)
    shown = shown if len(shown) <= 120 else shown[:117] + "..."          # a long command must not push the count out
    evidence = (f"$ {shown} -> exit {code} in {now() - started:.1f}s | "
                + (f"summary: {summary} | " if summary else "") + tail.replace("\n", " / "))
    if warning:
        evidence += f" | NOTE: {warning}"
        print(f"tidi: {warning}", file=sys.stderr)
    rt.set_gate("tests", "PASSED" if code == 0 else "FAILED", by="tidi", evidence=evidence, internal=True)
    print(tail)
    if summary:
        print(f"summary: {summary}")
    print(f"tests gate: {'PASSED' if code == 0 else 'FAILED'} (exit {code})")
    return 0 if code == 0 else 1


def cmd_check(rt, a, session):
    """Exit 0 pass, 1 a check failed / a CLAUDE.md row is malformed / the tree changed while the checks ran / no passing
    receipt, 2 no checks found."""
    import tidi_check as K
    if a.verify:
        ok, message = K.verify(rt)
        print(message, file=sys.stdout if ok else sys.stderr)
        return 0 if ok else 1
    text = K.read_claude(rt.root)
    try:
        checks = K.parse_checks(text) if text is not None else []
        skipped = K.skipped_rows(text) if text is not None else []
    except K.CheckError as e:
        raise TidiError(str(e))
    for purpose in skipped:
        print(f"not run: {redact(purpose)}")
    if not checks:
        print("tidi: no checks found: CLAUDE.md is missing, or its Commands and Guards tables have no command rows.",
              file=sys.stderr)
        return 2
    before = rt.hashes({})["code"]
    results, changed = K.run_checks(rt.root, checks, tree_of=lambda: rt.hashes({})["code"], before=before)
    for r in results:
        if r["exit"] is None:
            print(f"skip  {r['purpose']}")
        else:
            print(f"{'pass' if r['exit'] == 0 else 'fail'}  {r['purpose']}  {r['sec']:.1f}s")
            if r["exit"] != 0:
                print(redact(r["tail"]))
    passed = all(r["exit"] == 0 for r in results)
    if not changed:
        K.write_receipt(rt, before, results)
    rt.append_event({"type": "check", "tree": before, "passed": passed and not changed, "checks": len(results)}, session)
    if changed:
        print(f"tidi: code changed while the checks ran (during {changed}): ignore or commit the generated file, "
              "then run check again", file=sys.stderr)
        return 1
    if not passed:
        print(f"check failed on tree:{before}")
        return 1
    print(f"all {len(results)} checks passed on tree:{before}; receipt written")
    return 0


TEST_SUMMARY_RE = re.compile(r"\d+\s+(passed|failed|passing|failing|skipped|errors?|tests?)\b|\b(tests?|test suites?):\s+\d"
                             r"|\bRan \d+ tests?\b|^OK\b|^FAILED\b|test result:", re.I)


def _test_summary(output):
    """The runner's own count line(s) (`12 passed`, `Tests: 3 failed`, `Ran 9 tests`), found anywhere in the output.
    A Docker run ends with build noise, so the last 15 lines alone often hide the count."""
    found = []
    for line in output.splitlines():
        line = re.sub(r"\x1b\[[0-9;]*m", "", line).strip()
        if line and TEST_SUMMARY_RE.search(line) and line not in found:
            found.append(line)
    return " ; ".join(l[:120] for l in found[-3:])


def _pipe_guard(command):
    """`sh -c "make test | tail"` exits with `tail`'s code, so a red test run would be recorded as PASSED.
    For bash and zsh turn on pipefail; for any other shell say that the code is only the last command's."""
    idx = next((i for i, c in enumerate(command[1:], 1) if re.fullmatch(r"-[a-z]*c[a-z]*", c)), None)
    shell = os.path.basename(command[0]) if command else ""
    if idx is None or idx + 1 >= len(command) or shell not in ("sh", "bash", "zsh", "dash", "ksh"):
        return command, ""
    script = command[idx + 1]
    if not re.search(r"(?<!\|)\|(?!\|)", script) or "pipefail" in script or "pipefail" in " ".join(command[:idx]):
        return command, ""
    if shell in ("bash", "zsh"):
        return [command[0], "-o", "pipefail", *command[1:]], "the command pipes output, so pipefail was switched on: a failing first command now fails the run"
    return command, ("the command pipes output and this shell has no pipefail, so the recorded exit code is the LAST "
                     "command's, not the tests'. Run the tests without the pipe, or use bash.")


def cmd_round_extend(rt, a, session):
    stage = a.target
    if not stage:
        raise TidiError('round extend needs a stage: tidi round extend audit --by user --reason "<what the user said>"')
    if (a.by or "").lower() != "user":
        raise TidiError("only the user can raise a round limit. Ask them, then pass --by user and their words as --reason")
    if not (a.reason or "").strip():
        raise TidiError("round extend needs --reason: what the user said")
    wf = rt.require()
    extra = wf.setdefault("round_extra", {})
    extra[stage] = extra.get(stage, 0) + 1
    rt.save(wf)
    limit = rt.round_limit(stage, wf)
    rt.append_event({"type": "round", "stage": stage, "action": "extend", "by": "user", "limit": limit,
                     "reason": redact(a.reason, 300)}, session)
    print(f"{stage}: one more round allowed by the user, the limit is now {limit}.")
    return 0


def cmd_audit(rt, a, session):
    wf = rt.require()
    reg = (wf.get("audit") or {}).get("findings") or {}
    if a.action == "show":
        if not reg:
            print("No audit findings recorded in this workflow.")
        for f in reg.values():
            note = f" | {f['note']}" if f.get("note") else ""
            print(f"{f['id']:<8} {f['state']:<9} {f['severity']:<8} {f['kind']:<12} -> {f['role']:<13} "
                  f"{f['where'][:40]}: {f['problem'][:90]}{note}")
        return 0
    if (a.by or "").lower() != "user":
        raise TidiError("only the user can accept audit findings. Ask them which ones, then pass --by user and their "
                        "words as --reason")
    if not (a.reason or "").strip():
        raise TidiError("audit accept needs --reason: what the user said")
    gate = wf["gates"].get("audit")
    if not gate:
        raise TidiError("no audit has run in this workflow, so there is nothing to accept")
    if gate["status"] != "FAILED":
        raise TidiError(f"the audit gate is {gate['status']}. Only the findings of a FAILED audit can be accepted; "
                        "BLOCKED means Codex did not run (accepting does not replace the audit), and STALE means the "
                        "project changed after the audit (run it again, or ask the user to extend the round limit).")
    if not reg:
        raise TidiError("the audit recorded no findings, so there is nothing to accept")
    ids = [i.upper() for i in _csv(a.findings)] if a.findings else []
    if a.all:
        ids = [i for i, f in reg.items() if f["state"] == "open"]
    if not ids:
        raise TidiError("name the findings: --findings AUD-1,AUD-3 (or --all for every open blocking one)")
    bad = [i for i in ids if i not in reg]
    if bad:
        raise TidiError(f"unknown finding(s): {', '.join(bad)}. `tidi audit show` lists them.")
    not_open = [f"{i} is {reg[i]['state']}" for i in ids if reg[i]["state"] != "open"]
    if not_open:
        raise TidiError("only open blocking findings can be accepted: " + "; ".join(not_open))
    for i in ids:
        reg[i]["state"] = "accepted"
        reg[i]["accepted"] = {"by": "user", "reason": redact(a.reason, 300), "ts": now()}
    rt.save(wf)
    left = [i for i, f in reg.items() if f["state"] == "open"]
    rt.append_event({"type": "audit_accept", "findings": ids, "by": "user", "reason": redact(a.reason, 300),
                     "still_open": left}, session)
    if left:
        print(f"accepted {', '.join(ids)}. Still open and blocking: {', '.join(left)}.")
        return 1
    adv = sum(1 for f in reg.values() if f["state"] == "advisory")
    every = [i for i, f in reg.items() if f["state"] == "accepted"]
    rt.set_gate("audit", "ACCEPTED", by="user", internal=True,
                evidence=f"user accepted {', '.join(every)} as known gaps ({redact(a.reason, 160)}); {adv} advisory finding(s) never blocked")
    print(f"accepted {', '.join(ids)}. The audit gate is ACCEPTED (not PASSED): the final report lists {', '.join(every)}.")
    return 0


def cmd_analysis(rt, a):
    import tidi_meter as M
    wf = rt.active(any_status=True)
    if not wf:
        raise TidiError("no workflow has run in this project yet")
    if a.write:
        d, path = M.write(rt, wf)
        print(f"analysis written to {path or 'the runtime folder only (the workflow has no plan folder)'}")
    else:
        d = M.build(rt, wf)
    print(json.dumps(d, indent=1) if a.json else M.render_md(d))
    return 0


def cmd_snapshot(rt, session, paths=()):
    wf = rt.active(any_status=True) or {}
    if paths:
        # A hand-off from one developer while another is still working cites only its own files. This hash is
        # `paths:`, not `tree:`, so a review gate never takes it for the whole tree.
        prefixes = [p.strip("/") for p in paths if p.strip("/")]
        mine = [f for f in rt.bound_files(wf)["code"]
                if any(f == p or f.startswith(p + "/") for p in prefixes)]
        if not mine:
            raise TidiError(f"snapshot --paths: no code file of this project lies under {', '.join(paths)}")
        digest = rt._hash_files(mine)
        rt.append_event({"type": "snapshot", "paths": prefixes, "hash": digest, "files": len(mine)}, session)
        print(f"paths:{digest}  ({len(mine)} code files under {', '.join(prefixes)})")
        print("This covers only those paths. The reviewer still approves the whole `tree:<hash>` once every developer is done.")
        return 0
    h = rt.hashes(wf)
    files = len(rt.bound_files(wf)["code"])
    rt.append_event({"type": "snapshot", "tree": h["code"], "files": files}, session)
    print(f"tree:{h['code']}  ({files} code files; docs and plan files are not part of the tree)")
    print("Cite this exactly in a hand-off or approval. If the code changes afterwards, the hash changes and the "
          "approval no longer matches.")
    return 0


def cmd_baseline(rt, yes, init, session):
    root = rt.root
    top = _git(root, "rev-parse", "--show-toplevel")
    if top and os.path.realpath(top) != root:
        raise TidiError(f"the git repository at {top} is above this project, so a baseline commit here would be "
                        "a commit in someone else's repository. Nothing was done.")
    if top and _git(root, "rev-parse", "--verify", "HEAD"):
        print(f"This project already has commits; the baseline is {_git(root, 'rev-parse', '--short', 'HEAD')}. Nothing to do.")
        return 0
    if not top and not init:
        raise TidiError("this folder is not a git repository. Add --init to create one, or leave it without git.")
    files = [p for p in sorted(rt._tracked()) if not p.startswith(SNAPSHOT_SKIP)] if top else None
    if files is None:
        files = sorted(rt.snapshot_files())
    secret = [p for p in files if SECRET_FILE_RE.search(p)]
    files = [p for p in files if p not in secret and not os.path.islink(os.path.join(root, p))]
    if len(files) > 5000:
        raise TidiError(f"{len(files)} files would be committed. That looks like build output or dependencies; add "
                        "them to .gitignore first.")
    print(f"Baseline commit: {len(files)} file(s)" + (f"; left out because they look like secrets: {', '.join(secret)}" if secret else ""))
    if not yes:
        print("Nothing was committed. Run again with --yes once the user agrees.")
        return 0
    if not top:
        if subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root).returncode != 0:
            raise TidiError("git init failed")
    if files:
        add = subprocess.run(["git", "add", "--pathspec-from-file=-", "--pathspec-file-nul"], cwd=root,
                             input="\0".join(files) + "\0", text=True, capture_output=True)
        if add.returncode != 0:
            raise TidiError("git add failed: " + add.stderr.strip()[:200])
    c = subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "chore: baseline before /orc workflow"], cwd=root,
                       capture_output=True, text=True)
    if c.returncode != 0:
        raise TidiError("git commit failed (is user.name / user.email set?): " + (c.stderr or c.stdout).strip()[:200])
    head = _git(root, "rev-parse", "HEAD") or ""
    wf = rt.active(any_status=True)
    if wf:
        wf["base_rev"] = head
        rt.save(wf)
    rt.append_event({"type": "baseline", "rev": head[:12], "files": len(files), "left_out": len(secret)}, session)
    print(f"committed baseline {head[:12]}. Later diffs and worktrees start here.")
    return 0


def cmd_trace_check(path, rt):
    full = os.path.realpath(path if os.path.isabs(path) else os.path.join(rt.root, path))
    if not full.startswith(rt.root + os.sep) or not os.path.isfile(full):
        raise TidiError(f"{path} is not a file inside this project")
    with open(full, errors="replace") as f:
        lines = f.read().splitlines()
    start = next((i for i, l in enumerate(lines) if re.match(r"^#{1,6}\s*.*trace", l, re.I)), None)
    if start is None:
        raise TidiError(f"{path} has no heading with 'trace' in it. The reviewer's report needs a trace table.")
    rows = []
    for l in lines[start + 1:]:
        if l.strip().startswith("|"):
            rows.append([c.strip() for c in l.strip().strip("|").split("|")])
        elif rows:
            break
    if len(rows) < 3:
        raise TidiError("the trace table has no data row")
    header, data = rows[0], [r for r in rows[2:]]
    head = " ".join(header).lower()
    missing = [w for w in ("requirement", "test", "mutation") if w not in head]
    if missing:
        raise TidiError("the trace table header needs a column for: " + ", ".join(missing))
    empty = {"", "-", "--", "—", "n/a", "na", "none", "tbd", "todo", "?"}
    problems = [f"row {n}: " + ("wrong number of cells" if len(r) != len(header) else
                f"empty or placeholder cell under '{header[[c.lower() in empty for c in r].index(True)]}'")
                for n, r in enumerate(data, 1) if len(r) != len(header) or any(c.lower() in empty for c in r)]
    if problems:
        print("Trace table is NOT complete; the reviewer must not approve:\n  " + "\n  ".join(problems))
        return 1
    print(f"Trace table complete: {len(data)} row(s), every cell filled.")
    return 0


def _csv(value):
    return [x.strip() for x in (value or "").split(",") if x.strip()]


if __name__ == "__main__":
    sys.exit(main())
