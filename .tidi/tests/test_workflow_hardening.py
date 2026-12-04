"""Tests for the changes that came out of the Game Cards demo feedback (tidi-kit-feedback.md):
narrower plan hashing, tree-hash approvals, the pipe guard in run-tests, the baseline commit, and the
reviewer's trace table. No AI and no network.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_tidi_local import Base, KIT_TIDI, agent_post, git, run_cli, run_hook  # noqa: E402

DESIGN = """# Design
**Status:** draft
**Version:** v1

## Requirements
**R-1 Create a card.** A person fills in a form and saves.
- AC-1.1: POST /cards returns 201 and the card.
- AC-1.2: the form shows the new card afterwards.

## Implementation notes
Files: api/cards.ts, web/page.tsx. Test names: cards.spec.ts.
"""
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}


class PlanHashTest(Base):
    def start(self):
        plan = os.path.join(self.root, "plans", "p1")
        os.makedirs(plan)
        self.design = os.path.join(plan, "design.md")
        with open(self.design, "w") as f:
            f.write(DESIGN)
        self.ok("wf", "start", "--level", "2", "--task", "cards", "--plan-dir", "plans/p1",
                env={"CLAUDE_CODE_SESSION_ID": "sess-1"})
        self.spawn_team()
        self.say("aba-1", "main", "PLAN_APPROVED | plan v1", 1)
        self.ok("gate", "set", "plan", "APPROVED")
        self.ok("gate", "set", "user_plan", "APPROVED", "--by", "user")

    def edit(self, old, new):
        with open(self.design) as f:
            text = f.read()
        self.assertIn(old, text)
        with open(self.design, "w") as f:
            f.write(text.replace(old, new))

    def gates(self):
        self.cli("gate", "check")
        return {k: v["status"] for k, v in self.state()["gates"].items()}

    def test_rewording_implementation_notes_makes_the_plan_stale_but_not_the_users_approval(self):
        self.start()
        self.edit("Files: api/cards.ts", "Files: api/cards.ts, api/dto.ts")
        g = self.gates()
        self.assertEqual(g["plan"], "STALE")                  # the BA has to look at the new text again
        self.assertEqual(g["user_plan"], "APPROVED")          # what the user approved did not change

    def test_changing_a_requirement_or_criterion_makes_the_users_approval_stale(self):
        for old, new in (("returns 201 and the card", "returns 200 and the card"),
                         ("A person fills in a form and saves.", "A person fills in a form and sends it.")):
            with self.subTest(old=old):
                self.setUp()
                self.start()
                self.edit(old, new)
                self.assertEqual(self.gates()["user_plan"], "STALE")

    def test_adding_a_criterion_makes_the_users_approval_stale(self):
        self.start()
        self.edit("## Implementation notes", "- AC-1.3: deleting asks first.\n\n## Implementation notes")
        self.assertEqual(self.gates()["user_plan"], "STALE")

    def test_without_requirement_ids_the_whole_plan_is_what_the_user_approved(self):
        self.start()
        with open(self.design, "w") as f:
            f.write("# Design\nNo ids here.\n")
        # the first hash had ids, now there are none: the hash changes, so the approval cannot silently survive
        self.assertEqual(self.gates()["user_plan"], "STALE")

    def test_the_audit_is_tied_to_requirements_and_code_not_plan_wording(self):
        self.assertEqual(T_binding("audit"), ("reqs", "code"))
        self.assertEqual(T_binding("user_plan"), ("reqs",))
        self.assertEqual(T_binding("plan"), ("plan",))


def T_binding(gate):
    import tidi_local as T
    return T.GATE_BINDING[gate]


class TreeHashTest(Base):
    def start(self):
        self.ok("wf", "start", "--level", "2", "--task", "x", env={"CLAUDE_CODE_SESSION_ID": "sess-1"})
        self.spawn_team()
        self.say("adeveloper-1", "reviewer", "IMPLEMENTATION_READY | T-1 | rev abc", 1)

    def tree(self):
        out = self.ok("snapshot").stdout
        m = re.search(r"tree:([0-9a-f]{16})", out)
        self.assertTrue(m, out)
        return m.group(1)

    def test_snapshot_paths_hashes_only_those_files_and_is_never_a_tree_hash(self):
        self.start()
        for rel in ("be/app.py", "fe/app.js"):
            os.makedirs(os.path.join(self.root, os.path.dirname(rel)), exist_ok=True)
            with open(os.path.join(self.root, rel), "w") as f:
                f.write("one")
        part = lambda *p: re.search(r"paths:([0-9a-f]{16})", self.ok("snapshot", "--paths", *p).stdout).group(1)  # noqa: E731
        be, tree = part("be/"), self.tree()
        with open(os.path.join(self.root, "fe/app.js"), "w") as f:
            f.write("two")                                    # the other developer's file changes
        self.assertEqual(part("be"), be)                      # my hash does not move
        self.assertNotEqual(self.tree(), tree)                # the whole tree does
        self.assertNotEqual(part("fe/"), be)
        self.assertNotIn("tree:", self.ok("snapshot", "--paths", "be/").stdout.split("(")[0])
        self.assertNotEqual(self.cli("snapshot", "--paths", "nothing/").returncode, 0)

    def test_an_approval_that_cites_the_current_tree_is_accepted_and_the_hash_is_kept(self):
        self.start()
        tree = self.tree()
        self.say("areviewer-1", "main", f"REVIEW_APPROVED | tree:{tree} | ran 5 tests", 2)
        self.ok("gate", "set", "review", "APPROVED")
        self.assertIn(f"tree {tree}", self.state()["gates"]["review"]["evidence"])

    def test_an_approval_for_a_different_tree_is_refused(self):
        self.start()
        self.say("areviewer-1", "main", "REVIEW_APPROVED | tree:0123456789abcdef | ran 5 tests", 2)
        r = self.cli("gate", "set", "review", "APPROVED")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("approval is for tree 0123456789abcdef", r.stderr)

    def test_an_approval_without_a_hash_passes_with_a_warning_unless_the_project_requires_one(self):
        self.start()
        self.say("areviewer-1", "main", "REVIEW_APPROVED | rev abc", 2)
        self.ok("gate", "set", "review", "APPROVED")
        self.assertIn("WARNING: the approval cited no tree hash", self.state()["gates"]["review"]["evidence"])
        cfg = os.path.join(self.root, ".tidi", "config.json")
        with open(cfg) as f:
            c = json.load(f)
        c["gates"] = {"require_tree_hash": True}
        with open(cfg, "w") as f:
            json.dump(c, f)
        self.say("adeveloper-1", "reviewer", "FIX_COMPLETED | REV-1 | rev def", 3)
        self.say("areviewer-1", "main", "REVIEW_APPROVED | rev def", 4)
        r = self.cli("gate", "set", "review", "APPROVED")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("cites no `tree:<hash>`", r.stderr)

    def test_the_hash_changes_with_the_code_and_not_with_docs(self):
        self.start()
        a = self.tree()
        with open(os.path.join(self.root, "README.md"), "w") as f:
            f.write("docs\n")
        self.assertEqual(self.tree(), a)
        with open(os.path.join(self.root, "app.py"), "a") as f:
            f.write("x = 1\n")
        self.assertNotEqual(self.tree(), a)


class RunTestsPipeTest(Base):
    def test_a_pipe_in_a_bash_command_cannot_hide_a_failing_test_run(self):
        if not shutil.which("bash"):
            self.skipTest("bash is not installed")
        self.ok("wf", "start", "--level", "1", "--task", "x")
        r = self.cli("run-tests", "--", "bash", "-c", "echo '1 failed'; false | cat")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)          # without pipefail this would be exit 0
        g = self.state()["gates"]["tests"]
        self.assertEqual(g["status"], "FAILED")
        self.assertIn("pipefail", g["evidence"])

    def test_a_pipe_in_another_shell_is_recorded_with_a_warning(self):
        if not shutil.which("sh"):
            self.skipTest("sh is not installed")
        self.ok("wf", "start", "--level", "1", "--task", "x")
        r = self.cli("run-tests", "--", "sh", "-c", "echo hi | cat")
        self.assertEqual(r.returncode, 0)
        self.assertIn("pipes output", r.stderr)
        self.assertIn("NOTE:", self.state()["gates"]["tests"]["evidence"])

    def test_run_tests_keeps_the_runner_count_even_when_build_output_follows_it(self):
        self.ok("wf", "start", "--level", "1", "--task", "x")
        script = "print('Tests: 2 failed, 40 passed, 42 total')\n" + "\n".join(f"print('build step {i}')" for i in range(30)) + "\nimport sys; sys.exit(1)"
        r = self.cli("run-tests", "--", sys.executable, "-c", script)
        self.assertEqual(r.returncode, 1)
        self.assertIn("summary: Tests: 2 failed, 40 passed, 42 total", r.stdout)
        self.assertIn("summary: Tests: 2 failed, 40 passed, 42 total", self.state()["gates"]["tests"]["evidence"])

    def test_commands_without_a_pipe_are_run_exactly_as_given(self):
        self.ok("wf", "start", "--level", "1", "--task", "x")
        r = self.ok("run-tests", "--", sys.executable, "-c", "print('3 passed')")
        self.assertEqual(r.stderr, "")
        self.assertNotIn("NOTE", self.state()["gates"]["tests"]["evidence"])
        self.ok("run-tests", "--", "sh", "-c", "echo a || echo b")          # `||` is not a pipe
        self.assertNotIn("NOTE", self.state()["gates"]["tests"]["evidence"])


def bare_project(parent, name, git_init=True, files=None):
    """A project with the kit but NO commit (and optionally no git at all)."""
    root = os.path.join(parent, name)
    os.makedirs(root)
    if git_init:
        git(root, "init", "-q", "-b", "main", ".")
    shutil.copytree(KIT_TIDI, os.path.join(root, ".tidi"),
                    ignore=shutil.ignore_patterns("runtime", "__pycache__", "tests"))
    for rel, text in (files or {"app.py": "print('hi')\n", ".gitignore": ".tidi/\n.claude/\nnode_modules/\n"}).items():
        os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
        with open(os.path.join(root, rel), "w") as f:
            f.write(text)
    return os.path.realpath(root)


class BaselineTest(Base):
    def head(self, root):
        r = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=root, capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else ""

    def test_workflow_start_in_a_project_without_commits_says_so_and_keeps_a_snapshot(self):
        root = bare_project(self.tmp, "nocommit")
        r = run_cli(root, "wf", "start", "--level", "2", "--task", "x")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("No commit exists yet", r.stdout)
        wf = json.loads(run_cli(root, "wf", "show").stdout)
        self.assertEqual(wf["base_rev"], "")
        with open(os.path.join(root, ".tidi", "runtime", "workflows", wf["id"], "base-files.json")) as f:
            snap = json.load(f)
        self.assertIn("app.py", snap)
        self.assertNotIn(".tidi/config.json", snap)

    def test_baseline_shows_what_it_would_commit_and_commits_only_with_yes(self):
        root = bare_project(self.tmp, "b1", files={"app.py": "x\n", ".gitignore": ".tidi/\n.claude/\n",
                                                   ".env": "TOKEN=abc\n", "keys/server.pem": "k\n"})
        r = run_cli(root, "baseline", env=GIT_ENV)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Nothing was committed", r.stdout)
        self.assertIn(".env", r.stdout)                             # named as left out
        self.assertEqual(self.head(root), "")
        run_cli(root, "wf", "start", "--level", "2", "--task", "x")
        r = run_cli(root, "baseline", "--yes", env=GIT_ENV)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.head(root))
        tracked = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True).stdout.split()
        self.assertEqual(sorted(tracked), [".gitignore", "app.py"])      # no secrets, no kit files
        self.assertEqual(json.loads(run_cli(root, "wf", "show").stdout)["base_rev"], self.head(root))
        msg = subprocess.run(["git", "log", "-1", "--format=%B"], cwd=root, capture_output=True, text=True).stdout
        self.assertEqual(msg.strip(), "chore: baseline before /orc workflow")

    def test_baseline_does_nothing_when_there_already_are_commits(self):
        r = self.ok("baseline", "--yes")
        self.assertIn("already has commits", r.stdout)

    def test_baseline_refuses_a_folder_that_is_not_a_repository_unless_asked_to_init(self):
        root = bare_project(self.tmp, "nogit", git_init=False)
        r = run_cli(root, "baseline", "--yes", env=GIT_ENV)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--init", r.stderr)
        self.assertEqual(self.head(root), "")
        r = run_cli(root, "baseline", "--init", "--yes", env=GIT_ENV)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.head(root))

    def test_baseline_refuses_to_commit_dependencies_or_build_output(self):
        files = {"app.py": "x\n", ".gitignore": ".tidi/\n.claude/\n"}
        files.update({f"node_modules/p{i}/index.js": "x\n" for i in range(5001)})
        root = bare_project(self.tmp, "deps", files=files)
        r = run_cli(root, "baseline", "--yes", env=GIT_ENV)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(".gitignore", r.stderr)
        self.assertEqual(self.head(root), "")

    def test_baseline_never_commits_into_a_repository_above_the_project(self):
        outer = os.path.join(self.tmp, "outer")
        os.makedirs(outer)
        git(outer, "init", "-q", "-b", "main", ".")
        root = bare_project(outer, "inner", git_init=False)
        r = run_cli(root, "baseline", "--yes", env=GIT_ENV)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("above this project", r.stderr)


GOOD = """# Code review
## Trace table
| Requirement | AC | Test (file:line) | Mutation that turns it red |
|---|---|---|---|
| R-1 | AC-1.1 | api/cards.spec.ts:12 | removed the 201 status; test failed |
| R-2 | AC-2.1 | api/cards.spec.ts:30 | returned [] always; test failed |

