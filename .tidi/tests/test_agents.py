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


RULES = os.path.join(KIT, ".claude", "rules")


def read(*parts):
    with open(os.path.join(KIT, *parts)) as f:
        return f.read()


class DevRulesAndScribeTest(unittest.TestCase):
    def test_rule_files_exist_are_short_and_every_rule_has_an_id_and_status(self):
        all_ids = []
        for name in ("dev-rules.md", "dev-rules-be.md", "dev-rules-fe.md"):
            text = read(".claude", "rules", name)
            self.assertLessEqual(len(text.splitlines()), 60, f"{name} is read at every spawn; keep it short")
            ids = re.findall(r"^- \*\*(R\d+) `(candidate|active)`\*\*", text, re.M)
            self.assertTrue(ids, name)
            all_ids += [i[0] for i in ids]
        # one counter for every rule file: R1, R2, ... in order, no gaps, no duplicates, no old G/P/B/F ids
        self.assertEqual(all_ids, [f"R{i}" for i in range(1, len(all_ids) + 1)])
        for name in ("dev-rules.md", "dev-rules-be.md", "dev-rules-fe.md"):
            self.assertFalse(re.search(r"^- \*\*[GPBF]\d+ ", read(".claude", "rules", name), re.M), name)

    def test_the_handbook_index_lists_real_topics_with_ids_and_stays_small(self):
        index = read(".claude", "handbook", "INDEX.md")
        topics = re.findall(r"^\| `([\w-]+\.md)` \|", index, re.M)
        self.assertEqual(set(topics), {"naming.md", "functions.md", "hygiene.md", "design.md"})
        for name in topics:
            text = read(".claude", "handbook", name)
            self.assertLessEqual(len(text.splitlines()), 150, f"{name}: split it into two topics")
            for entry in re.split(r"(?m)^(?=- \*\*[A-Z]+-\d+\*\* )", text)[1:]:
                self.assertTrue(re.search(r"(?ms)^\s*Bad:\s*\n\s*```ts\n.*?```.*?^\s*Good:\s*\n\s*```ts\n.*?```", entry),
                                f"{name}: every entry needs a bad and a good example: {entry[:40]}")
            ids = re.findall(r"^- \*\*([A-Z]+-\d+)\*\* ", text, re.M)
            self.assertTrue(ids, name)
            self.assertEqual(len(set(ids)), len(ids), f"{name}: duplicate id")
        self.assertEqual({f for f in os.listdir(os.path.join(KIT, ".claude", "handbook"))}, set(topics) | {"INDEX.md"})
        prefixes = {"naming.md": ("NAME", 3), "functions.md": ("FUNC", 4), "hygiene.md": ("HYG", 5), "design.md": ("DES", 4)}
        for name, (prefix, count) in prefixes.items():       # each topic has its own prefix and its own counter
            ids = re.findall(r"^- \*\*([A-Z]+-\d+)\*\* ", read(".claude", "handbook", name), re.M)
            self.assertEqual(ids, [f"{prefix}-{i}" for i in range(1, count + 1)], name)

    def test_design_topic_keeps_legacy_removal_in_its_own_task(self):
        design = read(".claude", "handbook", "design.md")
        entry = re.split(r"(?m)^(?=- \*\*[A-Z]+-\d+\*\* )", design)
        des3 = [e for e in entry if e.startswith("- **DES-3**")]
        self.assertEqual(len(des3), 1)
        self.assertIn("Removing a legacy API or pattern is its own task in an approved plan", des3[0])
        self.assertIn("leave it and report it", des3[0])
        self.assertLess(des3[0].index("its own task"), des3[0].index("leave it and report it"))
        des4 = [e for e in entry if e.startswith("- **DES-4**")]
        self.assertEqual(len(des4), 1)
        self.assertIn("$$$ARGS", des4[0])
        self.assertIn("--update-all", des4[0])
        self.assertIn("--pattern 'getUser($$$ARGS)' --rewrite 'fetchUser($$$ARGS)' --update-all", des4[0])
        self.assertTrue(re.search(r"(?m)^\| `design\.md` \|.*\| `DES-n` \|$", read(".claude", "handbook", "INDEX.md")))

    def test_handbook_docs_do_not_hand_the_handbook_to_the_scribe(self):
        row = [l for l in read("README.md").splitlines() if l.startswith("| `.claude/handbook/`")]
        self.assertEqual(len(row), 1)
        self.assertNotIn("through the scribe", row[0])
        self.assertIn("each entry approved by the user", row[0])
        self.assertNotIn("the scribe splits", read("docs", "handbook.md"))

    def test_handbook_is_read_by_developers_and_reviewer_and_never_edited_by_the_scribe(self):
        for name in ("developer", "be-developer", "fe-developer", "nextjs-fe-developer", "tailor"):
            self.assertIn(".claude/handbook/INDEX.md", agent(name)[1], name)
        scribe = agent("scribe")[1]
        self.assertIn("Never edit `.claude/handbook/`", scribe)            # the scribe feeds rules only
        self.assertIn("`R1`", scribe)
        for name in ("developer", "be-developer", "fe-developer", "nextjs-fe-developer", "po", "ba"):
            self.assertNotIn("handbook/*.md", agent(name)[1])

    def test_modules_wait_for_the_foundation_to_be_approved_not_only_done(self):
        self.assertIn("(approved)", agent("ba")[1])
        self.assertIn("REVIEW_APPROVED", agent("ba")[1])
        flow = read(".claude", "skills", "orc", "references", "standard-workflow.md")
        self.assertIn("is **approved**", flow)
        self.assertIn("Foundation hand-offs first", read(".claude", "skills", "orc", "references", "team-protocol.md"))

    def test_contract_is_owned_by_the_ba_and_developers_never_edit_plans(self):
        ba = agent("ba")[1]
        for must in ("contract.md", "Foundation first, then modules", "SF-n", "Contract changes"):
            self.assertIn(must, ba)
        self.assertIn("Do not write the contract", agent("po")[1])
        for name in ("developer", "be-developer", "fe-developer", "nextjs-fe-developer"):
            self.assertIn("plans/", agent(name)[1], name)
        for name in ("be-developer", "fe-developer"):
            self.assertIn("Foundation or module", agent(name)[1], name)

    def test_the_rules_from_the_feedback_are_all_there(self):
        ids = []
        for name in ("dev-rules.md", "dev-rules-be.md", "dev-rules-fe.md"):
            ids += re.findall(r"^- \*\*(R\d+) ", read(".claude", "rules", name), re.M)
        self.assertEqual(len(ids), 29)          # the 22 rules of the Game Cards draft plus 7 from the HRMS run

    def test_developers_the_reviewer_po_and_ba_are_told_to_read_them(self):
        for name, needle in (("be-developer", "dev-rules-be.md"), ("fe-developer", "dev-rules-fe.md"),
                             ("developer", "dev-rules.md"), ("nextjs-fe-developer", "dev-rules-fe.md"),
                             ("po", "dev-rules.md"), ("ba", "dev-rules.md"), ("tailor", "dev-rules")):
            _, body = agent(name)
            self.assertIn(needle, body, name)

    def test_the_scribe_is_wired_and_cannot_run_commands_or_touch_code(self):
        fm, body = agent("scribe")
        self.assertEqual((fm["name"], fm["model"]), ("scribe", "sonnet"))
        tools = {t.strip() for t in fm["tools"].split(",")}
        self.assertNotIn("Bash", tools)
        self.assertNotIn("SendMessage", tools)            # a step, not a teammate
        for must in ("propose", "apply", "dev-rules", "approved", "Never edit code"):
            self.assertIn(must, body)
        with open(os.path.join(KIT, ".tidi", "config.json")) as f:
            cfg = json.load(f)
        self.assertEqual(cfg["roles"]["scribe"]["agent"], "scribe")
        for lvl in ("2", "3", "4"):
            self.assertIn("scribe", cfg["levels"][lvl]["roles"])
        for lvl in ("0", "1"):
            self.assertNotIn("scribe", cfg["levels"][lvl]["roles"])

    def test_the_reviewer_checklist_and_hand_off_evidence_are_in_the_protocol(self):
        _, tailor = agent("tailor")
        for must in ("Trace table", "Mutation that turns it red", "scratch copy", "trace check", "snapshot",
                     "destructive"):
            self.assertIn(must, tailor)
        proto = read(".claude", "skills", "orc", "references", "team-protocol.md")
        for must in ("Hand-off evidence", "tree:<hash>", "Class sweep", "Quiet when idle", "of defect, not one line",
                     "tidi trace check"):
            self.assertIn(must, proto)

    def test_workflow_text_matches_the_commands_that_exist(self):
        flow = read(".claude", "skills", "orc", "references", "standard-workflow.md")
        skill = read(".claude", "skills", "orc", "SKILL.md")
        for must in ("tidi audit accept", "tidi round extend audit", "tidi baseline", "Start `reviewer` FIRST",
                     "Step 4b", "scribe", "trace check", "Cleanup list"):
            self.assertIn(must, flow)
        for must in ("tidi round extend", "tidi audit accept", "ACCEPTED"):
            self.assertIn(must, skill)
        self.assertIn("Fast path (simple demo)", read(".claude", "skills", "blueprint-gate", "SKILL.md"))

    def test_claude_template_starts_with_the_four_working_rules_before_the_stack(self):
        text = read(".claude", "templates", "CLAUDE.template.md")
        self.assertIn("## How to work", text)
        self.assertLess(text.index("## How to work"), text.index("## Stack"))
        section = text[text.index("## How to work"):text.index("## Stack")]
        for rule in ("Think before coding", "Simplicity first", "Surgical changes", "Goal-driven execution"):
            self.assertIn(f"**{rule}.", section)

    def test_audit_defaults_to_two_rounds(self):
        with open(os.path.join(KIT, ".tidi", "config.json")) as f:
            self.assertEqual(json.load(f)["limits"]["audit_rounds"], 2)


