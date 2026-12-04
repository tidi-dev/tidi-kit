"""Mock tests for the Codex adapter: a fake `codex` program stands in for the real CLI.

These prove the adapter's own decisions (preflight, BLOCKED handling, gate, routing). They do not prove
anything about the real Codex; that is covered by the real run recorded in docs/verification.md.
"""
import json
import os
import stat
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_tidi_local import Base, events  # noqa: E402

FAKE = r'''#!/usr/bin/env python3
import json, os, sys, time
mode = os.environ.get("FAKE_CODEX", "pass")
args = sys.argv[1:]
with open(os.environ["FAKE_CODEX_LOG"], "a") as f:
    f.write(json.dumps({"args": args, "has_key": bool(os.environ.get("OPENAI_API_KEY") or os.environ.get("CODEX_API_KEY"))}) + "\n")
if args[:1] == ["--version"]:
    print("codex-cli 0.0.0-fake"); sys.exit(0)
if args[:2] == ["login", "status"]:
    if mode == "notloggedin": print("Not logged in"); sys.exit(1)
    print("Logged in using an API key" if mode == "apikey" else "Logged in using ChatGPT"); sys.exit(0)
if args[:1] == ["exec"]:
    prompt = sys.stdin.read()
    if os.environ.get("FAKE_CODEX_PROMPT"):
        with open(os.environ["FAKE_CODEX_PROMPT"], "a") as pf:
            pf.write(prompt + "\n=====END=====\n")
    if mode == "limit": print("You've hit your usage limit. Upgrade to Pro or try again at 9pm.", file=sys.stderr); sys.exit(1)
    if mode == "sleep": time.sleep(30)
    out = args[args.index("-o") + 1]
    finding = {"id": "AUD-1", "severity": "high", "kind": "behaviour", "responsible_role": "developer", "where": "app.py:1",
               "problem": "missing validation", "expected_fix": "add it with a test"}
    row = {"requirement": "R-1", "spec": "design.md", "plan_task": "T-1", "implemented_in": "app.py", "tests": "t", "status": "ok"}
    answer = {"verdict": "PASS", "summary": "all good", "coverage": [row], "previous": [], "findings": []}
    if mode == "custom":
        answer = json.loads(os.environ["FAKE_ANSWER"])
    if mode == "fail":
        answer = {"verdict": "FAIL", "summary": "one defect", "coverage": [row],
                  "findings": [finding, dict(finding, id="AUD-2", responsible_role="po", severity="medium")]}
    if mode == "softpass":   # says PASS but lists a high finding: must not pass
        answer["findings"] = [finding]
    with open(out, "w") as f:
        f.write("this is not json" if mode == "garbage" else json.dumps(answer))
    sys.exit(0)
sys.exit(64)
'''


