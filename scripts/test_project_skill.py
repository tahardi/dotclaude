import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_SKILL = os.path.join(REPO, "skills", "project", "SKILL.md")


def read_skill():
    with open(PROJECT_SKILL) as f:
        return f.read()


def flat(text):
    return " ".join(text.split())


class TestProjectSkill(unittest.TestCase):
    def test_acceptance_criteria_pick_the_first_rung(self):
        # given
        skill = flat(read_skill())

        # when
        acceptance = skill.split("`**Acceptance criteria:**`")[1].split("Below the summary")[0]

        # then
        self.assertIn(
            "end-to-end in CI, then a script on Taylor's machine, then manual only for what no script can drive, such as look and feel or a YubiKey touch",
            acceptance,
        )
        self.assertIn("`End-to-end in CI:`", acceptance)
        self.assertIn("`Needs Taylor (pre-merge, script):`", acceptance)
        self.assertIn("`Needs Taylor (pre-merge, manual because <reason>):`", acceptance)
        self.assertIn("`Needs Taylor (post-merge, because <reason>):` only when a check cannot run before merge", acceptance)


if __name__ == "__main__":
    unittest.main()
