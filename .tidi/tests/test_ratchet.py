"""ratchet.py: a count of suppressions that may fall but not rise. Each test builds a temp git repo."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "scripts", "ratchet.py")
sys.path.insert(0, os.path.dirname(SCRIPT))

BASELINE = "ratchet-baseline.json"
SAMPLES = {
    "eslint-disable": ["// eslint-disable-next-line no-console"],
    "ts-suppress": ["// @ts-ignore", "// @ts-nocheck", "// @ts-expect-error reason"],
    "as-any": ["const y = x as any;"],
    "py-suppress": ["import y  # type: ignore", "import z  # noqa: F401"],
    "skipped-test": ['it.skip("a", f)', 'describe.skip("a", f)', 'xit("a", f)', "@pytest.mark.skip", "@Disabled",
                     '@unittest.skip("later")', 'self.skipTest("later")', 'pytest.skip("later")'],
}


class RatchetTest(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="ratchet-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True, capture_output=True)

    def write(self, rel, data):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(data if isinstance(data, bytes) else data.encode("utf-8"))

    def run_cli(self, *args):
        return subprocess.run([sys.executable, SCRIPT, *args], cwd=self.root, capture_output=True, text=True)

    def baseline(self):
        with open(os.path.join(self.root, BASELINE), encoding="utf-8") as handle:
            return json.load(handle)

    def test_each_default_pattern_matches_its_samples_and_not_an_ordinary_comment(self):
        import ratchet
        self.assertEqual(set(ratchet.DEFAULT_PATTERNS), set(SAMPLES))
        for name, lines in SAMPLES.items():
            regex = re.compile(ratchet.DEFAULT_PATTERNS[name])
            for line in lines:
                self.assertTrue(regex.search(line), f"{name} should match {line!r}")
            self.assertFalse(regex.search("// ordinary comment"), name)
        self.assertFalse(re.search(ratchet.DEFAULT_PATTERNS["as-any"], "const company = 1"))

    def test_init_then_check_passes(self):
        self.write("a.ts", "const y = x as any;\n// @ts-ignore\n")
        self.assertEqual(self.run_cli("init").returncode, 0)
        data = self.baseline()
        self.assertEqual(data["schema"], 1)
        self.assertEqual(data["patterns"]["as-any"]["count"], 1)
        self.assertEqual(data["patterns"]["ts-suppress"]["count"], 1)
        self.assertEqual(data["patterns"]["eslint-disable"]["count"], 0)
        result = self.run_cli("check")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_init_refuses_an_existing_baseline_without_force(self):
        self.assertEqual(self.run_cli("init").returncode, 0)
        self.assertEqual(self.run_cli("init").returncode, 1)
        self.assertEqual(self.run_cli("init", "--force").returncode, 0)

    def test_adding_a_suppression_fails_check_and_names_it(self):
        self.write("a.ts", "const y = x as any;\n")
        self.run_cli("init")
        self.write("b.ts", "const z = w as any;\nconst q = r as any;\n")
        result = self.run_cli("check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("as-any", result.stdout + result.stderr)
        self.assertIn("+2", result.stdout + result.stderr)
        self.assertNotIn("eslint-disable", result.stdout + result.stderr)

    def test_removing_one_passes_and_says_lower(self):
        self.write("a.ts", "x as any\ny as any\n")
        self.run_cli("init")
        self.write("a.ts", "x as any\n")
        result = self.run_cli("check")
        self.assertEqual(result.returncode, 0)
        self.assertIn("lower: as-any 2 -> 1, run update to lock it in", result.stdout)
        self.assertEqual(self.run_cli("update").returncode, 0)
        self.assertEqual(self.baseline()["patterns"]["as-any"]["count"], 1)

    def test_update_refuses_to_raise_a_count_and_allow_increase_accepts_it(self):
        self.write("a.ts", "x as any\n")
        self.run_cli("init")
        self.write("b.ts", "y as any\n")
        refused = self.run_cli("update")
        self.assertEqual(refused.returncode, 1)
        self.assertIn("as-any", refused.stdout + refused.stderr)
        self.assertEqual(self.baseline()["patterns"]["as-any"]["count"], 1)
        self.assertEqual(self.run_cli("check").returncode, 1)
        accepted = self.run_cli("update", "--allow-increase")
        self.assertEqual(accepted.returncode, 0)
        self.assertEqual(self.baseline()["patterns"]["as-any"]["count"], 2)
        self.assertEqual(self.run_cli("check").returncode, 0)

    def test_missing_malformed_baseline_and_invalid_regex_exit_2_without_a_traceback(self):
        bad_baselines = [
            None,
            b"{not json",
            b"\xff\xfe\x00",
            b"[]",
            b'{"schema": 1, "patterns": []}',
            b'{"schema": 1, "patterns": {"a": {"regex": 5, "count": 1}}}',
            b'{"schema": 1, "patterns": {"a": {"regex": "x", "count": "1"}}}',
            b'{"schema": 1, "patterns": {"a": {"regex": "(unclosed", "count": 1}}}',
            b'{"schema": 1, "patterns": {}}',
            b'{"schema": 1, "patterns": {"a": {"regex": "a{99999999999999999}", "count": 1}}}',
            json.dumps({"schema": 1, "patterns": {"a": {"regex": "(" * 600, "count": 1}}}).encode(),
            b'{"schema": 1, "patterns": ' + b"[" * 100000 + b"}",
        ]
        for command in (["check"], ["update"], ["update", "--allow-increase"]):
            for content in bad_baselines:
                path = os.path.join(self.root, BASELINE)
                if os.path.exists(path):
                    os.remove(path)
                if content is not None:
                    self.write(BASELINE, content)
                result = self.run_cli(*command)
                label = f"{command} {content!r}"
                self.assertEqual(result.returncode, 2, label + result.stdout + result.stderr)
                self.assertNotIn("Traceback", result.stderr, label)
                self.assertTrue(result.stderr.strip() or result.stdout.strip(), label)

    def test_a_non_utf8_file_and_a_lone_surrogate_do_not_crash(self):
        self.write("a.ts", b"\xff\xfe as any\n")
        self.write("b.ts", b"a\xed\xa0\x80b as any\n")      # "a\ud800b" encoded the way a lone surrogate arrives
        self.write("c.bin", bytes(range(256)))
        init = self.run_cli("init")
        self.assertEqual(init.returncode, 0, init.stderr)
        self.assertEqual(self.baseline()["patterns"]["as-any"]["count"], 2)
        result = self.run_cli("check")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_a_lone_surrogate_in_a_baseline_pattern_name_is_printed_without_a_crash(self):
        self.write("a.ts", "x as any\n")
        self.write(BASELINE, b'{"schema": 1, "patterns": {"a\\ud800b": {"regex": "as any", "count": 0}, '
                             b'"c\\ud800d": {"regex": "nothing-here", "count": 3}}}')
        result = self.run_cli("check")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn("lower:", result.stdout)

    def test_a_symlink_and_an_unreadable_path_are_skipped(self):
        self.write("real.ts", "x as any\n")
        os.symlink(os.path.join(self.root, "real.ts"), os.path.join(self.root, "link.ts"))
        os.symlink(os.path.join(self.root, "missing"), os.path.join(self.root, "dangling.ts"))
        self.assertEqual(self.run_cli("init").returncode, 0)
        self.assertEqual(self.baseline()["patterns"]["as-any"]["count"], 1)

    def test_the_baseline_file_and_ignored_folders_are_not_counted(self):
        self.write("src/a.ts", "x as any\n")
        for folder in (".claude", ".tidi", "plans", "node_modules/pkg", "sub/node_modules/pkg"):
            self.write(f"{folder}/a.ts", "x as any\n")
        self.write("src/plans/b.ts", "x as any\n")          # only the top-level plans folder is skipped
        self.run_cli("init")
        self.assertEqual(self.baseline()["patterns"]["as-any"]["count"], 2)
        self.run_cli("init", "--force")      # the baseline text holds "eslint-disable" and the regexes, none may count
        self.assertEqual(self.baseline()["patterns"]["as-any"]["count"], 2)
        for name in ("eslint-disable", "ts-suppress", "py-suppress", "skipped-test"):
            self.assertEqual(self.baseline()["patterns"][name]["count"], 0, name)

    def test_a_symlinked_baseline_is_refused_and_the_target_is_left_alone(self):
        victim_dir = os.path.realpath(tempfile.mkdtemp(prefix="ratchet-victim-"))
        self.addCleanup(shutil.rmtree, victim_dir, ignore_errors=True)
        victim = os.path.join(victim_dir, "victim.txt")
        content = b'{"schema": 1, "patterns": {"as-any": {"regex": "as any", "count": 5}}}\n'
        with open(victim, "wb") as handle:
            handle.write(content)
        link = os.path.join(self.root, BASELINE)
        for command in (["init", "--force"], ["init"], ["update"], ["update", "--allow-increase"]):
            for target in (victim, os.path.join(victim_dir, "missing")):
                if os.path.lexists(link):
                    os.remove(link)
                os.symlink(target, link)
                result = self.run_cli(*command)
                label = f"{command} -> {os.path.basename(target)}: {result.stdout}{result.stderr}"
                self.assertNotEqual(result.returncode, 0, label)
                self.assertNotIn("Traceback", result.stderr, label)
                self.assertEqual(len(result.stderr.strip().splitlines()), 1, label)
                self.assertTrue(os.path.islink(link), label)
                with open(victim, "rb") as handle:
                    self.assertEqual(handle.read(), content, label)
                self.assertFalse(os.path.exists(os.path.join(victim_dir, "missing")), label)

    def test_check_refuses_a_symlinked_baseline_and_leaves_the_target_alone(self):
        victim_dir = os.path.realpath(tempfile.mkdtemp(prefix="ratchet-victim-"))
        self.addCleanup(shutil.rmtree, victim_dir, ignore_errors=True)
        victim = os.path.join(victim_dir, "valid.json")
        content = b'{"schema": 1, "patterns": {"as-any": {"regex": "as any", "count": 5}}}\n'
        with open(victim, "wb") as handle:
            handle.write(content)
        os.symlink(victim, os.path.join(self.root, BASELINE))
        result = self.run_cli("check")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(len(result.stderr.strip().splitlines()), 1, result.stderr)
        self.assertIn("symlink", result.stderr)
        self.assertNotIn("lower:", result.stdout)
        with open(victim, "rb") as handle:
            self.assertEqual(handle.read(), content)

    def test_a_failed_write_leaves_the_old_baseline_intact_and_no_temp_file(self):
        import ratchet
        from unittest import mock
        self.write("a.ts", "x as any\n")
        self.assertEqual(self.run_cli("init").returncode, 0)
        path = os.path.join(self.root, BASELINE)
        with open(path, "rb") as handle:
            before = handle.read()
        folder = sorted(os.listdir(self.root))
        patterns = {"as-any": r"\bas any\b"}
        for label, patch in (("replace fails", mock.patch.object(ratchet.os, "replace", side_effect=OSError("boom"))),
                             ("dump fails", mock.patch.object(ratchet.json, "dump", side_effect=OSError("boom")))):
            with self.subTest(label), patch:
                with self.assertRaises(OSError):
                    ratchet.save(self.root, patterns, {"as-any": 99})
                with open(path, "rb") as handle:
                    self.assertEqual(handle.read(), before)
                self.assertEqual(sorted(os.listdir(self.root)), folder)

    def test_a_successful_write_leaves_only_the_baseline_and_keeps_it_readable(self):
        self.write("a.ts", "x as any\n")
        self.assertEqual(self.run_cli("init").returncode, 0)
        self.assertEqual(self.run_cli("init", "--force").returncode, 0)
        self.assertEqual(self.run_cli("update").returncode, 0)
        self.assertEqual(sorted(n for n in os.listdir(self.root) if n != ".git"), ["a.ts", BASELINE])
        self.assertEqual(os.stat(os.path.join(self.root, BASELINE)).st_mode & 0o600, 0o600)
        self.assertEqual(self.baseline()["patterns"]["as-any"]["count"], 1)

    def test_markdown_and_the_docs_folder_are_not_counted(self):
        self.write("src/a.ts", "x as any\n")
        self.write("README.md", "write `// @ts-ignore` and x as any\n")
        self.write("src/notes.MD", "x as any\n")
        self.write("docs/guide.txt", "x as any\n")
        self.write("docs/deep/a.ts", "x as any\n")
        self.write("src/docs/b.ts", "x as any\n")          # only the top-level docs folder is skipped
        self.assertEqual(self.run_cli("init").returncode, 0)
        self.assertEqual(self.baseline()["patterns"]["as-any"]["count"], 2)
        self.assertEqual(self.baseline()["patterns"]["ts-suppress"]["count"], 0)
        self.write("docs/more.md", "x as any\n// @ts-ignore\n")
        self.assertEqual(self.run_cli("check").returncode, 0)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "no named pipes on this platform")
    def test_a_named_pipe_is_skipped_and_never_read(self):
        self.write("a.ts", "x as any\n")
        os.mkfifo(os.path.join(self.root, "pipe.ts"))
        result = subprocess.run([sys.executable, SCRIPT, "init"], cwd=self.root, capture_output=True, text=True,
                                timeout=20, stdin=subprocess.DEVNULL)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.baseline()["patterns"]["as-any"]["count"], 1)

    def test_a_file_under_a_symlinked_folder_pointing_outside_is_skipped(self):
        outside = os.path.realpath(tempfile.mkdtemp(prefix="ratchet-outside-"))
        self.addCleanup(shutil.rmtree, outside, ignore_errors=True)
        with open(os.path.join(outside, "a.ts"), "w") as handle:
            handle.write("x as any\ny as any\n")
        self.write("src/a.ts", "x as any\n")
        self.write("d/a.ts", "x as any\n")
        subprocess.run(["git", "add", "d/a.ts"], cwd=self.root, check=True, capture_output=True)
        shutil.rmtree(os.path.join(self.root, "d"))
        os.symlink(outside, os.path.join(self.root, "d"))     # the index still lists d/a.ts
        self.assertEqual(self.run_cli("init").returncode, 0)
        self.assertEqual(self.baseline()["patterns"]["as-any"]["count"], 1)

    def test_outside_a_git_repo_it_walks_the_folder(self):
        plain = os.path.realpath(tempfile.mkdtemp(prefix="ratchet-plain-"))
        self.addCleanup(shutil.rmtree, plain, ignore_errors=True)
        os.makedirs(os.path.join(plain, "node_modules"))
        for rel in ("a.ts", "node_modules/b.ts"):
            with open(os.path.join(plain, rel), "w") as handle:
                handle.write("x as any\n")
        import ratchet
        self.assertEqual(ratchet.count(plain, {"as-any": r"\bas any\b"}), {"as-any": 1})


if __name__ == "__main__":
    unittest.main()
