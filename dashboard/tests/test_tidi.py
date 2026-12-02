"""Dashboard tests: real files in temporary folders, no AI, nothing outside the temp folder.

Run from the repo root:  python3 -m unittest discover -s dashboard/tests -v
"""
import importlib.machinery
import importlib.util
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TIDI = os.path.join(os.path.dirname(HERE), "tidi")
KIT = os.path.dirname(os.path.dirname(HERE))
loader = importlib.machinery.SourceFileLoader("tidi_dash", TIDI)
spec = importlib.util.spec_from_loader("tidi_dash", loader)
dash = importlib.util.module_from_spec(spec)
loader.exec_module(dash)

SECRET_BODY = "the full private message body about customer invoices"


def load(path):
    with open(path) as f:
        return json.load(f)


def tree(root):
    out = {}
    for base, _, names in os.walk(root):
        for n in names:
            p = os.path.join(base, n)
            st = os.stat(p)
            with open(p, "rb") as f:
                out[os.path.relpath(p, root)] = (f.read(), st.st_mtime_ns)
    return out


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="tidi-dash-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.home = os.path.join(self.tmp, "home")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_")}
        self.env.update(TIDI_HOME=self.home, NO_COLOR="1", COLUMNS="140")

    def project(self, rel, wf=True, messages=()):
        """A project with the kit's real scripts and a ledger written by the kit itself."""
        root = os.path.join(self.tmp, rel)
        os.makedirs(os.path.join(root, ".tidi"))
        shutil.copy(os.path.join(KIT, ".tidi", "config.json"), os.path.join(root, ".tidi", "config.json"))
        shutil.copytree(os.path.join(KIT, ".tidi", "scripts"), os.path.join(root, ".tidi", "scripts"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        subprocess.run(["git", "init", "-q", "."], cwd=root, check=True)
        self.local(root, "init")
        if wf:
            self.local(root, "wf", "start", "--level", "2", "--task", f"task of {rel}", "--roster", "po,ba")
            wf_id = load(os.path.join(root, ".tidi", "runtime", "active.json"))["id"]
            for i, (frm, to, ref) in enumerate(messages):
                self.event(root, {"type": "message", "state": "sent", "wf": wf_id, "ts": time.time() + i, "from": frm,
                                  "to": to, "tool_use_id": f"t{i}", "ref": ref, "preview": SECRET_BODY})
        return root

    def local(self, root, *args):
        r = subprocess.run([sys.executable, os.path.join(root, ".tidi", "scripts", "tidi_local.py"), *args],
                           cwd=root, capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def event(self, root, e):
        with open(os.path.join(root, ".tidi", "runtime", "events.jsonl"), "a") as f:
            f.write(json.dumps(e) + "\n")

    def tidi(self, *args, cwd=None, ok=True):
        r = subprocess.run([sys.executable, TIDI, *args], cwd=cwd or self.tmp, capture_output=True, text=True, env=self.env)
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r


class RegistryTest(Base):
    def test_add_list_remove_and_file_is_private(self):
        a = self.project("a/shop")
        self.assertIn("registered", self.tidi("projects", "add", a).stdout)
        self.assertIn("already registered", self.tidi("projects", "add", a).stdout)
        path = os.path.join(self.home, "projects.json")
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
        self.assertIn(a, self.tidi("projects").stdout)
        before = tree(a)
        self.assertIn("were not touched", self.tidi("projects", "remove", a).stdout)
        self.assertEqual(tree(a), before)
        self.assertIn("No project is registered", self.tidi("projects").stdout)

    def test_only_registered_projects_are_listed_and_nothing_is_scanned(self):
        a = self.project("a/shop")
        self.project("b/shop")                      # exists on disk, never registered
        self.tidi("projects", "add", a)
        out = self.tidi("watch", "--all", "--once").stdout
        self.assertIn("shop", out)
        self.assertEqual(out.count("task of"), 0)
        self.assertNotIn(os.path.join(self.tmp, "b"), self.tidi("projects").stdout)

    def test_same_name_projects_need_an_exact_selector(self):
        a, b = self.project("a/shop"), self.project("b/shop")
        self.tidi("projects", "add", a)
        self.tidi("projects", "add", b)
        r = self.tidi("status", "shop", ok=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("matches 2 projects", r.stderr)
        self.assertIn("task of a/shop", self.tidi("status", a).stdout)
        self.assertIn("task of b/shop", self.tidi("status", b).stdout)

    def test_not_a_project_is_refused(self):
        os.makedirs(os.path.join(self.tmp, "plain"))
        self.assertNotEqual(self.tidi("projects", "add", os.path.join(self.tmp, "plain"), ok=False).returncode, 0)
        self.assertNotEqual(self.tidi("status", cwd=os.path.join(self.tmp, "plain"), ok=False).returncode, 0)


class ViewTest(Base):
    def test_detail_shows_only_that_projects_messages(self):
        a = self.project("a/shop", messages=[("po", "ba", "PLAN_READY | plan v1 | A-ONLY")])
        b = self.project("b/shop", messages=[("po", "ba", "PLAN_READY | plan v1 | B-ONLY")])
        out_a, out_b = self.tidi("status", a).stdout, self.tidi("messages", b).stdout
        self.assertIn("A-ONLY", out_a)
        self.assertNotIn("B-ONLY", out_a)
        self.assertIn("B-ONLY", out_b)
        self.assertNotIn("A-ONLY", out_b)

    def test_overview_never_shows_message_text(self):
        a = self.project("a/shop", messages=[("po", "ba", "PLAN_READY | plan v1 | A-ONLY")])
        b = self.project("b/other", messages=[("ba", "po", "CHANGES_REQUIRED | BA-1 | B-ONLY")])
        self.tidi("projects", "add", a)
        self.tidi("projects", "add", b)
        out = self.tidi("watch", "--all", "--once").stdout
        for word in ("A-ONLY", "B-ONLY", "PLAN_READY", "CHANGES_REQUIRED", SECRET_BODY):
            self.assertNotIn(word, out)
        self.assertIn("shop", out)
        self.assertIn("other", out)

    def test_message_body_is_never_printed_only_the_first_line(self):
        a = self.project("a/shop", messages=[("po", "ba", "PLAN_READY | plan v1")])
        for cmd in (("status", a), ("messages", a), ("watch", a, "--once")):
            self.assertNotIn(SECRET_BODY, self.tidi(*cmd).stdout)

    def test_states_are_only_what_was_observed(self):
        a = self.project("a/shop", messages=[("po", "ba", "PLAN_READY | v1"), ("ba", "po", "CHANGES_REQUIRED | BA-1")])
        wf = load(os.path.join(a, ".tidi", "runtime", "active.json"))["id"]
        self.event(a, {"type": "message", "state": "attempted", "wf": wf, "ts": time.time() + 5, "from": "po", "to": "ba",
                       "tool_use_id": "pending", "ref": "ACK | BA-1"})
        self.event(a, {"type": "violation", "wf": wf, "ts": time.time() + 6, "from": "po", "to": "stranger"})
        out = self.tidi("messages", a).stdout.splitlines()
        self.assertTrue(out[0].split()[1] == "answered" and "PLAN_READY" in out[0])
        self.assertTrue(out[1].split()[1] == "sent" and "CHANGES_REQUIRED" in out[1])
        self.assertTrue(out[2].split()[1] == "attempted")
        self.assertTrue(out[3].split()[1] == "BLOCKED" and "stranger" in out[3])
        self.assertNotIn("delivered", " ".join(out).lower())
        self.assertNotIn("read ", " ".join(out).lower())

    def test_real_gate_and_agent_state_and_no_invented_values(self):
        a = self.project("a/shop")
        self.local(a, "run-tests", "--", sys.executable, "-c", "print('ok')")
        out = self.tidi("status", a).stdout
        self.assertIn("tests PASSED", out)
        self.assertIn("plan PENDING", out)
        self.assertIn("none yet", out)                                  # no agent was spawned: none is shown
        self.assertIn("configured for this level, not started: po, ba", out)
        self.assertIn("Claude process memory: UNAVAILABLE", out)        # unknown stays unknown
        self.assertIn("1/6 gates passed", out)

    def test_views_do_not_write_into_the_project(self):
        a = self.project("a/shop", messages=[("po", "ba", "PLAN_READY | v1")])
        self.tidi("projects", "add", a)
        before = tree(a)
        for cmd in (("status", a), ("messages", a), ("watch", a, "--once"), ("watch", "--all", "--once"), ("projects",)):
            self.tidi(*cmd)
        self.assertEqual(tree(a), before)

    def test_missing_unused_stale_and_newer_schema_are_reported_not_guessed(self):
        gone = self.project("gone/shop", wf=False)
        self.tidi("projects", "add", gone)
        shutil.rmtree(gone)
        self.assertIn("MISSING", self.tidi("watch", "--all", "--once").stdout)
        fresh = self.project("fresh/shop", wf=False)
        self.assertIn("no workflow has run here yet", self.tidi("status", fresh).stdout)
        moved = os.path.join(self.tmp, "moved")
        shutil.copytree(self.project("orig/shop"), moved)
        self.assertIn("STALE IDENTITY", self.tidi("status", moved).stdout)
        newer = self.project("newer/shop")
        p = os.path.join(newer, ".tidi", "runtime", "identity.json")
        ident = load(p)
        ident["schema"] = 99
        with open(p, "w") as f:
            json.dump(ident, f)
        self.assertIn("UNAVAILABLE", self.tidi("status", newer).stdout)

    def test_demo_is_labelled_as_sample(self):
        out = self.tidi("demo").stdout
        self.assertEqual(out.count("SAMPLE SCREEN: every value below is invented"), 2)
        self.assertIn("SAMPLE-product-service", out)


class TailTest(Base):
    def write(self, path, lines, mode="a"):
        with open(path, mode) as f:
            f.write("".join(lines))

    def test_bad_lines_partial_writes_rotation_and_truncation(self):
        path = os.path.join(self.tmp, "events.jsonl")
        self.write(path, ['{"n": 1}\n', "not json\n", '[1, 2]\n', '{"n": 2}\n', '{"n": 3'])
        t = dash.Tail(path)
        self.assertEqual([e["n"] for e in t.poll()], [1, 2])
        self.assertEqual(t.bad, 1)
        self.write(path, ['}\n', '{"n": 4}\n'])                         # the partial line is completed
        self.assertEqual([e["n"] for e in t.poll()], [1, 2, 3, 4])
        os.rename(path, path + ".1")                                    # rotation: new file, new inode
        self.write(path, ['{"n": 5}\n', '{"n": 55}\n'])
        self.assertEqual([e["n"] for e in t.poll()][-1], 55)
        self.write(path, ['{"n": 6}\n'], mode="w")                      # truncation (the file got shorter)
        self.assertEqual([e["n"] for e in t.poll()][-1], 6)
        os.remove(path)
        t.poll()                                                        # a missing file is not an error

    def test_first_read_includes_the_rotated_file(self):
        path = os.path.join(self.tmp, "events.jsonl")
        self.write(path + ".1", ['{"n": 1}\n'])
        self.write(path, ['{"n": 2}\n'])
        self.assertEqual([e["n"] for e in dash.Tail(path).poll()], [1, 2])

    def test_memory_is_bounded(self):
        path = os.path.join(self.tmp, "events.jsonl")
        self.write(path, [json.dumps({"n": i}) + "\n" for i in range(5000)])
        self.assertEqual(len(dash.Tail(path, keep=400).poll()), 400)

    def test_wide_and_long_text_fits_the_column(self):
        for text in ("日本語のメッセージ " * 10, "x" * 500, "é" * 80, ""):
            self.assertEqual(dash.width(dash.fit(text, 30)), 30)


class InstallScriptTest(Base):
    def run_script(self, *args, path=None):
        env = dict(self.env, HOME=os.path.join(self.tmp, "fakehome"), PATH=path or self.env["PATH"])
        return subprocess.run(["bash", os.path.join(os.path.dirname(HERE), "install-dashboard.sh"), *args],
                              capture_output=True, text=True, env=env)

    def test_install_dry_run_reinstall_and_uninstall_in_a_private_prefix(self):
        prefix = os.path.join(self.tmp, "prefix")
        dest = os.path.join(prefix, "bin", "tidi")
        self.assertEqual(self.run_script("--dry-run", "--prefix", prefix).returncode, 0)
        self.assertFalse(os.path.exists(dest))
        self.assertEqual(self.run_script("--prefix", prefix).returncode, 0)
        self.assertTrue(os.access(dest, os.X_OK))
        self.assertIn("Already installed", self.run_script("--prefix", prefix).stdout)
        self.assertEqual(self.run_script("--uninstall", "--prefix", prefix).returncode, 0)
        self.assertFalse(os.path.exists(dest))

    def test_never_overwrites_a_different_tidi(self):
        prefix = os.path.join(self.tmp, "prefix")
        os.makedirs(os.path.join(prefix, "bin"))
        dest = os.path.join(prefix, "bin", "tidi")
        with open(dest, "w") as f:
            f.write("#!/bin/sh\necho someone else's tool\n")
        os.chmod(dest, 0o755)
        r = self.run_script("--prefix", prefix)
        self.assertNotEqual(r.returncode, 0)
        with open(dest) as f:
            self.assertIn("someone else", f.read())
        self.assertNotEqual(self.run_script("--uninstall", "--prefix", prefix).returncode, 0)
        self.assertTrue(os.path.exists(dest))
        other = os.path.join(self.tmp, "elsewhere")                    # a foreign `tidi` earlier on PATH
        r = self.run_script("--prefix", other, path=os.path.join(prefix, "bin") + os.pathsep + self.env["PATH"])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Another command named 'tidi'", r.stderr)
        self.assertFalse(os.path.exists(os.path.join(other, "bin", "tidi")))


if __name__ == "__main__":
    unittest.main()
