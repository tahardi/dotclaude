import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(REPO, "skills")
HOME_PATH = re.compile(r"~/\.claude|\$HOME/\.claude|expanduser\([\"']~/\.claude")
SKILL_DIR_PATH = re.compile(r"(?:\$\{CLAUDE_SKILL_DIR\}|<skill-dir>)/([^\s\"'`)]+)")
AUDIT_HOME_PATH = re.compile(r"~/\.claude/skills/[^/\s`]+/scripts")
AUDIT = os.path.join("skills", "audit", "SKILL.md")


def skill_files():
    for root, dirs, files in os.walk(SKILLS):
        dirs[:] = sorted(d for d in dirs if d not in ("testdata", "__pycache__"))
        for name in sorted(files):
            if name.endswith((".md", ".py")):
                yield os.path.join(root, name)


def relative(path):
    return os.path.relpath(path, REPO)


def read_lines(path):
    with open(path) as f:
        return f.read().splitlines()


class TestSkillPaths(unittest.TestCase):
    def test_no_home_claude_paths(self):
        for path in skill_files():
            with self.subTest(file=relative(path)):
                # given
                lines = read_lines(path)
                pattern = AUDIT_HOME_PATH if relative(path) == AUDIT else HOME_PATH

                # when
                got = [f"{relative(path)}:{n}" for n, line in enumerate(lines, 1) if pattern.search(line)]

                # then
                self.assertEqual(got, [])

    def test_no_gh_api_user(self):
        for path in skill_files():
            with self.subTest(file=relative(path)):
                # given
                lines = read_lines(path)

                # when
                got = [f"{relative(path)}:{n}" for n, line in enumerate(lines, 1) if "gh api user" in line]

                # then
                self.assertEqual(got, [])

    def test_skill_dir_paths_exist(self):
        for path in skill_files():
            with self.subTest(file=relative(path)):
                # given
                skill = os.path.join(SKILLS, os.path.relpath(path, SKILLS).split(os.sep)[0])
                lines = read_lines(path)

                # when
                got = [
                    f"{relative(path)}:{n}: {match}"
                    for n, line in enumerate(lines, 1)
                    for match in SKILL_DIR_PATH.findall(line)
                    if not os.path.exists(os.path.normpath(os.path.join(skill, match.rstrip(".,`"))))
                ]

                # then
                self.assertEqual(got, [])

        with open(os.path.join(SKILLS, "card", "SKILL.md")) as f:
            self.assertIn("${CLAUDE_SKILL_DIR}/scripts/jira.py", f.read())


if __name__ == "__main__":
    unittest.main()
