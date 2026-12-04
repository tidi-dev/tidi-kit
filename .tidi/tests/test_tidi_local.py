"""Unit tests (no AI, no network) for the project-local Tidi state script and hook.

Run from the repo root:  python3 -m unittest discover -s .tidi/tests -v
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "scripts")
KIT_TIDI = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)

import tidi_local as T  # noqa: E402


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"})


def make_project(parent, name="proj"):
    """A git repo with a physical copy of the kit's .tidi (no runtime)."""
    root = os.path.join(parent, name)
    os.makedirs(root)
    git(root, "init", "-q", ".")
    shutil.copytree(KIT_TIDI, os.path.join(root, ".tidi"),
                    ignore=shutil.ignore_patterns("runtime", "__pycache__", "tests"))
    with open(os.path.join(root, "app.py"), "w") as f:
        f.write("print('hi')\n")
    with open(os.path.join(root, ".gitignore"), "w") as f:
        f.write(".tidi/\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    return os.path.realpath(root)


def run_cli(root, *args, env=None, stdin=None):
    e = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_")}
    e.update(env or {})
    return subprocess.run([sys.executable, os.path.join(root, ".tidi", "scripts", "tidi_local.py"), *args],
                          cwd=root, capture_output=True, text=True, env=e, input=stdin)


def run_hook(root, payload, session="sess-1"):
    payload = {"session_id": session, "cwd": root, **payload}
    e = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_")}
    e["CLAUDE_PROJECT_DIR"] = root
    return subprocess.run([sys.executable, os.path.join(root, ".tidi", "scripts", "hook.py")],
                          cwd=root, capture_output=True, text=True, env=e, input=json.dumps(payload))


def events(root):
    p = os.path.join(root, ".tidi", "runtime", "events.jsonl")
    if not os.path.exists(p):
        return []
    with open(p) as f:
        return [json.loads(line) for line in f if line.strip()]


# Payload shapes below were captured from real Claude Code 2.1.334 runs (interactive teammates and
# headless named subagents), with long fields shortened.
def agent_post(name, agent_id, teammate=True, model="claude-sonnet-5-5", subagent_type="po"):
    resp = {"agentId": agent_id, "resolvedModel": model}
    if teammate:
        resp.update({"status": "teammate_spawned", "teammate_id": f"{name}@session-abcd1234", "name": name,
                     "team_name": "session-abcd1234"})
    else:
        resp.update({"status": "async_launched", "isAsync": True})
    return {"hook_event_name": "PostToolUse", "tool_name": "Agent",
            "tool_input": {"name": name, "subagent_type": subagent_type, "model": "sonnet", "prompt": "x"},
            "tool_response": resp, "tool_use_id": "toolu_spawn_" + name}


def send_pre(agent_id, to, message, tool_use_id="toolu_1", agent_type=""):
    d = {"hook_event_name": "PreToolUse", "tool_name": "SendMessage",
         "tool_input": {"to": to, "summary": "s", "message": message}, "tool_use_id": tool_use_id}
    if agent_id:
        d.update({"agent_id": agent_id, "agent_type": agent_type})
    return d


def send_post(agent_id, to, message, tool_use_id="toolu_1", response=None):
    d = send_pre(agent_id, to, message, tool_use_id)
    d["hook_event_name"] = "PostToolUse"
    d["tool_response"] = response or {"success": True, "message": f"Message sent to {to}'s inbox.",
                                      "msg_id": "m-" + tool_use_id,
                                      "routing": {"sender": "x", "target": "@" + to}}
    return d


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="tidi-test-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = make_project(self.tmp)

    def cli(self, *args, **kw):
        return run_cli(self.root, *args, **kw)

    def ok(self, *args, **kw):
        r = self.cli(*args, **kw)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def state(self):
        return json.loads(self.ok("wf", "show").stdout)

    def spawn_team(self, session="sess-1"):
        for name, aid in (("po", "apo-1"), ("ba", "aba-1"), ("developer", "adeveloper-1"), ("reviewer", "areviewer-1")):
            run_hook(self.root, agent_post(name, aid), session)

    def say(self, sender_id, to, text, n, session="sess-1"):
        self.assertEqual(run_hook(self.root, send_pre(sender_id, to, text, f"t{n}"), session).returncode, 0)
        run_hook(self.root, send_post(sender_id, to, text, f"t{n}"), session)


class IdentityTest(Base):
    def test_identity_is_created_once_and_stable(self):
        a = json.loads(self.ok("id").stdout)
        b = json.loads(self.ok("id").stdout)
        self.assertEqual(a["project_id"], b["project_id"])
        self.assertEqual(a["root"], self.root)

    def test_same_folder_name_gets_different_identity(self):
        other = make_project(os.path.join(self.tmp, "elsewhere"), "proj")
        a = json.loads(self.ok("id").stdout)["project_id"]
        b = json.loads(run_cli(other, "id").stdout)["project_id"]
        self.assertNotEqual(a, b)

    def test_copied_runtime_fails_closed_until_fresh_init(self):
        self.ok("id")
        copy = os.path.join(self.tmp, "copy")
        shutil.copytree(self.root, copy, symlinks=True)
        r = run_cli(copy, "id")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("identity", r.stderr.lower())
        fresh = run_cli(copy, "init", "--fresh")
        self.assertEqual(fresh.returncode, 0, fresh.stderr)
        self.assertNotEqual(json.loads(run_cli(copy, "id").stdout)["project_id"],
                            json.loads(self.ok("id").stdout)["project_id"])

    def test_root_found_from_subdirectory_and_symlink(self):
        sub = os.path.join(self.root, "a", "b")
        os.makedirs(sub)
        self.assertEqual(T.find_root(sub, env={}), self.root)
        link = os.path.join(self.tmp, "link")
        os.symlink(self.root, link)
        self.assertEqual(T.find_root(link, env={}), self.root)

    def test_linked_worktree_resolves_to_main_project(self):
        wt = os.path.join(self.tmp, "wt-outside")
        git(self.root, "worktree", "add", "-q", wt, "-b", "feature")
        self.assertEqual(T.find_root(wt, env={}), self.root)

    def test_nested_repo_without_kit_fails_closed(self):
        nested = os.path.join(self.root, "vendor", "other")
        os.makedirs(nested)
        git(nested, "init", "-q", ".")
        with self.assertRaises(T.TidiError):
            T.find_root(nested, env={})

    def test_no_kit_fails_closed(self):
        plain = os.path.join(self.tmp, "plain")
        os.makedirs(plain)
        with self.assertRaises(T.TidiError):
            T.find_root(plain, env={})


class WorkflowTest(Base):
    def test_one_active_workflow_per_project(self):
        self.ok("wf", "start", "--level", "2", "--task", "CRUD", "--reason", "new feature")
        r = self.cli("wf", "start", "--level", "0", "--task", "typo")
        self.assertNotEqual(r.returncode, 0)
        self.ok("wf", "stop")
        self.ok("wf", "start", "--level", "0", "--task", "typo")
        self.assertEqual(self.state()["level"], 0)

    def test_a_file_in_the_project_can_be_the_request(self):
        os.makedirs(os.path.join(self.root, ".claude", ".prompt"))
        with open(os.path.join(self.root, ".claude", ".prompt", "search.txt"), "w") as f:
            f.write("# Objective\nAdd product search.\n")
        for bad in ("nope.txt", "../outside.txt"):                       # missing, and outside the project
            r = self.cli("wf", "start", "--level", "2", "--task", "search", "--request-file", bad)
            self.assertNotEqual(r.returncode, 0, bad)
        self.ok("wf", "start", "--level", "2", "--task", "Add product search", "--request-file",
                ".claude/.prompt/search.txt")
        self.assertEqual(self.state()["request_file"], ".claude/.prompt/search.txt")
        self.assertIn("Request file: .claude/.prompt/search.txt", self.ok("status").stdout)
        import subprocess
        env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_")}
        r = subprocess.run([sys.executable, os.path.join(self.root, ".tidi", "scripts", "codex_audit.py"), "--dry-run"],
                           cwd=self.root, capture_output=True, text=True, env=env)
        self.assertIn("full request as a file: .claude/.prompt/search.txt", r.stdout)

    def test_pause_resume_and_reclassify_are_recorded(self):
        self.ok("wf", "start", "--level", "1", "--task", "bug")
        self.ok("wf", "pause")
        self.assertEqual(self.state()["status"], "PAUSED")
        self.ok("wf", "resume")
        self.ok("wf", "set", "--level", "2", "--reason", "touches auth")
        st = self.state()
        self.assertEqual((st["status"], st["level"]), ("RUNNING", 2))
        self.assertTrue(any(e["type"] == "wf" and e.get("action") == "reclassify" for e in events(self.root)))

    def test_round_limit_is_enforced(self):
        self.ok("wf", "start", "--level", "2", "--task", "x")
        for _ in range(3):
            self.ok("round", "review")
        r = self.cli("round", "review")
        self.assertEqual(r.returncode, 3)
        self.assertIn("limit", r.stdout.lower() + r.stderr.lower())

    def test_statusline_is_one_line_from_the_ledger_only(self):
        self.assertIn("no workflow", self.ok("statusline").stdout)
        self.ok("wf", "start", "--level", "2", "--task", "CRUD", env={"CLAUDE_CODE_SESSION_ID": "sess-1"})
        self.spawn_team()
        self.ok("wf", "set", "--phase", "review")
        self.ok("gate", "set", "review", "CHANGES_REQUIRED")
        line = self.ok("statusline").stdout
        self.assertEqual(line.count("\n"), 1)
        for part in ("L2 review", "4 active", "sonnet-5-5", "review CHANGES_REQUIRED"):
            self.assertIn(part, line)

    def test_status_and_messages_without_workflow_do_not_fail(self):
        self.assertIn("no workflow", self.ok("status").stdout.lower())
        self.ok("messages")


class GateTest(Base):
    def start(self, level="2"):
        plan = os.path.join(self.root, "plans", "p1")
        os.makedirs(plan)
        with open(os.path.join(plan, "design.md"), "w") as f:
            f.write("# design v1\n")
        self.ok("wf", "start", "--level", level, "--task", "CRUD", "--plan-dir", "plans/p1",
                "--roster", "po,ba,developer,reviewer", env={"CLAUDE_CODE_SESSION_ID": "sess-1"})
        self.spawn_team()
        return plan

    def test_plan_gate_needs_observed_ba_approval(self):
        self.start()
        r = self.cli("gate", "set", "plan", "APPROVED")
        self.assertNotEqual(r.returncode, 0)
        self.say("apo-1", "ba", "PLAN_READY | plan v1", 1)
        self.say("apo-1", "main", "PLAN_APPROVED | plan v1 (po says so)", 2)   # self-approval
        self.assertNotEqual(self.cli("gate", "set", "plan", "APPROVED").returncode, 0)
        self.say("aba-1", "main", "PLAN_APPROVED | plan v1", 3)
        self.ok("gate", "set", "plan", "APPROVED")
        self.assertEqual(self.state()["gates"]["plan"]["status"], "APPROVED")

    def test_plan_approval_older_than_latest_plan_ready_is_rejected(self):
        self.start()
        self.say("aba-1", "main", "PLAN_APPROVED | plan v1", 1)
        self.say("apo-1", "ba", "PLAN_READY | plan v2", 2)
        self.assertNotEqual(self.cli("gate", "set", "plan", "APPROVED").returncode, 0)

    def test_changed_plan_makes_approval_stale(self):
        plan = self.start()
        self.say("aba-1", "main", "PLAN_APPROVED | plan v1", 1)
        self.ok("gate", "set", "plan", "APPROVED")
        with open(os.path.join(plan, "design.md"), "a") as f:
            f.write("sneaky change\n")
        r = self.cli("gate", "check")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.state()["gates"]["plan"]["status"], "STALE")

    def test_approval_word_followed_by_punctuation_is_recognised_but_prose_is_not(self):
        # Seen in a real run: the reviewer wrote "REVIEW_APPROVED. Ran ..." and the gate did not see it.
        self.start()
        self.say("adeveloper-1", "reviewer", "IMPLEMENTATION_READY | T-1 | rev abc", 1)
        self.say("areviewer-1", "main", "Review approved once REV-1 is fixed, see below", 2)      # prose: not an approval
        self.assertNotEqual(self.cli("gate", "set", "review", "APPROVED").returncode, 0)
        self.say("areviewer-1", "main", "REVIEW_APPROVED. Ran `python3 -m unittest`: 34 tests OK.", 3)
        self.ok("gate", "set", "review", "APPROVED")

    def test_stale_approval_cannot_be_reused_for_a_changed_plan(self):
        plan = self.start()
        self.say("aba-1", "main", "PLAN_APPROVED | plan v1", 1)
        self.ok("gate", "set", "plan", "APPROVED")
        time.sleep(0.05)
        with open(os.path.join(plan, "design.md"), "a") as f:
            f.write("sneaky change\n")
        self.cli("gate", "check")
        r = self.cli("gate", "set", "plan", "APPROVED")          # same old message, new content
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("changed after", r.stderr)
        self.assertEqual(self.state()["gates"]["plan"]["status"], "STALE")

    def test_user_approval_marker_does_not_make_the_plan_stale(self):
        plan = self.start()
        self.say("aba-1", "main", "PLAN_APPROVED | plan v1", 1)
        self.ok("gate", "set", "plan", "APPROVED")
        with open(os.path.join(plan, "design.md"), "a") as f:
            f.write("**Status:** approved by the user on 2026-12-02\n")
        self.ok("gate", "set", "user_plan", "APPROVED", "--by", "user")
        self.cli("gate", "check")
        st = self.state()["gates"]
        self.assertEqual((st["plan"]["status"], st["user_plan"]["status"]), ("APPROVED", "APPROVED"))

    def test_review_gate_needs_reviewer_after_latest_developer_handoff(self):
        self.start()
        self.say("adeveloper-1", "reviewer", "IMPLEMENTATION_READY | T-1 | rev abc", 1)
        self.say("adeveloper-1", "main", "REVIEW_APPROVED | looks fine to me", 2)   # self-approval
        self.assertNotEqual(self.cli("gate", "set", "review", "APPROVED").returncode, 0)
        self.say("areviewer-1", "main", "REVIEW_APPROVED | rev abc", 3)
        self.ok("gate", "set", "review", "APPROVED")
        self.say("adeveloper-1", "reviewer", "FIX_COMPLETED | REV-9 | rev def", 4)
        self.assertNotEqual(self.cli("gate", "set", "review", "APPROVED").returncode, 0)

    def test_review_gate_counts_handoffs_from_specialist_developers(self):
        # be-developer, fe-developer and numbered copies are developers: their newer hand-off makes an older
        # approval stale, and their own "approval" is never accepted.
        self.start()
        for name, aid in (("be-developer", "abe-1"), ("fe-developer-2", "afe-2")):
            run_hook(self.root, agent_post(name, aid), "sess-1")
        self.say("abe-1", "reviewer", "IMPLEMENTATION_READY | T-1 | rev abc", 1)
        self.say("abe-1", "main", "REVIEW_APPROVED | fine", 2)                       # self-approval
        self.assertNotEqual(self.cli("gate", "set", "review", "APPROVED").returncode, 0)
        self.say("areviewer-1", "main", "REVIEW_APPROVED | rev abc", 3)
        self.ok("gate", "set", "review", "APPROVED")
        self.say("afe-2", "reviewer", "IMPLEMENTATION_READY | T-2 | rev def", 4)      # newer hand-off, unreviewed
        r = self.cli("gate", "set", "review", "APPROVED")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("fe-developer-2", r.stderr)

    def test_specialists_can_message_each_other_but_not_outsiders(self):
        self.start()
        for name, aid in (("be-developer", "abe-1"), ("fe-developer", "afe-1")):
            run_hook(self.root, agent_post(name, aid), "sess-1")
        self.say("afe-1", "be-developer", "CLARIFICATION_REQUIRED | CT-1 | need pagination metadata", 1)
        self.say("abe-1", "fe-developer", "CLARIFICATION_RESPONSE | CT-1 | design.md:12", 2)
        r = run_hook(self.root, send_pre("afe-1", "someone-else", "hello", "t3"), "sess-1")
        self.assertEqual(r.returncode, 2)
        msgs = self.ok("messages").stdout
        self.assertIn("be-developer", msgs)
        self.assertIn("CLARIFICATION_RESPONSE", msgs)

    def test_code_change_makes_review_stale_but_docs_do_not(self):
        self.start()
        self.say("areviewer-1", "main", "REVIEW_APPROVED | rev abc", 1)
        self.ok("gate", "set", "review", "APPROVED")
        with open(os.path.join(self.root, "README.md"), "w") as f:
            f.write("docs only\n")
        self.cli("gate", "check")
        self.assertEqual(self.state()["gates"]["review"]["status"], "APPROVED")
        with open(os.path.join(self.root, "app.py"), "a") as f:
            f.write("print('changed')\n")
        self.cli("gate", "check")
        self.assertEqual(self.state()["gates"]["review"]["status"], "STALE")

    def test_tests_gate_records_real_exit_code(self):
        self.start()
        r = self.cli("run-tests", "--", sys.executable, "-c", "import sys; print('1 failed'); sys.exit(1)")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.state()["gates"]["tests"]["status"], "FAILED")
        self.ok("run-tests", "--", sys.executable, "-c", "print('3 passed')")
        g = self.state()["gates"]["tests"]
        self.assertEqual(g["status"], "PASSED")
        self.assertIn("3 passed", g["evidence"])
        self.assertNotEqual(self.cli("gate", "set", "tests", "PASSED").returncode, 0)   # never by hand

    def test_audit_gate_cannot_be_set_by_hand(self):
        self.start()
        self.assertNotEqual(self.cli("gate", "set", "audit", "PASSED").returncode, 0)

    def test_gate_check_lists_missing_required_gates(self):
        self.start()
        r = self.cli("gate", "check")
        self.assertNotEqual(r.returncode, 0)
        for name in ("plan", "tests", "review", "audit"):
            self.assertIn(name, r.stdout)

    def test_trivial_level_needs_no_team_gates(self):
        self.ok("wf", "start", "--level", "0", "--task", "typo")
        self.ok("run-tests", "--", sys.executable, "-c", "print('ok')")
        self.ok("gate", "check")


