"""The Guards table: the CLAUDE.md template has it, /kickoff proposes it, tailor runs the mutation row of it."""
import unittest

from test_agents import agent, read  # noqa: E402

GUARD_ROWS = (
    "Import and architecture boundaries",
    "Unused exports and dead code",
    "Mutation testing",
    "Hostile-input (fuzz) helper",
    "Other (bundle size, production config, …)",
)


def template():
    return read(".claude", "templates", "CLAUDE.template.md")


def guards_section():
    text = template()
    return text[text.index("## Guards"):text.index("## Architecture")]


class GuardsTest(unittest.TestCase):
    def test_template_has_a_guards_table_after_commands_and_no_other_guards_row(self):
        text = template()
        self.assertIn("## Guards", text)
        self.assertLess(text.index("## Commands"), text.index("## Guards"))
        self.assertLess(text.index("## Guards"), text.index("## Architecture"))
        for row in GUARD_ROWS:
            self.assertIn(row, text)
        self.assertNotIn("Other guards", text)
        self.assertLessEqual(len(text.splitlines()), 120)

    def test_template_tells_the_project_to_delete_rows_it_does_not_use(self):
        self.assertIn("## Guards", template())
        section = guards_section()
        self.assertIn("delete every row", section)
        comment = section[section.index("<!--"):section.index("-->")]
        self.assertIn("_( )_", comment)

    def test_kickoff_proposes_guards_and_never_imposes_or_installs(self):
        text = read(".claude", "commands", "kickoff.md")
        step4 = text[text.index("## Step 4"):text.index("## Step 5")]
        step5 = text[text.index("## Step 5"):text.index("## Step 6")]
        for must in ("Guards", "propose", "Phase 1", "becomes a task in Phase 1 of the plan",
                     "official page was read"):
            self.assertIn(must, step4)
        for must in ("Guards", "no `_( )_` is left", "Never add a dependency"):
            self.assertIn(must, step5)

    def test_tailor_runs_the_projects_mutation_tool_in_every_review_with_a_manual_fallback(self):
        body = agent("tailor")[1]
        review = body[body.index("## Phase 2"):body.index("## Output")]       # every review, not only /orc
        for must in ("Guards table", "Mutation testing", "run it in the scratch copy (never the project's tree)",
                     "changed files", "does not start", "fallback", "Not checked"):
            self.assertIn(must, review)
        for must in ("Trace table", "Mutation that turns it red", "Phase 2 step 3"):    # the /orc checklist keeps its part
            self.assertIn(must, body)

    def test_guard_command_runs_the_guards_table_and_tells_tailor_to_run_mutation_testing(self):
        text = read(".claude", "commands", "guard.md")
        simplify = text[text.index("## 2."):text.index("## 3.")]
        review = text[text.index("## 3."):text.index("**When the data-layer flag")]
        self.assertIn("every command in the Guards table except `Mutation testing`", simplify)
        self.assertIn("`Mutation testing` command from the Guards table", review)
        self.assertIn("scratch copy", review)

if __name__ == "__main__":
    unittest.main()
