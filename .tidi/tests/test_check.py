"""The `check` command: one run of the project's checks, a receipt keyed to the code's tree hash, and the
agents and commands that read or write it."""
import glob
import hashlib
import json
import os
import shlex
import shutil
import sys
import contextlib
import io
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_tidi_local import git, make_project, run_cli  # noqa: E402
from test_agents import agent, read  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import tidi_check as C  # noqa: E402
import tidi_local as L  # noqa: E402


def py(code):
    """A shell command that runs one Python line."""
    return f"{shlex.quote(sys.executable)} -c {shlex.quote(code)}"


def claude_md(commands=(), guards=()):
    """A CLAUDE.md with a Commands table and a Guards table; each row is (purpose, command)."""
    out = ["# Project", "", "## Commands", "", "| Purpose | Command |", "|---|---|"]
    out += [f"| {p} | {c} |" for p, c in commands]
    out += ["", "## Guards", "", "| Guard | Catches | Command |", "|---|---|---|"]
    out += [f"| {p} | something | {c} |" for p, c in guards]
    out += ["", "## Architecture", "", "| Lint | `should not be read` |", ""]
    return "\n".join(out)


class ParseTest(unittest.TestCase):
    def test_parse_checks_takes_the_check_rows_and_skips_the_rest(self):
        text = claude_md(
            [("Install", "`npm ci`"), ("Lint", "_( )_"), ("Lint", "`npm run lint`"), ("Unit tests", "`npm test`"),
             ("Dev server", "`npm run dev`"), ("Lint auto-fix (on the touched files)", "`npm run fix`"),
             ("End-to-end tests (last step only)", "`npm run e2e`")],
            [("Mutation testing", "`npx stryker run`"), ("Import boundaries", "`npx depcruise src`")])
        got = C.parse_checks(text)
        self.assertEqual([c["command"] for c in got], ["npm run lint", "npm test", "npx depcruise src"])
        self.assertEqual([c["source"] for c in got], ["commands", "commands", "guards"])
        self.assertEqual([c["purpose"] for c in got], ["Lint", "Unit tests", "Import boundaries"])

    def test_an_escaped_pipe_is_one_command(self):
        got = C.parse_checks(claude_md([("Lint", r"`a \| b`")]))
        self.assertEqual([c["command"] for c in got], ["a | b"])

    def test_text_outside_the_two_tables_is_never_a_check(self):
        self.assertEqual(C.parse_checks(claude_md()), [])

    def test_guards_before_commands_keep_file_order(self):
        text = "\n".join(["## Guards", "", "| Guard | Catches | Command |", "|---|---|---|",
                          "| Import boundaries | x | `depcruise` |", "", "## Commands", "", "| Purpose | Command |",
                          "|---|---|", "| Lint | `eslint` |", ""])
        got = C.parse_checks(text)
        self.assertEqual([(c["purpose"], c["source"]) for c in got],
                         [("Import boundaries", "guards"), ("Lint", "commands")])

    def test_rows_inside_fenced_code_blocks_are_ignored(self):
        text = "\n".join(["## Commands", "", "```", "| Purpose | Command |", "|---|---|", "| Lint | `fenced-backticks` |",
                          "```", "", "~~~md", "| Lint | `fenced-tildes` |", "~~~", "", "| Purpose | Command |", "|---|---|",
                          "| Lint | `real` |", ""])
        self.assertEqual([c["command"] for c in C.parse_checks(text)], ["real"])

    def test_a_row_with_the_wrong_cell_count_is_an_error_that_names_the_row(self):
        for section, header, row in (("Commands", "| Purpose | Command |", "| Lint | `false` | `true` |"),
                                     ("Commands", "| Purpose | Command |", "| Lint |"),
                                     ("Guards", "| Guard | Catches | Command |", "| Boundaries | `true` |")):
            with self.subTest(row=row):
                text = f"## {section}\n\n{header}\n|" + "---|" * (header.count("|") - 1) + f"\n{row}\n"
                with self.assertRaises(C.CheckError) as ctx:
                    C.parse_checks(text)
                self.assertIn(f"{section} row", str(ctx.exception))
                self.assertIn(row.split("|")[1].strip(), str(ctx.exception))
                self.assertIn("line 5", str(ctx.exception))

    def test_mutation_testing_rows_are_excluded_by_prefix_in_any_case(self):
        got = C.parse_checks(claude_md([], [("Mutation testing (Stryker)", "`stryker`"), ("mutation testing", "`m`"),
                                            ("Import boundaries", "`depcruise`")]))
        self.assertEqual([c["purpose"] for c in got], ["Import boundaries"])

    def test_skipped_rows_names_a_commands_row_that_is_neither_a_check_nor_a_known_exclusion(self):
        text = claude_md([("Install", "`npm ci`"), ("Dev server", "`npm run dev`"), ("Lint auto-fix (on the touched files)", "`fix`"),
                          ("End-to-end tests (last step only)", "`e2e`"), ("Typecheck", "`tsc`"), ("Lint", "`eslint`"),
                          ("Build", "_( )_"), ("Smoke test", "`smoke`")])
        self.assertEqual(C.skipped_rows(text), ["Typecheck", "Smoke test"])

    def test_a_purpose_matches_as_x_or_x_followed_by_a_space_or_a_bracket_and_exclusions_win(self):
        text = claude_md([("Unit tests (Vitest)", "`vitest`"), ("Lint auto-fix (changed files)", "`fix`"),
                          ("Build (Next.js)", "`next build`"), ("Lint", "`eslint`"), ("Unit testsX", "`x`"),
                          ("Typecheck", "`tsc`")])
        got = C.parse_checks(text)
        self.assertEqual([(c["purpose"], c["command"]) for c in got],
                         [("Unit tests", "vitest"), ("Build", "next build"), ("Lint", "eslint")])
        self.assertEqual(C.skipped_rows(text), ["Unit testsX", "Typecheck"])

    def test_a_token_looking_purpose_is_redacted_and_cut_to_60_characters(self):
        token = "ghp_" + "B" * 24
        got = C.parse_checks(claude_md([], [(token, "`true`"), ("G" * 90, "`true`")]))
        self.assertEqual(got[0]["purpose"], "[REDACTED]")
        self.assertEqual(len(got[1]["purpose"]), 60)

    def test_an_indented_example_right_under_a_table_is_code_not_a_row(self):
        text = "\n".join(["## Guards", "", "| Guard | Catches | Command |", "|---|---|---|",
                          "| Boundaries | x | `real` |", "    | Example | x | `indented` |", "\t| Tab | x | `tabbed` |", ""])
        self.assertEqual([c["command"] for c in C.parse_checks(text)], ["real"])

    def test_a_non_pipe_line_with_a_pipe_inside_a_table_is_an_error(self):
        text = "## Commands\n\n| Purpose | Command |\n|---|---|\n| Lint | `a` |\nUnit tests | `b` |\n"
        with self.assertRaises(C.CheckError) as ctx:
            C.parse_checks(text)
        self.assertIn("Commands", str(ctx.exception))
        self.assertIn("line 6", str(ctx.exception))

    def test_a_pipe_line_without_a_header_and_separator_is_not_a_row_but_is_reported(self):
        text = "\n".join(["## Commands", "", "| Purpose | Command |", "|---|---|", "| Lint | `a` |", "",
                          "| Type check | `b` |", ""])
        self.assertEqual([c["purpose"] for c in C.parse_checks(text)], ["Lint"])
        self.assertEqual(C.skipped_rows(text), ["Type check (outside a table: a table ends at a blank line)"])


class CheckCliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = make_project(self.tmp)

    def project(self, commands=(), guards=()):
        with open(os.path.join(self.root, "CLAUDE.md"), "w") as f:
            f.write(claude_md(commands, guards))
        git(self.root, "add", "-A")

    def write_claude(self, text):
        with open(os.path.join(self.root, "CLAUDE.md"), "w") as f:
            f.write(text)
        git(self.root, "add", "-A")

    def receipt_file(self, tree):
        return os.path.join(self.root, ".tidi", "runtime", "receipts", f"{tree}.json")

    def tree(self):
        out = run_cli(self.root, "snapshot").stdout
        return out.split("tree:", 1)[1].split()[0]

    def receipts(self):
        return glob.glob(os.path.join(self.root, ".tidi", "runtime", "receipts", "*.json"))

    def receipt(self, tree):
        with open(os.path.join(self.root, ".tidi", "runtime", "receipts", f"{tree}.json")) as f:
            return json.load(f)

    def test_passing_checks_write_a_receipt_and_verify_passes(self):
        self.project([("Lint", py("pass")), ("Unit tests", "`" + py("print('Ran 3 tests')") + "`")],
                     [("Import boundaries", py("pass"))])
        tree = self.tree()
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("pass  Lint", r.stdout)
        data = self.receipt(tree)
        self.assertIs(data["passed"], True)
        self.assertEqual(data["tree"], tree)
        self.assertEqual([c["purpose"] for c in data["checks"]], ["Lint", "Unit tests", "Import boundaries"])
        self.assertEqual([c["exit"] for c in data["checks"]], [0, 0, 0])
        v = run_cli(self.root, "check", "--verify")
        self.assertEqual(v.returncode, 0, v.stdout + v.stderr)
        self.assertIn(f"tree:{tree} (3 checks)", v.stdout)
        self.assertIn("covers: Lint, Unit tests\n", v.stdout)
        self.assertIn("guards: Import boundaries", v.stdout)
        for entry in data["checks"]:
            self.assertEqual(set(entry), {"purpose", "source", "cmd_hash", "exit", "sec"})
        self.assertEqual([c["source"] for c in data["checks"]], ["commands", "commands", "guards"])
        self.assertEqual(data["checks"][0]["cmd_hash"], hashlib.sha256(py("pass").encode()).hexdigest()[:16])

    def test_a_failing_check_stops_the_run_and_verify_fails(self):
        marker = os.path.join(self.tmp, "second-ran")
        self.project([("Lint", py("import sys; sys.exit(3)")),
                      ("Unit tests", py(f"open({marker!r}, 'w').write('x')"))])
        tree = self.tree()
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(marker))
        data = self.receipt(tree)
        self.assertIs(data["passed"], False)
        self.assertEqual([c["exit"] for c in data["checks"]], [3, None])
        v = run_cli(self.root, "check", "--verify")
        self.assertEqual(v.returncode, 1)

    def test_a_failing_check_shows_the_end_of_its_output(self):
        self.project([("Lint", py("print('line-one'); print('the-reason-it-failed'); raise SystemExit(1)"))])
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("fail  Lint", r.stdout)
        self.assertIn("the-reason-it-failed", r.stdout)

    def test_an_edit_after_the_check_invalidates_the_receipt(self):
        self.project([("Lint", py("pass"))])
        self.assertEqual(run_cli(self.root, "check").returncode, 0)
        with open(os.path.join(self.root, "app.py"), "a") as f:
            f.write("print('more')\n")
        v = run_cli(self.root, "check", "--verify")
        self.assertEqual(v.returncode, 1)
        self.assertIn(f"no passing receipt for tree:{self.tree()}", v.stdout + v.stderr)

    def test_a_command_that_edits_a_tracked_file_leaves_no_receipt(self):
        self.project([("Lint", py("open('app.py', 'a').write('# fixed\\n')"))])
        before = self.tree()
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("code changed while the checks ran (during Lint): ignore or commit the generated file, "
                      "then run check again", r.stdout + r.stderr)
        self.assertEqual(self.receipts(), [])
        self.assertNotEqual(before, self.tree())
        self.assertEqual(run_cli(self.root, "check", "--verify").returncode, 1)

    def test_an_edit_that_a_later_check_would_undo_stops_the_run_and_leaves_no_receipt(self):
        undo = py("s = open('app.py').read(); open('app.py', 'w').write(s.replace('# fixed\\n', ''))")
        self.project([("Lint", py("open('app.py', 'a').write('# fixed\\n')")), ("Unit tests", undo)])
        before = self.tree()
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("(during Lint)", r.stdout + r.stderr)
        self.assertNotEqual(self.tree(), before)  # the second check never ran, so nothing restored the file
        self.assertEqual(self.receipts(), [])
        self.assertEqual(run_cli(self.root, "check", "--verify").returncode, 1)

    def test_docs_only_change_keeps_the_receipt_valid(self):
        self.project([("Lint", py("pass"))])
        self.assertEqual(run_cli(self.root, "check").returncode, 0)
        with open(os.path.join(self.root, "README.md"), "w") as f:
            f.write("only words\n")
        self.assertEqual(run_cli(self.root, "check", "--verify").returncode, 0)

    def test_no_claude_md_or_no_rows_exit_2(self):
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("no checks found", r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.project([("Install", py("pass")), ("Lint", "_( )_")])
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("no checks found", r.stdout + r.stderr)
        self.assertEqual(self.receipts(), [])

    def test_verify_with_no_runtime_dir_exits_1_without_a_traceback(self):
        self.assertFalse(os.path.exists(os.path.join(self.root, ".tidi", "runtime")))
        v = run_cli(self.root, "check", "--verify")
        self.assertEqual(v.returncode, 1)
        self.assertNotIn("Traceback", v.stderr)
        self.assertIn("no passing receipt", v.stdout + v.stderr)

    def test_a_damaged_receipt_is_no_receipt(self):
        self.project([("Lint", py("pass"))])
        tree = self.tree()
        self.assertEqual(run_cli(self.root, "check").returncode, 0)
        with open(os.path.join(self.root, ".tidi", "runtime", "receipts", f"{tree}.json"), "w") as f:
            f.write("{not json")
        v = run_cli(self.root, "check", "--verify")
        self.assertEqual(v.returncode, 1)
        self.assertNotIn("Traceback", v.stderr)

    def test_a_missing_command_is_a_failed_check_not_a_traceback(self):
        self.project([("Lint", "tidi-no-such-command-xyz")])
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)


    def test_a_piped_command_whose_first_part_fails_is_a_failed_check(self):
        self.project([("Lint", "`false \\| cat`")])
        tree = self.tree()
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIs(self.receipt(tree)["passed"], False)
        self.assertEqual(run_cli(self.root, "check", "--verify").returncode, 1)

    def test_a_pipe_without_bash_is_a_failed_check_with_the_warning(self):
        with mock.patch.object(C.shutil, "which", return_value=None):
            res, changed = C.run_checks(self.root, [{"purpose": "Lint", "command": "false | cat", "source": "commands"},
                                                    {"purpose": "Build", "command": "true", "source": "commands"}])
        self.assertIsNone(changed)
        self.assertEqual([r["exit"] for r in res], [1, None])
        self.assertIn("no bash", res[0]["tail"])
        self.assertIn("pipe", res[0]["tail"])
        with mock.patch.object(C.shutil, "which", return_value=None):
            res, _ = C.run_checks(self.root, [{"purpose": "Lint", "command": "true", "source": "commands"}])
        self.assertEqual(res[0]["exit"], 0)

    def test_a_command_with_a_nul_byte_is_a_failed_check_not_a_traceback(self):
        self.write_claude("## Commands\n\n| Purpose | Command |\n|---|---|\n| Lint | `true\0` |\n")
        tree = self.tree()
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn("NUL", r.stdout)
        self.assertIs(self.receipt(tree)["passed"], False)

    def test_the_receipt_holds_no_command_text_and_no_output_text(self):
        self.project([("Lint", "`echo --password FakePass123; true`"),
                      ("Unit tests", py("print('Ran 3 tests token=fakevalue12345')"))])
        tree = self.tree()
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(self.receipt_file(tree)) as f:
            text = f.read()
        for secret in ("FakePass123", "fakevalue12345", "echo", "Ran 3 tests"):
            self.assertNotIn(secret, text)
            self.assertNotIn(secret, r.stdout + r.stderr)
        self.assertEqual(run_cli(self.root, "check", "--verify").returncode, 0)

    def test_a_token_looking_purpose_is_redacted_in_the_receipt_and_in_printed_lines(self):
        token = "ghp_" + "C" * 24
        self.project([], [(token, py("pass"))])
        tree = self.tree()
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(self.receipt_file(tree)) as f:
            text = f.read()
        self.assertNotIn(token, text + r.stdout + r.stderr)
        self.assertIn("[REDACTED]", text)
        v = run_cli(self.root, "check", "--verify")
        self.assertEqual(v.returncode, 0, v.stdout + v.stderr)
        self.assertNotIn(token, v.stdout + v.stderr)

    def test_a_guards_row_named_lint_is_not_listed_as_covering_lint(self):
        self.project([("Unit tests", py("pass"))], [("Lint", py("pass"))])
        self.assertEqual(run_cli(self.root, "check").returncode, 0)
        v = run_cli(self.root, "check", "--verify")
        self.assertEqual(v.returncode, 0, v.stdout + v.stderr)
        self.assertIn("covers: Unit tests\n", v.stdout)
        self.assertNotIn("covers: Lint", v.stdout)
        self.assertIn("guards: Lint", v.stdout)

    def test_a_receipt_written_as_a_guard_row_cannot_stand_in_for_a_commands_row(self):
        self.project([], [("Lint", py("pass"))])
        tree = self.tree()
        self.assertEqual(run_cli(self.root, "check").returncode, 0)
        self.project([("Lint", py("pass"))])
        self.assertEqual(run_cli(self.root, "check", "--verify").returncode, 1)
        self.assertEqual(self.receipt(tree)["checks"][0]["source"], "guards")

    def test_a_pipeline_whose_text_mentions_pipefail_still_fails_when_the_first_part_fails(self):
        self.project([("Lint", "`false \\| cat # pipefail`")])
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(run_cli(self.root, "check", "--verify").returncode, 1)

    def test_the_start_hash_is_taken_once_so_a_change_after_the_first_check_is_seen(self):
        self.project([("Lint", py("pass")), ("Unit tests", py("pass"))])
        rt = L.Runtime(self.root)
        out, err = io.StringIO(), io.StringIO()
        calls = []

        def hashes(_wf):  # A the first time, B ever after: the code changes under the first check
            calls.append(1)
            return {"code": "A" if len(calls) == 1 else "B"}

        with mock.patch.object(L.Runtime, "hashes", side_effect=hashes):
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = L.cmd_check(rt, mock.Mock(verify=False), None)
        self.assertEqual(code, 1, out.getvalue() + err.getvalue())
        self.assertIn("code changed while the checks ran (during Lint)", err.getvalue())
        self.assertEqual(self.receipts(), [])

    def test_an_indented_example_right_under_a_guards_row_is_never_run(self):
        marker = os.path.join(self.tmp, "indented-ran")
        example = py(f"open({marker!r}, chr(119)).write(chr(120))")
        self.write_claude("## Guards\n\n| Guard | Catches | Command |\n|---|---|---|\n"
                          f"| Boundaries | x | {py('pass')} |\n    | Example | x | {example} |\n")
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(marker))

    def test_a_row_without_a_leading_pipe_inside_a_table_fails_the_check_closed(self):
        self.write_claude("## Commands\n\n| Purpose | Command |\n|---|---|\n| Lint | `true` |\nUnit tests | `true` |\n")
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("Commands", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(self.receipts(), [])

    def test_not_run_lines_are_printed_on_the_no_checks_path_too(self):
        self.project([("Typecheck", py("pass")), ("Unit tests (Vitest)", "_( )_")])
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("not run: Typecheck", r.stdout)

    def test_a_row_after_a_blank_line_in_a_table_is_shown_as_not_run(self):
        self.write_claude("## Commands\n\n| Purpose | Command |\n|---|---|\n| Lint | `true` |\n\n| Type check | `false` |\n")
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("not run: Type check (outside a table", r.stdout)

    def test_a_unit_tests_row_with_a_suffix_runs_and_fails_the_check(self):
        self.project([("Lint", py("pass")), ("Unit tests (Vitest)", py("raise SystemExit(1)"))])
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("fail  Unit tests", r.stdout)

    def test_a_receipt_with_an_empty_checks_list_does_not_verify_even_when_claude_md_lists_none(self):
        self.project([("Lint", py("pass"))])
        tree = self.tree()
        self.assertEqual(run_cli(self.root, "check").returncode, 0)
        good = self.receipt(tree)
        self.project([("Install", py("pass"))])
        with open(self.receipt_file(tree), "w") as f:
            json.dump(dict(good, checks=[]), f)
        v = run_cli(self.root, "check", "--verify")
        self.assertEqual(v.returncode, 1, v.stdout + v.stderr)
        self.assertNotIn("Traceback", v.stderr)

    def test_a_row_with_the_wrong_cell_count_fails_the_check_and_runs_nothing(self):
        marker = os.path.join(self.tmp, "ran")
        self.write_claude("## Commands\n\n| Purpose | Command |\n|---|---|\n"
                          f"| Lint | `false` | {py(f'open({marker!r}, chr(119)).write(chr(120))')} |\n")
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("Commands row", r.stderr)
        self.assertIn("Lint", r.stderr)
        self.assertNotIn("`false`", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertFalse(os.path.exists(marker))
        self.assertEqual(self.receipts(), [])

    def test_a_misnamed_commands_row_is_reported_as_not_run(self):
        self.project([("Typecheck", py("pass")), ("Lint", py("pass"))])
        r = run_cli(self.root, "check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("not run: Typecheck", r.stdout)
        self.assertNotIn("not run: Lint", r.stdout)

    def test_a_deleted_then_restored_lint_row_invalidates_the_receipt(self):
        self.project([("Unit tests", py("pass"))])
        self.assertEqual(run_cli(self.root, "check").returncode, 0)
        self.project([("Lint", py("pass")), ("Unit tests", py("pass"))])
        v = run_cli(self.root, "check", "--verify")
        self.assertEqual(v.returncode, 1, v.stdout + v.stderr)
        self.assertIn("CLAUDE.md", v.stdout + v.stderr)

    def test_a_changed_command_in_claude_md_invalidates_the_receipt(self):
        self.project([("Lint", py("pass"))])
        self.assertEqual(run_cli(self.root, "check").returncode, 0)
        self.project([("Lint", py("pass") + " --changed")])
        v = run_cli(self.root, "check", "--verify")
        self.assertEqual(v.returncode, 1, v.stdout + v.stderr)
        self.assertNotIn("Traceback", v.stderr)

    def test_a_missing_or_unparseable_claude_md_means_no_passing_receipt(self):
        self.project([("Lint", py("pass"))])
        self.assertEqual(run_cli(self.root, "check").returncode, 0)
        self.write_claude("## Commands\n\n| Purpose | Command |\n|---|---|\n| Lint | a | b |\n")
        v = run_cli(self.root, "check", "--verify")
        self.assertEqual(v.returncode, 1, v.stdout + v.stderr)
        self.assertNotIn("Traceback", v.stderr)
        git(self.root, "rm", "-q", "-f", "CLAUDE.md")
        v = run_cli(self.root, "check", "--verify")
        self.assertEqual(v.returncode, 1, v.stdout + v.stderr)
        self.assertNotIn("Traceback", v.stderr)

    def test_a_malformed_receipt_never_verifies_and_never_gives_a_traceback(self):
        self.project([("Lint", py("pass"))])
        tree = self.tree()
        self.assertEqual(run_cli(self.root, "check").returncode, 0)
        good = self.receipt(tree)
        entry = good["checks"][0]
        bad = {"checks is a number": {"checks": 1}, "empty checks list": {"checks": []},
               "checks missing": {"checks": None}, "entry is a string": {"checks": ["Lint"]},
               "non-zero exit": {"checks": [dict(entry, exit=1)]}, "exit is null": {"checks": [dict(entry, exit=None)]},
               "exit is true": {"checks": [dict(entry, exit=True)]}, "exit is a string": {"checks": [dict(entry, exit="0")]},
               "hash missing": {"checks": [{k: v for k, v in entry.items() if k != "cmd_hash"}]},
               "source missing": {"checks": [{k: v for k, v in entry.items() if k != "source"}]},
               "source is unknown": {"checks": [dict(entry, source="elsewhere")]},
               "purpose is a list": {"checks": [dict(entry, purpose=["Lint"])]},
               "tree is another": {"tree": "0" * 16}}
        for name, change in bad.items():
            with self.subTest(name):
                with open(self.receipt_file(tree), "w") as f:
                    json.dump(dict(good, **change), f)
                v = run_cli(self.root, "check", "--verify")
                self.assertEqual(v.returncode, 1, v.stdout + v.stderr)
                self.assertNotIn("Traceback", v.stderr)
        for name, text in (("a list", "[]"), ("a number", "7"), ("null", "null")):
            with self.subTest(name):
                with open(self.receipt_file(tree), "w") as f:
                    f.write(text)
                v = run_cli(self.root, "check", "--verify")
                self.assertEqual(v.returncode, 1, v.stdout + v.stderr)
                self.assertNotIn("Traceback", v.stderr)


def flat(text):
    """The text with every run of whitespace as one space, so a phrase still matches after a line wrap."""
    return " ".join(text.split())


class TrackedFilesTest(unittest.TestCase):
    """`Runtime._tracked` and `_hash_files` with a file name that is not UTF-8 (a Linux checkout can have one)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.rt = L.Runtime(make_project(self.tmp))

    def test_non_utf8_names_are_read_as_bytes_and_decoded_with_fsdecode(self):
        done = mock.Mock(returncode=0, stdout=b"app.py\0caf\xe9.py\0")
        with mock.patch.object(L.subprocess, "run", return_value=done):
            names = self.rt._tracked()
        self.assertEqual(names, ["app.py", os.fsdecode(b"caf\xe9.py")])

    def test_hashing_a_non_utf8_name_does_not_raise(self):
        name = os.fsdecode(b"caf\xe9.py")
        with mock.patch.object(L.os.path, "isfile", return_value=True), mock.patch.object(L.os.path, "islink", return_value=False), \
                mock.patch("builtins.open", mock.mock_open(read_data=b"x")):
            self.assertEqual(len(self.rt._hash_files([name])), 16)

    def test_an_unreadable_listing_is_a_clean_refusal(self):
        with mock.patch.object(L.subprocess, "run", side_effect=OSError("git is gone")):
            with self.assertRaises(L.TidiError):
                self.rt._tracked()
        with mock.patch.object(L.os.path, "isfile", return_value=True), mock.patch.object(L.os.path, "islink", return_value=False), \
                mock.patch("builtins.open", side_effect=PermissionError("denied")):
            with self.assertRaises(L.TidiError):
                self.rt._hash_files(["a.py"])


class ConsumersTest(unittest.TestCase):
    LINT = "skip the lint command only when the `covers:` line lists `Lint`"
    TYPECHECK = "skip the typecheck only when it lists `Type check`"
    RUN = "python3 .tidi/scripts/tidi_local.py check --verify"

    def test_git_manager_verifies_the_receipt_and_never_runs_check(self):
        _, body = agent("git-manager")
        body = flat(body)
        for text in (self.RUN, self.LINT, "Never run `check` yourself", "Lint must pass"):
            self.assertIn(text, body)
        self.assertNotIn("skip the typecheck", body)

    def test_commit_and_draft_commit_verify_the_receipt_and_skip_only_what_it_covers(self):
        for name in ("commit", "draft-commit"):
            body = flat(read(".claude", "commands", f"{name}.md"))
            for text in (self.RUN, self.LINT, self.TYPECHECK, "exit 0 means the `covers:` line lists what passed on exactly this code"):
                self.assertIn(text, body, name)

    def test_guard_writes_the_receipt_twice_and_does_not_revert_on_a_changed_tree(self):
        text = flat(read(".claude", "commands", "guard.md"))
        self.assertGreaterEqual(text.count("python3 .tidi/scripts/tidi_local.py check`"), 2)
        self.assertIn("exit 2", text)
        self.assertIn("so the receipt covers the final code", text)
        self.assertIn("code changed while the checks ran", text)
        self.assertIn("is not a red check and not a reason to revert the simplification", text)
        self.assertGreaterEqual(text.count("`not run:` line means that Commands row was NOT checked"), 2)


if __name__ == "__main__":
    unittest.main()