class HookTest(Base):
    def test_roster_guard_allows_members_and_blocks_strangers(self):
        self.spawn_team()
        self.assertEqual(run_hook(self.root, send_pre("apo-1", "ba", "PLAN_READY | v1")).returncode, 0)
        self.assertEqual(run_hook(self.root, send_pre("aba-1", "main", "PLAN_APPROVED | v1")).returncode, 0)
        self.assertEqual(run_hook(self.root, send_pre(None, "aba-1", "ping by id")).returncode, 0)
        r = run_hook(self.root, send_pre("apo-1", "other-project-session", "my secret plan text"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("not a member", r.stderr)
        v = [e for e in events(self.root) if e["type"] == "violation"]
        self.assertEqual(len(v), 1)
        self.assertNotIn("secret plan", json.dumps(v))

    def test_other_sessions_roster_is_not_trusted(self):
        self.spawn_team(session="sess-1")
        r = run_hook(self.root, send_pre(None, "ba", "hello"), session="sess-2")
        self.assertEqual(r.returncode, 2)

    def test_a_planned_name_is_not_an_address_until_this_session_starts_it(self):
        # A planned-but-unstarted name could resolve to another project's session with the same name.
        self.ok("wf", "start", "--level", "2", "--task", "x", "--roster", "po,ba",
                env={"CLAUDE_CODE_SESSION_ID": "sess-1"})
        run_hook(self.root, agent_post("po", "apo-1"))
        self.assertEqual(run_hook(self.root, send_pre("apo-1", "ba", "PLAN_READY | v1")).returncode, 2)
        starting = {"hook_event_name": "PreToolUse", "tool_name": "Agent", "tool_use_id": "toolu_spawn_ba",
                    "tool_input": {"name": "ba", "subagent_type": "ba", "prompt": "x"}}
        self.assertEqual(run_hook(self.root, starting).returncode, 0)
        self.assertEqual(run_hook(self.root, send_pre("apo-1", "ba", "PLAN_READY | v1")).returncode, 0)

    def test_message_events_record_sender_recipient_type_and_state(self):
        self.spawn_team()
        self.say("apo-1", "ba", "PLAN_READY | plan v1\nfolder plans/p1", 1)
        ms = [e for e in events(self.root) if e["type"] == "message"]
        self.assertEqual([m["state"] for m in ms], ["attempted", "sent"])
        sent = ms[1]
        self.assertEqual((sent["from"], sent["to"], sent["msg_type"]), ("po", "ba", "PLAN_READY"))
        self.assertEqual(sent["delivery"], "inbox")

    def test_headless_named_subagent_shapes(self):
        run_hook(self.root, agent_post("ping", "a81ec6da9e66524cf", teammate=False, subagent_type="general-purpose"))
        run_hook(self.root, agent_post("pong", "aa1463af109a89d8e", teammate=False, subagent_type="general-purpose"))
        resp = {"success": True, "message": "Resuming agent ping", "revivedAgentId": "a81ec6da9e66524cf",
                "pin": {"id": "a81ec6da9e66524cf", "name": "ping", "ref": "0aed30"}}
        run_hook(self.root, send_pre("aa1463af109a89d8e", "ping", "42 PONG", "t9"))
        run_hook(self.root, send_post("aa1463af109a89d8e", "ping", "42 PONG", "t9", resp))
        sent = [e for e in events(self.root) if e["type"] == "message" and e["state"] == "sent"][0]
        self.assertEqual((sent["from"], sent["to"], sent["delivery"]), ("pong", "ping", "woke-recipient"))
        spawned = [e for e in events(self.root) if e["type"] == "agent_spawned"]
        self.assertEqual({s["kind"] for s in spawned}, {"subagent"})

    def test_secrets_are_redacted_and_previews_are_capped(self):
        self.spawn_team()
        fake = "ghp" + "_" + "abcdefghijklmnopqrstuvwxyz0123456789"      # built here: no token-shaped text in the repo
        secret = "token: " + fake
        self.say("apo-1", "ba", "PLAN_READY | v1\n" + secret + "\n" + "x" * 5000, 1)
        with open(os.path.join(self.root, ".tidi", "runtime", "events.jsonl")) as f:
            raw = f.read()
        self.assertNotIn("ghp_abcdefghijklmnopqrstuvwxyz", raw)
        self.assertLess(max(len(line) for line in raw.splitlines()), 2500)

    def test_paused_workflow_blocks_new_named_agents(self):
        self.ok("wf", "start", "--level", "2", "--task", "x", env={"CLAUDE_CODE_SESSION_ID": "sess-1"})
        pre = {"hook_event_name": "PreToolUse", "tool_name": "Agent",
               "tool_input": {"name": "developer", "subagent_type": "developer", "prompt": "x"}}
        self.assertEqual(run_hook(self.root, pre).returncode, 0)
        self.ok("wf", "pause")
        r = run_hook(self.root, pre)
        self.assertEqual(r.returncode, 2)
        self.assertIn("paused", r.stderr.lower())
        helper = {"hook_event_name": "PreToolUse", "tool_name": "Agent",
                  "tool_input": {"subagent_type": "Explore", "prompt": "x"}}
        self.assertEqual(run_hook(self.root, helper).returncode, 0)

    def set_limits(self, **limits):
        path = os.path.join(self.root, ".tidi", "config.json")
        with open(path) as f:
            cfg = json.load(f)
        cfg["limits"].update(limits)
        with open(path, "w") as f:
            json.dump(cfg, f)

    def test_per_role_limit_lets_clones_of_one_role_run_together_up_to_the_cap(self):
        self.set_limits(max_active_workers=0, max_active_per_role={"be-developer": 3})        # 0 = no total limit
        self.ok("wf", "start", "--level", "2", "--task", "x", env={"CLAUDE_CODE_SESSION_ID": "sess-1"})

        def pre(name):
            return {"hook_event_name": "PreToolUse", "tool_name": "Agent", "tool_use_id": "toolu_" + name,
                    "tool_input": {"name": name, "subagent_type": "be-developer", "prompt": "x"}}
        for n in ("be-developer-1", "be-developer-2", "be-developer-3"):
            self.assertEqual(run_hook(self.root, pre(n)).returncode, 0, n)
        r = run_hook(self.root, pre("be-developer-4"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("3 active be-developer workers", r.stderr)
        fe = dict(pre("fe-developer-1"), tool_input={"name": "fe-developer-1", "subagent_type": "fe-developer", "prompt": "x"})
        self.assertEqual(run_hook(self.root, fe).returncode, 0)          # another role is not counted against it

    def test_total_limit_still_applies_across_roles(self):
        self.set_limits(max_active_workers=2, max_active_per_role={})
        self.ok("wf", "start", "--level", "2", "--task", "x", env={"CLAUDE_CODE_SESSION_ID": "sess-1"})

        def pre(name):
            return {"hook_event_name": "PreToolUse", "tool_name": "Agent", "tool_use_id": "toolu_" + name,
                    "tool_input": {"name": name, "subagent_type": name, "prompt": "x"}}
        self.assertEqual(run_hook(self.root, pre("ba")).returncode, 0)
        self.assertEqual(run_hook(self.root, pre("developer")).returncode, 0)
        r = run_hook(self.root, pre("reviewer"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("2 active workers in all", r.stderr)

    def test_worker_limit_counts_only_active_named_agents(self):
        self.set_limits(max_active_workers=2)
        self.ok("wf", "start", "--level", "2", "--task", "x", env={"CLAUDE_CODE_SESSION_ID": "sess-1"})
        for name, aid in (("po", "apo-1"), ("ba", "aba-1")):
            run_hook(self.root, agent_post(name, aid))
            run_hook(self.root, {"hook_event_name": "SubagentStart", "agent_id": aid, "agent_type": name})
        pre = {"hook_event_name": "PreToolUse", "tool_name": "Agent",
               "tool_input": {"name": "developer", "subagent_type": "developer", "prompt": "x"}}
        r = run_hook(self.root, pre)
        self.assertEqual(r.returncode, 2)
        self.assertIn("limit", r.stderr.lower())
        run_hook(self.root, {"hook_event_name": "TeammateIdle", "agent_id": "apo-1", "agent_type": "po",
                             "teammate_name": "po", "team_name": "session-abcd1234"})
        self.assertEqual(run_hook(self.root, pre).returncode, 0)

    def test_spawns_sent_in_one_message_cannot_pass_the_limit_together(self):
        # Seen in a real run: three Agent calls in one message all reached PreToolUse before any had started.
        self.set_limits(max_active_workers=2)
        self.ok("wf", "start", "--level", "2", "--task", "x", env={"CLAUDE_CODE_SESSION_ID": "sess-1"})

        def pre(name):
            return {"hook_event_name": "PreToolUse", "tool_name": "Agent", "tool_use_id": "toolu_spawn_" + name,
                    "tool_input": {"name": name, "subagent_type": name, "prompt": "x"}}
        self.assertEqual(run_hook(self.root, pre("ba")).returncode, 0)
        self.assertEqual(run_hook(self.root, pre("developer")).returncode, 0)
        r = run_hook(self.root, pre("reviewer"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("starting", r.stderr)
        run_hook(self.root, agent_post("ba", "aba-1"))                 # the spawn is recorded: reservation released
        run_hook(self.root, {"hook_event_name": "TeammateIdle", "agent_id": "aba-1", "agent_type": "ba"})
        self.assertEqual(run_hook(self.root, pre("reviewer")).returncode, 0)

    def test_malformed_hook_input_never_crashes_logging(self):
        e = {"CLAUDE_PROJECT_DIR": self.root, "PATH": os.environ["PATH"]}
        r = subprocess.run([sys.executable, os.path.join(self.root, ".tidi", "scripts", "hook.py")],
                           cwd=self.root, capture_output=True, text=True, env=e, input="not json")
        self.assertEqual(r.returncode, 0)


class EventLogTest(Base):
    def test_reader_skips_malformed_lines_and_rotation_keeps_one_backup(self):
        rt = T.Runtime(self.root)
        rt.ensure_identity()
        rt.append_event({"type": "note", "n": 1})
        with open(rt.events_path, "a") as f:
            f.write("{broken\n")
        rt.append_event({"type": "note", "n": 2})
        self.assertEqual([e["n"] for e in rt.read_events() if e["type"] == "note"], [1, 2])
        rt.config["events"]["max_bytes"] = 200
        for i in range(20):
            rt.append_event({"type": "note", "n": i, "pad": "p" * 50})
        self.assertTrue(os.path.exists(rt.events_path + ".1"))
        self.assertLess(os.path.getsize(rt.events_path), 2000)

    def test_events_carry_project_and_workflow_ids(self):
        self.ok("wf", "start", "--level", "1", "--task", "bug")
        ev = events(self.root)[-1]
        ident = json.loads(self.ok("id").stdout)
        self.assertEqual(ev["project_id"], ident["project_id"])
        self.assertEqual(ev["wf"], self.state()["id"])


if __name__ == "__main__":
    unittest.main()
