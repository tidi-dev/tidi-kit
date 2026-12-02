"""Static checks on the kit's agents: they are well formed, wired into the config, and keep their promises.

These do not run an agent. They stop the files drifting apart (a role without an agent, a skill an agent
reads that does not exist, a specialist that lost its Docker rule or gained a framework it must not assume).
"""
import json
import os
import re
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AGENTS = os.path.join(KIT, ".claude", "agents")
SKILLS = os.path.join(KIT, ".claude", "skills")
KNOWN_TOOLS = {"Read", "Write", "Edit", "Bash", "Glob", "Grep", "SendMessage", "WebSearch", "WebFetch"}
FRAMEWORKS = ["nestjs", "express", "fastapi", "django", "flask", "spring", "asp.net", "react", "vue", "angular",
              "svelte", "next.js", "nuxt"]


def agent(name):
    with open(os.path.join(AGENTS, name + ".md")) as f:
        text = f.read()
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    assert m, f"{name}: no frontmatter"
    fm = dict(re.findall(r"^(\w+):\s*(.*)$", m.group(1), re.M))
    return fm, m.group(2)


class SpecialistAgentTest(unittest.TestCase):
    def test_frontmatter_is_valid(self):
        for name in ("be-developer", "fe-developer"):
            fm, _ = agent(name)
            self.assertEqual(fm["name"], name)
            self.assertEqual(fm["model"], "sonnet", "Sonnet is the default; Opus only by recorded escalation")
            self.assertGreater(len(fm["description"]), 60)
            tools = {t.strip() for t in fm["tools"].split(",")}
            self.assertLessEqual(tools, KNOWN_TOOLS)
            self.assertIn("SendMessage", tools)        # direct teammate messaging needs it

    def test_read_skills_exist(self):
        for name in ("be-developer", "fe-developer", "developer"):
            _, body = agent(name)
            for skill in set(re.findall(r"`([a-z][a-z-]+)`", body)):
                if os.path.isdir(os.path.join(SKILLS, skill)):
                    self.assertTrue(os.path.isfile(os.path.join(SKILLS, skill, "SKILL.md")), skill)
        for needed in ("stack-discovery", "test-driven-development", "verification-before-completion"):
            self.assertTrue(os.path.isfile(os.path.join(SKILLS, needed, "SKILL.md")), needed)

    def test_backend_docker_first_policy_is_present(self):
        _, body = agent("be-developer")
        for must in ("Docker first", "pip install", "npm/pnpm/yarn install", "arm64", "docker system prune",
                     "compose down -v", "127.0.0.1", "container_name", "docker system df"):
            self.assertIn(must, body)

    def test_frontend_does_not_inherit_the_backend_docker_mandate(self):
        _, body = agent("fe-developer")
        self.assertIn("do not introduce Docker", body)
        self.assertNotIn("Docker first", body)

    def test_generic_agents_do_not_hardcode_one_framework_as_the_default(self):
        # Frameworks may be named as things NOT to mix up, never as the assumed stack.
        for name in ("be-developer", "fe-developer"):
            _, body = agent(name)
            low = body.lower()
            self.assertIn("stack-discovery", body)
            self.assertLessEqual(sum(low.count(f) for f in FRAMEWORKS), 12, f"{name} names too many frameworks")

    def test_specialists_do_not_commit_or_push(self):
        for name in ("be-developer", "fe-developer"):
            _, body = agent(name)
            self.assertIn("never commit, push", body.lower())

    def test_existing_developers_are_preserved(self):
        for name in ("developer", "nextjs-fe-developer"):
            fm, _ = agent(name)
            self.assertEqual(fm["name"], name)
        _, dev = agent("developer")
        self.assertIn("test-driven-development", dev)


class ConfigWiringTest(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(KIT, ".tidi", "config.json")) as f:
            self.cfg = json.load(f)

    def test_every_role_agent_has_a_file(self):
        for role, spec in self.cfg["roles"].items():
            if "agent" in spec:
                self.assertTrue(os.path.isfile(os.path.join(AGENTS, spec["agent"] + ".md")), f"{role} -> {spec['agent']}")

    def test_specialist_roles_use_sonnet_by_default_and_opus_only_to_escalate(self):
        for role in ("be-developer", "fe-developer"):
            spec = self.cfg["roles"][role]
            self.assertEqual((spec["agent"], spec["model"]), (role, "sonnet"))
            self.assertEqual((spec["routine_model"], spec["escalate_model"]), ("haiku", "opus"))

    def test_levels_only_name_known_roles_and_offer_the_specialists(self):
        for key, lv in self.cfg["levels"].items():
            for role in lv["roles"]:
                self.assertIn(role, self.cfg["roles"], f"level {key}")
            if "developer" in lv["roles"]:
                self.assertIn("be-developer", lv["roles"])
                self.assertIn("fe-developer", lv["roles"])

    def test_generic_developer_is_still_configured(self):
        self.assertEqual(self.cfg["roles"]["developer"]["agent"], "developer")


if __name__ == "__main__":
    unittest.main()
