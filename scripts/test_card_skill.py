import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARD_SKILL = os.path.join(REPO, "skills", "card", "SKILL.md")


def read_skill():
    with open(CARD_SKILL) as f:
        return f.read()


def flat(text):
    return " ".join(text.split())


class TestCardSkill(unittest.TestCase):
    def test_refuses_vibe_and_placeholder_cards(self):
        # given
        workflow = read_skill().split("## Workflow")[1]

        # when
        step = flat(workflow.split("\n2. ")[0])

        # then
        self.assertIn("`awaits-vibe`", step)
        self.assertIn("`vibe`", step)
        self.assertIn("run /promote to fill it in", step)
        self.assertIn("build it in a vibe session", step)


if __name__ == "__main__":
    unittest.main()
