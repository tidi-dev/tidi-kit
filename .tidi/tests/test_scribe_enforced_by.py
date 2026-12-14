"""The scribe proposes a tool-enforced rule before a prose one, and says what enforces a new rule.

Static string checks: they do not run the scribe. They stop the `Enforced by:` field and the "can a tool decide
this?" question drifting out of the scribe, the rule docs and the rule files.
"""
import unittest

from test_agents import agent, read  # the two helpers only, never a TestCase, so no test runs twice


class EnforcedByTest(unittest.TestCase):
    def test_scribe_asks_whether_a_tool_can_decide_before_a_prose_rule(self):
        body = agent("scribe")[1]
        for must in ("can a tool decide this?", "*Enforced by:*", "prose only", "lint rule", "hook",
                     "Never edit `.claude/handbook/`"):
            self.assertIn(must, body)
        self.assertIn("Before you write a prose rule, ask: can a tool decide this?", body)
        self.assertLess(body.index("can a tool decide this?"),
                        body.index("Only when no tool can decide it, write `*Enforced by:* prose only`"))
        self.assertIn("type check", body)
        self.assertIn("lint rule (none installed: add as a task)", body)

    def test_scribe_only_proposes_the_tool_it_never_builds_it(self):
        fm, body = agent("scribe")
        self.assertIn("never write the lint rule", body)
        tools = {t.strip() for t in fm["tools"].split(",")}
        self.assertNotIn("Bash", tools)

    def test_dev_rules_doc_explains_the_field(self):
        text = read("docs", "dev-rules.md")
        self.assertIn("Enforced by", text)
        self.assertIn("prose only", text)
        self.assertIn("type check", text)
        self.assertIn("lint rule (none installed: add as a task)", text)

    def test_the_kit_rules_are_not_rewritten(self):
        for name in ("dev-rules.md", "dev-rules-be.md", "dev-rules-fe.md"):
            for line in read(".claude", "rules", name).splitlines():
                if line.startswith("- **R"):
                    self.assertNotIn("*Enforced by:*", line, f"{name}: {line[:20]}")


if __name__ == "__main__":
    unittest.main()