class CodexAuditTest(Base):
    def setUp(self):
        super().setUp()
        self.bin = os.path.join(self.tmp, "fakebin")
        os.makedirs(self.bin)
        path = os.path.join(self.bin, "codex")
        with open(path, "w") as f:
            f.write(FAKE.replace("#!/usr/bin/env python3", "#!" + sys.executable))
        os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
        self.log = os.path.join(self.tmp, "codex-calls.jsonl")
        os.makedirs(os.path.join(self.root, "plans", "p1"))
        self.ok("wf", "start", "--level", "2", "--task", "CRUD for products", "--plan-dir", "plans/p1")

    def audit(self, mode, path_prefix=True, extra_env=None, *args):
        import subprocess
        env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_")}
        env.update({"FAKE_CODEX": mode, "FAKE_CODEX_LOG": self.log,
                    "PATH": (self.bin + os.pathsep if path_prefix else "") + "/usr/bin:/bin"})
        env.update(extra_env or {})
        return subprocess.run([sys.executable, os.path.join(self.root, ".tidi", "scripts", "codex_audit.py"), *args],
                              cwd=self.root, capture_output=True, text=True, env=env)

    def gate(self):
        return self.state()["gates"].get("audit", {})

    def calls(self):
        with open(self.log) as f:
            return [json.loads(line) for line in f]

    def test_pass_sets_gate_and_runs_read_only_ephemeral_in_this_project(self):
        r = self.audit("pass")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.gate()["status"], "PASSED")
        ex = [c for c in self.calls() if c["args"][:1] == ["exec"]][0]["args"]
        self.assertEqual(ex[ex.index("-s") + 1], "read-only")
        self.assertIn("--ephemeral", ex)
        self.assertEqual(os.path.realpath(ex[ex.index("-C") + 1]), self.root)
        self.assertTrue(os.path.exists(os.path.join(self.root, "plans", "p1", "reports", "codex-audit-1.md")))

    def test_fail_routes_findings_to_the_owning_roles(self):
        r = self.audit("fail")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.gate()["status"], "FAILED")
        self.assertIn("Send to developer", r.stdout)
        self.assertIn("Send to po", r.stdout)
        ev = [e for e in events(self.root) if e["type"] == "audit"][-1]
        self.assertEqual((ev["by_role"]["developer"], ev["by_role"]["po"]), (1, 1))

    def test_pass_verdict_with_high_finding_does_not_pass(self):
        self.assertEqual(self.audit("softpass").returncode, 1)
        self.assertEqual(self.gate()["status"], "FAILED")

    def test_api_keys_never_reach_codex(self):
        fake = "-".join(["sk", "test", "not", "real", "0" * 12])        # built here: no key-shaped text in the repo
        self.audit("pass", extra_env={"OPENAI_API_KEY": fake, "CODEX_API_KEY": "x"})
        self.assertTrue(self.calls())
        self.assertFalse(any(c["has_key"] for c in self.calls()))

    def test_blocked_when_not_installed_not_logged_in_or_api_key_login(self):
        for mode, prefix, needle in (("pass", False, "not installed"), ("notloggedin", True, "not logged in"),
                                     ("apikey", True, "never bills an api key")):
            with self.subTest(mode=mode, prefix=prefix):
                self.ok("wf", "stop")
                self.ok("wf", "start", "--level", "2", "--task", "x", "--plan-dir", "plans/p1")
                r = self.audit(mode, path_prefix=prefix)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertEqual(self.gate()["status"], "BLOCKED")
                self.assertIn(needle, (r.stdout + self.gate()["evidence"]).lower())

    def test_blocked_on_usage_limit_garbage_and_timeout(self):
        cfg = os.path.join(self.root, ".tidi", "config.json")
        with open(cfg) as f:
            c = json.load(f)
        c["limits"].update(codex_timeout_sec=2, audit_rounds=9)
        with open(cfg, "w") as f:
            json.dump(c, f)
        for mode, needle in (("limit", "usage limit"), ("garbage", "expected shape"), ("sleep", "did not finish")):
            with self.subTest(mode=mode):
                r = self.audit(mode)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertEqual(self.gate()["status"], "BLOCKED")
                self.assertIn(needle, r.stdout.lower())
        # A run that hangs leaves Codex's own output on disk (a real hang once left nothing to diagnose).
        logs = [n for _, _, names in os.walk(os.path.join(self.root, ".tidi", "runtime", "workflows")) for n in names
                if n.startswith("codex-") and n.endswith(".log")]
        self.assertTrue(logs)

    def test_audit_round_limit_stops_reruns(self):
        with open(os.path.join(self.root, ".tidi", "config.json")) as f:
            limit = json.load(f)["limits"]["audit_rounds"]
        for _ in range(limit):
            self.assertEqual(self.audit("fail").returncode, 1)
        self.assertEqual(self.audit("fail").returncode, 3)           # the limit: no further Codex run

    def test_code_change_after_pass_makes_audit_stale(self):
        self.audit("pass")
        with open(os.path.join(self.root, "app.py"), "a") as f:
            f.write("x = 1\n")
        self.cli("gate", "check")
        self.assertEqual(self.gate()["status"], "STALE")

    def test_dry_run_runs_nothing(self):
        r = self.audit("pass", True, None, "--dry-run")
        self.assertEqual(r.returncode, 0)
        self.assertIn("CRUD for products", r.stdout)
        self.assertFalse(os.path.exists(self.log))

    # ---- audit policy, follow-up rounds, accepting findings, extending rounds --------------------------
    def answer(self, findings=(), previous=(), coverage=None, verdict="FAIL"):
        row = {"requirement": "R-1", "spec": "design.md", "plan_task": "T-1", "implemented_in": "app.py",
               "tests": "t", "status": "ok"}
        return json.dumps({"verdict": verdict, "summary": "s", "coverage": coverage or [row],
                           "previous": list(previous), "findings": list(findings)})

    def finding(self, severity, kind, role="developer", where="app.py:1", problem="p"):
        return {"id": "X", "severity": severity, "kind": kind, "responsible_role": role, "where": where,
                "problem": problem, "expected_fix": "fix it"}

    def run_audit(self, **kw):
        self.prompts = os.path.join(self.tmp, "prompts.txt")
        return self.audit("custom", extra_env={"FAKE_ANSWER": self.answer(**kw), "FAKE_CODEX_PROMPT": self.prompts})

    def registry(self):
        return self.state()["audit"]["findings"]

    def last_prompt(self):
        with open(self.prompts) as f:
            return f.read().split("=====END=====")[-2]

    def test_first_audit_blocks_only_behaviour_and_security(self):
        r = self.run_audit(findings=[
            self.finding("medium", "behaviour", "be-developer"), self.finding("medium", "test-depth"),
            self.finding("low", "behaviour"), self.finding("medium", "plan-wording", "ba"),
            self.finding("medium", "security", "be-developer")])
        self.assertEqual(r.returncode, 1, r.stdout)
        st = {i: f["state"] for i, f in self.registry().items()}
        self.assertEqual(st, {"AUD-1": "open", "AUD-2": "advisory", "AUD-3": "advisory", "AUD-4": "advisory",
                              "AUD-5": "open"})
        self.assertIn("advisory (does not block) AUD-2", r.stdout)
        self.assertIn("Send to be-developer", r.stdout)
        self.assertNotIn("Send to ba", r.stdout)                  # a plan-wording note is not a must-fix
        self.assertIn("fix the CLASS", r.stdout)

    def test_design_level_never_blocks_and_is_listed_for_the_user_to_decide(self):
        r = self.run_audit(findings=[self.finding("high", "design-level", "po"), self.finding("high", "behaviour")])
        self.assertEqual(r.returncode, 1, r.stdout)
        st = {i: f["state"] for i, f in self.registry().items()}
        self.assertEqual(st, {"AUD-1": "advisory", "AUD-2": "open"})
        self.assertIn("Needs your decision", r.stdout)
        self.assertIn("AUD-1 [high]", r.stdout)
        self.assertNotIn("Send to po", r.stdout)
        self.assertNotIn("advisory (does not block) AUD-1", r.stdout)        # listed once, under the decision heading

    def test_audit_gate_is_running_while_codex_works_and_prompt_names_the_scope_file(self):
        r = self.run_audit(findings=[])
        self.assertEqual(r.returncode, 0, r.stdout)
        gate_events = [e for e in events(self.root) if e.get("type") == "gate" and e.get("gate") == "audit"]
        self.assertEqual([e["status"] for e in gate_events], ["RUNNING", "PASSED"])
        self.assertIn("BLUEPRINT.md", self.last_prompt())
        self.assertIn("design-level", self.last_prompt())

    def test_test_depth_and_plan_wording_never_block_whatever_their_severity(self):
        r = self.run_audit(findings=[self.finding("high", "test-depth"), self.finding("critical", "plan-wording", "ba")])
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual({f["state"] for f in self.registry().values()}, {"advisory"})
        self.assertEqual(self.gate()["status"], "PASSED")

    def test_the_workflows_own_reports_are_not_listed_as_changes(self):
        self.run_audit(findings=[self.finding("high", "behaviour")])
        self.assertTrue(os.path.exists(os.path.join(self.root, "plans", "p1", "reports", "codex-audit-1.md")))
        with open(os.path.join(self.root, "fixed_it.py"), "w") as f:
            f.write("x = 1\n")
        self.run_audit(previous=[{"id": "AUD-1", "status": "fixed", "note": "ok"}], verdict="PASS")
        line = self.last_prompt().split("Changed since the last audit")[1].split("\n")[0]
        self.assertIn("fixed_it.py", line)
        self.assertNotIn("codex-audit-1.md", line)

    def test_codex_fail_verdict_with_only_advisory_findings_passes_and_says_so(self):
        r = self.run_audit(findings=[self.finding("medium", "test-depth"), self.finding("low", "behaviour")],
                           coverage=[{"requirement": "R-1", "spec": "d", "plan_task": "t", "implemented_in": "a",
                                      "tests": "thin", "status": "tests-thin"}], verdict="FAIL")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.gate()["status"], "PASSED")
        self.assertIn("Codex's own verdict was FAIL", r.stdout)

    def test_an_undelivered_or_misread_requirement_blocks(self):
        for status in ("gap", "misread"):
            with self.subTest(status=status):
                self.ok("wf", "stop")
                self.ok("wf", "start", "--level", "2", "--task", "x", "--plan-dir", "plans/p1")
                r = self.run_audit(coverage=[{"requirement": "R-2", "spec": "d", "plan_task": "t",
                                              "implemented_in": "", "tests": "", "status": status}])
                self.assertEqual(r.returncode, 1, r.stdout)

    def test_follow_up_gets_previous_findings_changed_files_and_keeps_ids(self):
        r1 = self.run_audit(findings=[self.finding("high", "behaviour", "be-developer", problem="detail page"),
                                      self.finding("medium", "behaviour", "fe-developer", problem="overflow")])
        self.assertEqual(r1.returncode, 1)
        first = self.last_prompt()
        self.assertIn("THIS IS THE FIRST AUDIT", first)
        self.assertIn("exhaustive", first)
        self.assertNotIn("FOLLOW-UP", first)
        with open(os.path.join(self.root, "fixed_it.py"), "w") as f:
            f.write("x = 1\n")
        r2 = self.run_audit(previous=[{"id": "AUD-1", "status": "fixed", "note": "ok at app.py:1"},
                                      {"id": "AUD-2", "status": "not_fixed", "note": "still overflows"}],
                            findings=[self.finding("medium", "behaviour", problem="new medium"),
                                      self.finding("high", "security", problem="new high")])
        self.assertEqual(r2.returncode, 1, r2.stdout)
        second = self.last_prompt()
        self.assertIn("FOLLOW-UP AUDIT 2", second)
        self.assertIn("AUD-1 [high, behaviour]", second)
        self.assertIn("AUD-2 [medium, behaviour]", second)
        self.assertIn("fixed_it.py", second.split("Changed since the last audit")[1].split("\n")[0])
        self.assertNotIn("CHECK THE WHOLE CHAIN", second)
        reg = self.registry()
        self.assertEqual({i: f["state"] for i, f in reg.items()},
                         {"AUD-1": "fixed", "AUD-2": "open", "AUD-3": "advisory", "AUD-4": "open"})
        self.assertIn("still overflows", reg["AUD-2"]["note"])
        self.assertIn("Send to fe-developer", r2.stdout)          # the unfixed finding is sent again
        self.assertIn("AUD-4", r2.stdout)

    def test_follow_up_with_everything_fixed_passes(self):
        self.run_audit(findings=[self.finding("high", "behaviour")])
        r = self.run_audit(previous=[{"id": "AUD-1", "status": "fixed", "note": "done"}], verdict="PASS")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.gate()["status"], "PASSED")
        self.assertIn("follow-up", r.stdout)

    def test_a_finding_the_audit_does_not_mention_again_stays_open(self):
        self.run_audit(findings=[self.finding("high", "behaviour")])
        r = self.run_audit(previous=[], verdict="PASS")
        self.assertEqual(r.returncode, 1)
        self.assertIn("treated as still open", self.registry()["AUD-1"]["note"])

    def test_default_is_two_audit_rounds_and_the_user_decides_what_happens_next(self):
        self.run_audit(findings=[self.finding("high", "behaviour")])
        r = self.run_audit(previous=[{"id": "AUD-1", "status": "not_fixed", "note": "no"}])
        self.assertIn("last allowed audit round (2)", r.stdout)
        r = self.run_audit()
        self.assertEqual(r.returncode, 3)
        self.assertIn("tidi audit accept", r.stdout)
        self.assertIn("tidi round extend audit", r.stdout)

    def test_user_can_accept_the_open_findings_and_close_with_a_recorded_waiver(self):
        self.run_audit(findings=[self.finding("high", "behaviour"), self.finding("high", "security")])
        self.assertNotEqual(self.cli("audit", "accept", "--all", "--reason", "x").returncode, 0)       # not by the user
        self.assertNotEqual(self.cli("audit", "accept", "--all", "--by", "user").returncode, 0)        # no reason
        self.assertNotEqual(self.cli("audit", "accept", "--findings", "AUD-9", "--by", "user", "--reason", "x").returncode, 0)
        self.assertNotEqual(self.cli("gate", "set", "audit", "ACCEPTED", "--by", "user").returncode, 0)
        r = self.cli("audit", "accept", "--findings", "AUD-1", "--by", "user", "--reason", "known gap")
        self.assertEqual(r.returncode, 1)                          # AUD-2 is still open: the gate does not move
        self.assertEqual(self.gate()["status"], "FAILED")
        r = self.ok("audit", "accept", "--all", "--by", "user", "--reason", "user: ship it, I accept AUD-2")
        self.assertIn("ACCEPTED (not PASSED)", r.stdout)
        self.assertEqual(self.gate()["status"], "ACCEPTED")
        self.assertIn("AUD-1", self.gate()["evidence"])
        self.assertIn("audit ACCEPTED", self.ok("status").stdout)
        self.assertTrue(any(e["type"] == "audit_accept" for e in events(self.root)))
        self.assertIn("accepted 2", self.ok("status").stdout)
        with open(os.path.join(self.root, "app.py"), "a") as f:           # new code after the waiver: not covered by it
            f.write("y = 2\n")
        self.cli("gate", "check")
        self.assertEqual(self.gate()["status"], "STALE")

    def test_nothing_can_be_accepted_when_codex_did_not_run(self):
        self.audit("notloggedin")
        r = self.cli("audit", "accept", "--all", "--by", "user", "--reason", "x")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("BLOCKED", r.stderr)

    def test_the_user_can_extend_the_round_limit_by_command_not_by_editing_config(self):
        self.run_audit(findings=[self.finding("high", "behaviour")])
        self.run_audit(previous=[{"id": "AUD-1", "status": "not_fixed", "note": "no"}])
        self.assertEqual(self.run_audit().returncode, 3)
        self.assertNotEqual(self.cli("round", "extend", "audit", "--reason", "x").returncode, 0)       # not by the user
        self.assertNotEqual(self.cli("round", "extend", "audit", "--by", "user").returncode, 0)        # no reason
        self.ok("round", "extend", "audit", "--by", "user", "--reason", "one more try")
        self.assertIn("audit 2/3", self.ok("status").stdout)
        r = self.run_audit(previous=[{"id": "AUD-1", "status": "fixed", "note": "now"}], verdict="PASS")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(any(e["type"] == "round" and e.get("action") == "extend" for e in events(self.root)))

    def test_project_without_a_commit_gets_a_snapshot_based_change_list(self):
        st = self.state()
        st["base_rev"] = ""
        self.assertTrue(os.path.exists(os.path.join(self.root, ".tidi", "runtime", "workflows", st["id"], "base-files.json")))
        path = os.path.join(self.root, ".tidi", "runtime", "workflows", st["id"], "state.json")
        with open(path, "w") as f:
            json.dump(st, f)
        with open(os.path.join(self.root, "feature.py"), "w") as f:
            f.write("a = 1\n")
        with open(os.path.join(self.root, "app.py"), "a") as f:
            f.write("b = 2\n")
        r = self.audit("pass", True, None, "--dry-run")
        self.assertIn("no commit when the work started", r.stdout)
        line = [l for l in r.stdout.splitlines() if "Changed since the workflow started" in l][0]
        self.assertIn("added feature.py", line)
        self.assertIn("modified app.py", line)

    def test_output_schema_follows_the_strict_structured_output_rules(self):
        """Codex's structured output wants every object closed (additionalProperties false) and every property required."""
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
        import codex_audit

        def walk(node, path="schema"):
            if isinstance(node, dict):
                if node.get("type") == "object":
                    self.assertIs(node.get("additionalProperties"), False, path)
                    self.assertEqual(sorted(node.get("required", [])), sorted(node["properties"]), path)
                for k, v in node.items():
                    walk(v, f"{path}.{k}")
            elif isinstance(node, list):
                for i, v in enumerate(node):
                    walk(v, f"{path}[{i}]")
        walk(codex_audit.SCHEMA)
        self.assertEqual(codex_audit.SCHEMA["properties"]["findings"]["items"]["properties"]["kind"]["enum"],
                         ["behaviour", "security", "test-depth", "plan-wording", "design-level"])


if __name__ == "__main__":
    unittest.main()
