"""The reviewer says how a tool could have caught each finding; the lead collects the guard candidates.

Static string checks: they do not run an agent. They stop the `Prevent by:` line, the `Follow-up:` line and the
`Guard candidates` step drifting out of the agent files and the protocol.
"""
import unittest

from test_agents import agent, read  # the two helpers only, never a TestCase, so no test runs twice

KINDS = ("type", "lint", "test", "hook", "none")


def section(text, start, end=None):
    """The part of `text` from the heading `start` to the next heading `end` (or the end)."""
    i = text.index(start)
    j = text.index(end, i + len(start)) if end else len(text)
    return text[i:j]


class PreventByTest(unittest.TestCase):
    def test_tailor_findings_carry_a_prevent_by_line_with_the_five_kinds(self):
        body = agent("tailor")[1]
        findings = section(body, "## Findings", "Verdict:")
        self.assertIn("Prevent by:", findings)
        sub_bullet = next(line for line in findings.splitlines() if line.strip().startswith("- Prevent by:"))
        note = section(body, "- **Prevent by:**", "- **Severity:**")
        for kind in KINDS:
            self.assertIn(kind, sub_bullet)
            self.assertIn(f"`{kind}` =", note)
        self.assertLess(findings.index("If we skip it"), findings.index("Prevent by:"))
        self.assertIn("names the reason", note)

    def test_protocol_has_a_follow_up_line_and_the_reviewer_sends_prevent_by(self):
        text = read(".claude", "skills", "orc", "references", "team-protocol.md")
        self.assertIn("Follow-up:", section(text, "## Hand-off evidence", "\n## "))
        self.assertIn("Prevent by:", section(text, "## Reviewer (`reviewer`)"))

    def test_workflow_lists_guard_candidates_and_asks_once(self):
        text = read(".claude", "skills", "orc", "references", "standard-workflow.md")
        for must in ("Guard candidates", "lint", "type", "hook", "scribe"):
            self.assertIn(must, text)
        step = section(text, "Guard candidates", "## Step 4")
        self.assertIn("once", step)
        self.assertIn("Follow-up:", text)

    def test_scribe_starts_from_the_reviewers_prevent_by_and_keeps_its_question(self):
        body = agent("scribe")[1]
        self.assertIn("Prevent by:", body)
        self.assertIn("Before you write a prose rule, ask: can a tool decide this?", body)
