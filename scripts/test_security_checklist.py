import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REVIEWER = os.path.join(REPO, "skills", "card", "reviewer.md")
CHECKLIST = os.path.join(REPO, "skills", "card", "security-checklist.md")
PHRASES = [
    "shell",
    "file path",
    "query",
    "`eval`",
    "template",
    "HTML",
    "secrets or tokens",
    "logged, printed, committed, or sent",
    "auth",
    "permissions",
    "TLS",
    "CORS",
    "sandbox",
    "Claude settings",
    "commit SHA",
    "contents: read",
    "pull_request_target",
    "branches other than `main`",
    "dependencies",
    "install scripts",
    "from the VM reach the desktop",
]


def read(path):
    with open(path) as f:
        return f.read()


class TestSecurityChecklist(unittest.TestCase):
    def test_reviewer_names_checklist(self):
        # given
        text = read(REVIEWER)

        # when
        match = re.search(r"^10\. \*\*Security:\*\*(.*?)(?=^\S|\Z)", text, re.M | re.S)

        # then
        self.assertIsNotNone(match)
        self.assertIn("<skill-dir>/security-checklist.md", match.group(1) if match else "")

    def test_checklist_covers_every_item(self):
        # given
        text = read(CHECKLIST) if os.path.exists(CHECKLIST) else ""

        for phrase in PHRASES:
            with self.subTest(phrase=phrase):
                # when
                found = phrase in text

                # then
                self.assertTrue(found)


if __name__ == "__main__":
    unittest.main()
