import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REFINE_SKILL = os.path.join(REPO, "skills", "refine", "SKILL.md")


def read_skill():
    with open(REFINE_SKILL) as f:
        return f.read()


def flat(text):
    return " ".join(text.split())


class TestRefineSkill(unittest.TestCase):
    def test_frontmatter(self):
        # given
        skill = read_skill()

        # when
        front = skill.split("---\n")[1]
        description = next(line for line in front.splitlines() if line.startswith("description: "))

        # then
        self.assertIn("\nargument-hint: <PROJECT KEY> [CARD KEY ...] [-- DIRECTION]\n", front)
        self.assertIn("card keys", description)
        self.assertIn("direction", description)

    def test_refines_named_cards_whatever_their_labels(self):
        # given
        skill = read_skill()

        # when
        find = next(line for line in skill.splitlines() if line.startswith("1. **Find the cards.**"))

        # then
        self.assertIn("With card keys, refine exactly those, whatever their labels.", find)

    def test_skips_vibe_cards_unless_named(self):
        # given
        skill = read_skill()

        # when
        find = next(line for line in skill.splitlines() if line.startswith("1. **Find the cards.**"))

        # then
        self.assertIn("`vibe`", find)
        self.assertIn("`awaits-vibe`", find)

    def test_offers_the_vibe_split(self):
        # given
        skill = read_skill()

        # when
        process = flat(skill.split("## Process")[1].split("## Template")[0])

        # then
        self.assertIn("--labels vibe", process)
        self.assertIn("--add-labels awaits-vibe", process)
        self.assertIn('"Vibe: <summary>"', process)

    def test_direction_outranks_the_card(self):
        # given
        skill = read_skill()

        # when
        arguments = flat(skill[skill.index("**Arguments:**"):skill.index("**Jira helper:**")])

        # then
        self.assertIn("outranks the card's original text", arguments)

    def test_may_change_named_cards(self):
        # given
        skill = read_skill()

        # when
        last_rule = flat(skill.split("## Rules")[1].split("\n- ")[-1])

        # then
        self.assertIn("named in the arguments", last_rule)


if __name__ == "__main__":
    unittest.main()