Verdict: ship.
"""


class TraceTableTest(Base):
    def check(self, text, name="review.md"):
        with open(os.path.join(self.root, name), "w") as f:
            f.write(text)
        return self.cli("trace", "check", name)

    def test_a_complete_table_passes(self):
        r = self.check(GOOD)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("2 row(s)", r.stdout)

    def test_an_empty_or_placeholder_cell_fails_and_names_the_row(self):
        for bad in ("| R-2 | AC-2.1 | | returned [] always |", "| R-2 | AC-2.1 | api/cards.spec.ts:30 | n/a |",
                    "| R-2 | AC-2.1 | api/cards.spec.ts:30 |"):
            with self.subTest(row=bad):
                r = self.check(GOOD.replace("| R-2 | AC-2.1 | api/cards.spec.ts:30 | returned [] always; test failed |", bad))
                self.assertEqual(r.returncode, 1)
                self.assertIn("row 2", r.stdout)

    def test_missing_table_columns_or_heading_fail(self):
        self.assertNotEqual(self.check("# Code review\nLooks fine.\n").returncode, 0)
        r = self.check(GOOD.replace("Mutation that turns it red", "Notes"))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("mutation", r.stderr)
        r = self.check("## Trace table\n| Requirement | Test | Mutation |\n|---|---|---|\n")
        self.assertNotEqual(r.returncode, 0)

    def test_a_file_outside_the_project_is_refused(self):
        outside = os.path.join(self.tmp, "outside.md")
        with open(outside, "w") as f:
            f.write(GOOD)
        self.assertNotEqual(self.cli("trace", "check", outside).returncode, 0)


if __name__ == "__main__":
    unittest.main()
