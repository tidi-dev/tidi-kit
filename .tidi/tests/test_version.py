"""The release version is written in three places; they must agree."""
import re
import unittest

from test_agents import read  # the helper only, never a TestCase, so no test runs twice

RELEASE = "2.13.0"


class VersionTest(unittest.TestCase):
    def test_version_readme_and_changelog_agree(self):
        version = read("VERSION").strip()
        readme = re.search(r"\*\*Version:\*\* (\S+)", read("README.md"))
        changelog = re.search(r"^## (\S+) \(", read("CHANGELOG.md"), re.MULTILINE)
        self.assertIsNotNone(readme, "README.md has no **Version:** line")
        self.assertIsNotNone(changelog, "CHANGELOG.md has no `## X (` heading")
        self.assertEqual(version, readme.group(1))
        self.assertEqual(version, changelog.group(1))
        self.assertEqual(version, RELEASE)


if __name__ == "__main__":
    unittest.main()