class WebPlatformGuidanceTest(unittest.TestCase):
    """The offline UI guidance skill: index, ids, cross-references, wiring into both frontend agents, and the
    two search commands that stand in for a style check."""

    SKILL = os.path.join(SKILLS, "web-platform-guidance")
    GUIDES = os.path.join(SKILL, "guides")
    ID = r"[A-Z][A-Z0-9]*-\d+"

    def guide_files(self):
        return sorted(f for f in os.listdir(self.GUIDES) if f.endswith(".md"))

    def test_index_lists_exactly_the_guides_that_exist(self):
        skill = read(".claude", "skills", "web-platform-guidance", "SKILL.md")
        self.assertTrue(skill.startswith("---\nname: web-platform-guidance\n"))
        listed = re.findall(r"^\| `guides/([\w-]+\.md)` \|", skill, re.M)
        self.assertEqual(sorted(listed), self.guide_files())
        self.assertTrue(os.path.isfile(os.path.join(self.SKILL, "PROVENANCE.md")))

    def test_guides_stay_short_and_ids_are_sequential_with_one_prefix_each(self):
        prefixes = {}
        for name in self.guide_files():
            text = read(".claude", "skills", "web-platform-guidance", "guides", name)
            self.assertLessEqual(len(text.splitlines()), 200, f"{name}: split it")
            ids = re.findall(rf"^- \*\*({self.ID})\*\*", text, re.M)
            if name == "support.md":
                self.assertEqual(ids, [])
                continue
            prefix = ids[0].rsplit("-", 1)[0]
            self.assertEqual(ids, [f"{prefix}-{i}" for i in range(1, len(ids) + 1)], name)
            self.assertNotIn(prefix, prefixes, f"{name}: prefix {prefix} already used by {prefixes.get(prefix)}")
            prefixes[prefix] = name

    def test_every_id_mentioned_in_the_skill_resolves(self):
        defined, mentioned = set(), set()
        for name in self.guide_files() + ["../SKILL.md"]:
            text = read(".claude", "skills", "web-platform-guidance", "guides", name)
            defined |= set(re.findall(rf"^- \*\*({self.ID})\*\*", text, re.M))
            mentioned |= set(re.findall(rf"\b((?:LOOK|COPY|CSS|TYPE|MOTION|FORM|DLG|CMP|A11Y|PERF|SEC|JS)-\d+)\b", text))
        self.assertEqual(sorted(mentioned - defined), [])

    def test_both_frontend_agents_read_it_and_the_tells_guide(self):
        for name in ("fe-developer", "nextjs-fe-developer"):
            _, body = agent(name)
            self.assertIn("web-platform-guidance", body, name)
            self.assertIn("human-made-ui", body, name)

    def test_the_tells_search_commands_catch_a_generated_look_and_pass_a_plain_one(self):
        import subprocess
        samples = {
            "human-made-ui.md": (['<h1 class="bg-gradient-to-r from-purple-500 text-transparent bg-clip-text">',
                                  '<div class="rounded-2xl shadow-xl hover:scale-105 backdrop-blur">'],
                                 ['<div class="rounded-md border border-gray-200 p-4">']),
            "ui-copy.md": (["<p>Seamless, effortless onboarding</p>", "<p>Oops! Something went wrong.</p>"],
                           ["<p>Could not save. The name is already used.</p>"]),
        }
        for name, (bad, good) in samples.items():
            text = read(".claude", "skills", "web-platform-guidance", "guides", name)
            m = re.search(r'git grep --untracked -n(i?)E "([^"]+)"', text)
            self.assertIsNotNone(m, f"{name}: no search command")
            flags = "-iE" if m.group(1) else "-E"
            for line in bad:
                r = subprocess.run(["grep", flags, m.group(2)], input=line, text=True, capture_output=True)
                self.assertEqual(r.returncode, 0, f"{name}: should flag {line}")
            for line in good:
                r = subprocess.run(["grep", flags, m.group(2)], input=line, text=True, capture_output=True)
                self.assertEqual(r.returncode, 1, f"{name}: should not flag {line}")

    def test_support_table_names_its_data_and_every_row_has_a_known_tier(self):
        text = read(".claude", "skills", "web-platform-guidance", "guides", "support.md")
        self.assertRegex(text, r"`web-features` package \(version \d+\.\d+\.\d+, published \d{4}-\d{2}-\d{2}\)")
        rows = re.findall(r"^\| (.+?) \| `([\w-]+)` \| (\w+) \| ([\d-]*) \| (.+?) \|$", text, re.M)
        self.assertGreaterEqual(len(rows), 60)
        self.assertEqual({r[2] for r in rows}, {"Widely", "Newly", "Limited"})
        for _, fid, tier, since, _ in rows:
            self.assertEqual(bool(since), tier != "Limited", f"{fid}: a Limited feature has no date, the others do")


if __name__ == "__main__":
    unittest.main()
