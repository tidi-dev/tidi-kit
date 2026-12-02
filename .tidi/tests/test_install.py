"""Installer tests: real file operations in temporary folders, no AI.

Run from the repo root:  python3 -m unittest discover -s .tidi/tests -v
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOOK = ".tidi/scripts/hook.py"


def sh(*args, cwd=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_")}
    return subprocess.run(list(args), cwd=cwd, capture_output=True, text=True, env=env)


def tree(root):
    out = {}
    for base, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d != ".git"]
        for n in names:
            p = os.path.join(base, n)
            with open(p, "rb") as f:
                out[os.path.relpath(p, root)] = f.read()
    return out


class InstallTest(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="tidi-install-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        # A private copy of the kit, so update tests can change "the master" safely.
        self.kit = os.path.join(self.tmp, "kit")
        shutil.copytree(KIT, self.kit, ignore=shutil.ignore_patterns(".git", "plans", "agent", "runtime", "__pycache__",
                                                                     "prompt.txt", "runtime-archive", "backups"))
        self.a = self.project("a/shop")
        self.b = self.project("b/shop")

    def project(self, rel):
        root = os.path.join(self.tmp, rel)
        os.makedirs(os.path.join(root, "src"))
        sh("git", "init", "-q", ".", cwd=root)
        with open(os.path.join(root, "src", "app.py"), "w") as f:
            f.write("print('mine')\n")
        with open(os.path.join(root, "CLAUDE.md"), "w") as f:
            f.write("# my rules\n")
        return root

    def run_install(self, target, *flags):
        r = sh("bash", os.path.join(self.kit, "install.sh"), *flags, target)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def settings(self, root):
        with open(os.path.join(root, ".claude", "settings.json")) as f:
            return json.load(f)

    def hook_count(self, root):
        return json.dumps(self.settings(root)).count(HOOK)

    def test_dry_run_changes_nothing(self):
        before = tree(self.a)
        out = self.run_install(self.a, "--dry-run")
        self.assertIn("(dry run)", out)
        self.assertEqual(tree(self.a), before)

    def test_install_copies_kit_but_never_runtime_tests_or_local_files(self):
        os.makedirs(os.path.join(self.kit, ".tidi", "runtime"))
        with open(os.path.join(self.kit, ".tidi", "runtime", "identity.json"), "w") as f:
            f.write('{"project_id": "MASTER", "root": "/nowhere"}')
        with open(os.path.join(self.kit, ".claude", "settings.local.json"), "w") as f:
            f.write("{}")
        self.run_install(self.a)
        for rel in (".claude/skills/orc/SKILL.md", ".claude/agents/po.md", HOOK, ".tidi/config.json", ".tidi/KIT_VERSION"):
            self.assertTrue(os.path.isfile(os.path.join(self.a, rel)), rel)
        for rel in (".tidi/tests", ".claude/settings.local.json", ".claude/.prompt", "install.sh", "README.md"):
            self.assertFalse(os.path.exists(os.path.join(self.a, rel)), rel)
        with open(os.path.join(self.a, ".tidi", "runtime", "identity.json")) as f:
            ident = json.load(f)
        self.assertNotEqual(ident["project_id"], "MASTER")
        self.assertEqual(ident["root"], self.a)
        with open(os.path.join(self.a, "src", "app.py")) as f:
            self.assertEqual(f.read(), "print('mine')\n")
        with open(os.path.join(self.a, ".gitignore")) as f:
            gi = f.read()
        self.assertIn(".claude/", gi)
        self.assertIn(".tidi/", gi)

    def test_nothing_in_the_copy_points_back_at_the_kit(self):
        self.run_install(self.a)
        for rel, data in tree(self.a).items():
            self.assertNotIn(self.kit.encode(), data, rel)
        self.assertFalse([p for p in tree(self.a) if os.path.islink(os.path.join(self.a, p))])

    def test_existing_files_and_settings_are_preserved_and_merged(self):
        os.makedirs(os.path.join(self.a, ".claude", "agents"))
        with open(os.path.join(self.a, ".claude", "agents", "po.md"), "w") as f:
            f.write("my own po\n")
        mine = {"permissions": {"deny": ["Read(secrets/**)"], "allow": ["Bash(make test)"]},
                "env": {"MY_VAR": "1"}, "statusLine": {"type": "command", "command": "my-status"},
                "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "my-guard"}]}]}}
        with open(os.path.join(self.a, ".claude", "settings.json"), "w") as f:
            json.dump(mine, f)
        out = self.run_install(self.a)
        with open(os.path.join(self.a, ".claude", "agents", "po.md")) as f:
            self.assertEqual(f.read(), "my own po\n")
        self.assertIn(".claude/agents/po.md (differs from the kit; yours is kept)", out)
        s = self.settings(self.a)
        self.assertEqual(s["statusLine"], mine["statusLine"])
        self.assertEqual(s["env"]["MY_VAR"], "1")
        self.assertEqual(s["env"]["CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS"], "1")
        self.assertIn("Read(secrets/**)", s["permissions"]["deny"])
        self.assertIn("ListAgents", s["permissions"]["deny"])
        self.assertEqual(s["permissions"]["allow"], ["Bash(make test)"])
        self.assertEqual(s["crossSessionInbound"], "refuse")
        cmds = [h["command"] for e in s["hooks"]["PreToolUse"] for h in e["hooks"]]
        self.assertEqual(cmds[0], "my-guard")
        self.assertTrue(any(HOOK in c for c in cmds))
        backups = os.listdir(os.path.join(self.a, ".tidi", "backups"))
        with open(os.path.join(self.a, ".tidi", "backups", backups[0], "files", ".claude", "settings.json")) as f:
            self.assertEqual(json.load(f), mine)

    def test_settings_conflicts_are_reported_not_overwritten(self):
        os.makedirs(os.path.join(self.a, ".claude"))
        with open(os.path.join(self.a, ".claude", "settings.json"), "w") as f:
            json.dump({"crossSessionInbound": "allow", "env": {"CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "0"}}, f)
        out = self.run_install(self.a)
        self.assertEqual(out.count("CONFLICT"), 2)
        s = self.settings(self.a)
        self.assertEqual((s["crossSessionInbound"], s["env"]["CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS"]), ("allow", "0"))

    def test_single_value_permission_settings_merge_and_repeat(self):
        # Found in a real repeat install: a true/false permission switch crashed the list merge.
        p = os.path.join(self.kit, ".claude", "settings.json")
        with open(p) as f:
            kit = json.load(f)
        kit["permissions"]["blockWritesOutsideWorkingDirectories"] = True
        with open(p, "w") as f:
            json.dump(kit, f)
        os.makedirs(os.path.join(self.a, ".claude"))
        with open(os.path.join(self.a, ".claude", "settings.json"), "w") as f:
            json.dump({"permissions": {"defaultMode": "plan"}}, f)
        self.run_install(self.a)
        self.run_install(self.a)                                        # the repeat must not crash
        s = self.settings(self.a)["permissions"]
        self.assertEqual((s["defaultMode"], s["blockWritesOutsideWorkingDirectories"]), ("plan", True))
        os.makedirs(os.path.join(self.b, ".claude"), exist_ok=True)
        with open(os.path.join(self.b, ".claude", "settings.json"), "w") as f:
            json.dump({"permissions": {"blockWritesOutsideWorkingDirectories": False}}, f)
        out = self.run_install(self.b)
        self.assertIn("CONFLICT", out)
        self.assertFalse(self.settings(self.b)["permissions"]["blockWritesOutsideWorkingDirectories"])
        self.run_install(self.a, "--uninstall")
        self.assertEqual(self.settings(self.a), {"permissions": {"defaultMode": "plan"}})

    def test_repeat_install_is_idempotent(self):
        self.run_install(self.a)
        first, hooks = tree(self.a), self.hook_count(self.a)
        out = self.run_install(self.a)
        self.assertIn("copied: 0 files", out)
        after = tree(self.a)
        changed = sorted(k for k in set(first) | set(after) if first.get(k) != after.get(k))
        self.assertEqual([c for c in changed if "install-manifest" not in c and "KIT_VERSION" not in c and ".lock" not in c], [])
        self.assertEqual(self.hook_count(self.a), hooks)

    def test_two_projects_with_the_same_folder_name_are_independent(self):
        self.run_install(self.a)
        self.run_install(self.b)
        ids = []
        for root in (self.a, self.b):
            with open(os.path.join(root, ".tidi", "runtime", "identity.json")) as f:
                ids.append(json.load(f)["project_id"])
        self.assertNotEqual(ids[0], ids[1])
        with open(os.path.join(self.a, ".tidi", "config.json")) as f:
            cfg = json.load(f)
        cfg["roles"]["developer"]["model"] = "haiku"
        with open(os.path.join(self.a, ".tidi", "config.json"), "w") as f:
            json.dump(cfg, f)
        with open(os.path.join(self.a, ".claude", "agents", "ba.md"), "a") as f:
            f.write("\nProject A only: also check the invoices module.\n")
        b_before = tree(self.b)
        self.run_install(self.a)
        self.assertEqual(tree(self.b), b_before)
        with open(os.path.join(self.b, ".tidi", "config.json")) as f:
            self.assertEqual(json.load(f)["roles"]["developer"]["model"], "sonnet")

    def test_copies_work_after_the_kit_is_gone(self):
        self.run_install(self.a)
        shutil.rmtree(self.kit)
        r = sh(sys.executable, ".tidi/scripts/tidi_local.py", "wf", "start", "--level", "0", "--task", "typo", cwd=self.a)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Level 0", sh(sys.executable, ".tidi/scripts/tidi_local.py", "status", cwd=self.a).stdout)

    def test_update_replaces_untouched_files_keeps_changed_ones_and_rolls_back(self):
        self.run_install(self.a)
        self.run_install(self.b)
        with open(os.path.join(self.a, ".claude", "agents", "ba.md"), "a") as f:
            f.write("\nlocal customisation\n")
        b_before = tree(self.b)
        # "Release" a new kit version: change two kit files, add one.
        for rel, text in ((".claude/agents/ba.md", "\nnew kit ba line\n"), (".claude/agents/po.md", "\nnew kit po line\n")):
            with open(os.path.join(self.kit, rel), "a") as f:
                f.write(text)
        with open(os.path.join(self.kit, ".claude", "agents", "qa.md"), "w") as f:
            f.write("---\nname: qa\ndescription: test\n---\nqa\n")
        with open(os.path.join(self.kit, "VERSION"), "w") as f:
            f.write("9.9.9\n")
        a_installed = tree(self.a)
        dry = self.run_install(self.a, "--update", "--dry-run")
        self.assertEqual({k: v for k, v in tree(self.a).items()}, a_installed)
        self.assertIn("~ .claude/agents/po.md", dry)
        out = self.run_install(self.a, "--update")
        self.assertIn("! .claude/agents/ba.md", out)
        with open(os.path.join(self.a, ".claude", "agents", "ba.md")) as f:
            ba = f.read()
        self.assertIn("local customisation", ba)
        self.assertNotIn("new kit ba line", ba)
        with open(os.path.join(self.a, ".claude", "agents", "po.md")) as f:
            self.assertIn("new kit po line", f.read())
        self.assertTrue(os.path.isfile(os.path.join(self.a, ".claude", "agents", "qa.md")))
        with open(os.path.join(self.a, ".tidi", "KIT_VERSION")) as f:
            self.assertTrue(f.read().startswith("9.9.9"))
        self.assertEqual(tree(self.b), b_before)                      # B never moved
        self.run_install(self.a, "--rollback")
        with open(os.path.join(self.a, ".claude", "agents", "po.md")) as f:
            self.assertNotIn("new kit po line", f.read())
        self.assertFalse(os.path.exists(os.path.join(self.a, ".claude", "agents", "qa.md")))
        with open(os.path.join(self.a, ".claude", "agents", "ba.md")) as f:
            self.assertIn("local customisation", f.read())
        with open(os.path.join(self.a, ".tidi", "KIT_VERSION")) as f:
            self.assertFalse(f.read().startswith("9.9.9"))
        self.assertEqual(tree(self.b), b_before)

    def test_uninstall_removes_only_unchanged_kit_files_and_kit_settings(self):
        os.makedirs(os.path.join(self.a, ".claude"))
        mine = {"permissions": {"deny": ["Read(secrets/**)"]}, "statusLine": {"type": "command", "command": "s"}}
        with open(os.path.join(self.a, ".claude", "settings.json"), "w") as f:
            json.dump(mine, f)
        self.run_install(self.a)
        with open(os.path.join(self.a, ".claude", "agents", "developer.md"), "a") as f:
            f.write("\nmine now\n")
        self.run_install(self.a, "--uninstall")
        self.assertFalse(os.path.exists(os.path.join(self.a, ".claude", "skills", "orc")))
        self.assertTrue(os.path.isfile(os.path.join(self.a, ".claude", "agents", "developer.md")))
        self.assertEqual(self.settings(self.a), mine)
        with open(os.path.join(self.a, "src", "app.py")) as f:
            self.assertEqual(f.read(), "print('mine')\n")
        self.assertTrue(os.path.isfile(os.path.join(self.a, "CLAUDE.md")))

    def test_refuses_the_kit_itself_and_missing_targets(self):
        self.assertNotEqual(sh("bash", os.path.join(self.kit, "install.sh"), self.kit).returncode, 0)
        self.assertNotEqual(sh("bash", os.path.join(self.kit, "install.sh"), os.path.join(self.tmp, "nope")).returncode, 0)


if __name__ == "__main__":
    unittest.main()
