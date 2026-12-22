"""The new-markdown guard: a PreToolUse hook on Write that asks before an agent creates a stray .md file."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
SCRIPTS = os.path.join(KIT, ".tidi", "scripts")
GUARD = os.path.join(SCRIPTS, "md_guard.py")
sys.path.insert(0, SCRIPTS)

import md_guard as G  # noqa: E402

ASK = {"new_markdown": {"mode": "ask", "allow": []}}


def cfg(mode="ask", allow=()):
    return {"new_markdown": {"mode": mode, "allow": list(allow)}}


class DecideTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = os.path.realpath(tmp.name)
        os.makedirs(os.path.join(self.root, "src"))
        with open(os.path.join(self.root, "README.md"), "w") as f:
            f.write("x")

    def path(self, rel):
        return os.path.join(self.root, rel)

    def verdict(self, rel, config=ASK):
        return G.decide(self.root, self.path(rel), config)[0]

    def test_existing_markdown_file_is_allowed_and_a_missing_sibling_asks(self):
        with open(self.path("src/notes.md"), "w") as f:       # src/ is not on the allow list, so only "exists" lets it by
            f.write("x")
        self.assertEqual(self.verdict("src/notes.md"), "allow")
        self.assertEqual(self.verdict("src/other.md"), "ask")

    def test_new_markdown_at_root_asks_and_says_why(self):
        decision, reason = G.decide(self.root, self.path("NOTES.md"), ASK)
        self.assertEqual(decision, "ask")
        self.assertIn("NOTES.md", reason)

    def test_default_allow_list(self):
        for rel in ("docs/a.md", "docs/deep/er/a.md", "plans/x/y.md", ".claude/agents/z.md", ".github/PULL_REQUEST_TEMPLATE.md",
                    "README.md", "pkg/README.md", "CHANGELOG.md", "CLAUDE.md", "AGENTS.md", "BLUEPRINT.md", "DESIGN.md"):
            with self.subTest(rel=rel):
                os.makedirs(os.path.dirname(self.path(rel)) or self.root, exist_ok=True)
                if os.path.exists(self.path(rel)):
                    os.remove(self.path(rel))
                self.assertEqual(self.verdict(rel), "allow")

    def test_new_markdown_in_src_asks(self):
        self.assertEqual(self.verdict("src/notes.md"), "ask")

    def test_extension_ignores_case_and_covers_mdx(self):
        self.assertEqual(self.verdict("src/Notes.MD"), "ask")
        self.assertEqual(self.verdict("Notes.MD"), "ask")
        self.assertEqual(self.verdict("src/page.mdx"), "ask")

    def test_other_extensions_are_allowed(self):
        self.assertEqual(self.verdict("src/a.ts"), "allow")
        self.assertEqual(self.verdict("src/md"), "allow")
        self.assertEqual(self.verdict("src/notes.md.bak"), "allow")

    def test_path_outside_the_project_is_allowed(self):
        with tempfile.TemporaryDirectory() as other:
            self.assertEqual(G.decide(self.root, os.path.join(other, "n.md"), ASK)[0], "allow")

    def test_dotdot_that_leaves_the_project_is_allowed(self):
        self.assertEqual(self.verdict("../escape.md"), "allow")
        self.assertEqual(self.verdict("src/../../escape.md"), "allow")

    def test_dotdot_that_stays_inside_is_judged_by_its_real_place(self):
        self.assertEqual(self.verdict("docs/../NOTES.md"), "ask")
        self.assertEqual(self.verdict("src/../docs/a.md"), "allow")

    def test_symlink_pointing_outside_the_project_is_allowed(self):
        with tempfile.TemporaryDirectory() as other:
            os.symlink(other, self.path("src/out"))
            self.assertEqual(self.verdict("src/out/n.md"), "allow")

    def test_symlink_inside_the_project_is_judged_by_its_target(self):
        os.makedirs(self.path("docs"))
        os.symlink(self.path("docs"), self.path("src/d"))
        self.assertEqual(self.verdict("src/d/a.md"), "allow")
        os.symlink(self.path("src"), self.path("s2"))
        self.assertEqual(self.verdict("s2/a.md"), "ask")

    def test_relative_and_odd_paths_never_raise(self):
        for p in ("", "NOTES.md", "a\x00b.md", "x/" * 3000 + "a.md", "\ud800.md"):
            with self.subTest(p=p[:20]):
                self.assertIn(G.decide(self.root, p, ASK)[0], ("allow", "ask"))

    def test_mode_off_allows_and_block_blocks(self):
        self.assertEqual(self.verdict("NOTES.md", cfg("off")), "allow")
        self.assertEqual(self.verdict("NOTES.md", cfg("block")), "block")

    def test_unknown_mode_or_malformed_config_allows(self):
        for config in (cfg("maybe"), cfg(None), {"new_markdown": None}, {"new_markdown": "ask"}, [], "x"):
            with self.subTest(config=config):
                self.assertEqual(self.verdict("NOTES.md", config), "allow")

    def test_a_missing_guards_or_section_or_mode_means_ask_with_the_default_allow_list_only(self):
        for config in (None, {}, {"other": 1}, {"new_markdown": {}}, {"new_markdown": {"allow": ["notes/**"]}}):
            with self.subTest(config=config):
                self.assertEqual(self.verdict("NOTES.md", config), "ask")
                self.assertEqual(self.verdict("docs/a.md", config), "allow")
        self.assertEqual(self.verdict("notes/a.md", {}), "ask")
        self.assertEqual(self.verdict("NOTES.md", {"new_markdown": {"mode": "off"}}), "allow")

    def test_config_allow_globs_let_a_path_through(self):
        config = cfg("ask", ["notes/**"])
        self.assertEqual(self.verdict("notes/a.md", config), "allow")
        self.assertEqual(self.verdict("other/a.md", config), "ask")

    def test_malformed_allow_list_is_ignored(self):
        for allow in ("notes/**", None, [1, None, {}]):
            with self.subTest(allow=allow):
                config = {"new_markdown": {"mode": "ask", "allow": allow}}
                self.assertEqual(self.verdict("notes/a.md", config), "ask")


class CliTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = os.path.realpath(tmp.name)

    def config(self, data):
        os.makedirs(os.path.join(self.root, ".tidi"), exist_ok=True)
        with open(os.path.join(self.root, ".tidi", "config.json"), "w") as f:
            f.write(data if isinstance(data, str) else json.dumps(data))

    def run_guard(self, stdin, project_dir=None):
        env = dict(os.environ)
        env.pop("CLAUDE_PROJECT_DIR", None)
        if project_dir is not False:
            env["CLAUDE_PROJECT_DIR"] = project_dir or self.root
        return subprocess.run([sys.executable, GUARD], input=stdin, capture_output=True, text=True, env=env, cwd=self.root)

    def payload(self, rel="NOTES.md", **extra):
        d = {"tool_name": "Write", "cwd": self.root, "session_id": "s",
             "tool_input": {"file_path": os.path.join(self.root, rel), "content": "x"}}
        d.update(extra)
        return json.dumps(d)

    def test_ask_prints_the_hook_json_and_exits_0(self):
        self.config({"guards": ASK})
        r = self.run_guard(self.payload())
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(set(out), {"hookSpecificOutput"})
        h = out["hookSpecificOutput"]
        self.assertEqual(set(h), {"hookEventName", "permissionDecision", "permissionDecisionReason"})
        self.assertEqual(h["hookEventName"], "PreToolUse")
        self.assertEqual(h["permissionDecision"], "ask")
        self.assertIn("NOTES.md", h["permissionDecisionReason"])

    def test_block_writes_the_reason_to_stderr_and_exits_2(self):
        self.config({"guards": cfg("block")})
        r = self.run_guard(self.payload())
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stdout, "")
        self.assertIn("NOTES.md", r.stderr)

    def test_allowed_path_prints_nothing(self):
        self.config({"guards": ASK})
        for rel in ("docs/a.md", "src/a.ts"):
            r = self.run_guard(self.payload(rel))
            self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""), rel)

    def test_project_dir_falls_back_to_the_cwd_field(self):
        self.config({"guards": cfg("block")})
        r = self.run_guard(self.payload(), project_dir=False)
        self.assertEqual(r.returncode, 2)

    def test_bad_input_exits_0_without_output_or_traceback(self):
        self.config({"guards": ASK})
        for stdin in ("", "not json", "[]", "null", "{}", '{"tool_input": null}', '{"tool_input": {"file_path": 5}}',
                      '{"tool_input": {}}', '{"tool_input": {"file_path": "a\\u0000b.md"}}', '\xff'):
            with self.subTest(stdin=stdin):
                r = self.run_guard(stdin)
                self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_a_config_without_a_guards_section_asks(self):
        for data in ({}, {"guards": None}, {"guards": {}}, {"other": 1}):
            with self.subTest(data=data):
                self.config(data)
                r = self.run_guard(self.payload())
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"], "ask")

    def test_an_explicit_off_stays_off(self):
        self.config({"guards": cfg("off")})
        r = self.run_guard(self.payload())
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_bad_config_exits_0_without_output_or_traceback(self):
        for data in ("{not json", "[]", "null", json.dumps({"guards": []}), json.dumps({"guards": {"new_markdown": {"mode": "zzz"}}})):
            with self.subTest(data=data):
                self.config(data)
                r = self.run_guard(self.payload())
                self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_missing_config_exits_0(self):
        r = self.run_guard(self.payload())
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_non_write_tool_is_ignored(self):
        self.config({"guards": cfg("block")})
        r = self.run_guard(self.payload(tool_name="Bash"))
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))


class WiringTest(unittest.TestCase):
    def test_settings_json_wires_the_guard(self):
        with open(os.path.join(KIT, ".claude", "settings.json")) as f:
            settings = json.load(f)
        entries = [e for e in settings["hooks"]["PreToolUse"] if e.get("matcher") == "Write"]
        self.assertEqual(len(entries), 1)
        cmds = [h["command"] for h in entries[0]["hooks"]]
        self.assertEqual(len(cmds), 1)
        self.assertIn("md_guard.py", cmds[0])
        self.assertTrue(cmds[0].rstrip("'").endswith("exit 0"), "the wrapper must fail open")

    def test_config_json_has_the_guards_key(self):
        with open(os.path.join(KIT, ".tidi", "config.json")) as f:
            config = json.load(f)
        self.assertEqual(config["guards"], {"new_markdown": {"mode": "ask", "allow": []}})

    def test_the_shipped_config_asks_about_a_stray_markdown_file(self):
        with open(os.path.join(KIT, ".tidi", "config.json")) as f:
            guards = json.load(f)["guards"]
        self.assertEqual(G.decide(KIT, os.path.join(KIT, "zzz-new-notes.md"), guards)[0], "ask")


if __name__ == "__main__":
    unittest.main()
