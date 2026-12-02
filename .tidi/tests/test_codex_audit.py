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
    sys.stdin.read()
    if mode == "limit": print("You've hit your usage limit. Upgrade to Pro or try again at 9pm.", file=sys.stderr); sys.exit(1)
    if mode == "sleep": time.sleep(30)
    out = args[args.index("-o") + 1]
    finding = {"id": "AUD-1", "severity": "high", "responsible_role": "developer", "where": "app.py:1",
               "problem": "missing validation", "expected_fix": "add it with a test"}
    row = {"requirement": "R-1", "spec": "design.md", "plan_task": "T-1", "implemented_in": "app.py", "tests": "t", "status": "ok"}
    answer = {"verdict": "PASS", "summary": "all good", "coverage": [row], "findings": []}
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


if __name__ == "__main__":
    unittest.main()
