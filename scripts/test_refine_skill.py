import os
import re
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
        self.assertIn("Never refine a card labeled `vibe` or `awaits-vibe` unless it is named in the arguments", find)

    def test_offers_the_vibe_split(self):
        # given
        skill = read_skill()

        # when
        process = flat(skill.split("## Process")[1].split("## Template")[0])
        spans = re.findall(r"`([^`]+)`", process)
        creates = [span for span in spans if 'create PROJECT "Vibe: <summary>"' in span]
        placeholders = [span for span in spans if "--add-labels awaits-vibe" in span]

        # then
        self.assertTrue(any("--labels vibe" in span and "--blocks KEY" in span for span in creates), creates)
        self.assertTrue(placeholders)
        self.assertIn("the epic and release settled for KEY in steps 3 to 5", process)
        for span in placeholders:
            with self.subTest(span):
                self.assertNotIn("--points", span)
                self.assertIn("--remove-labels needs-refinement", span)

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

    def test_template_names_the_hand_test_rung(self):
        # given
        skill = read_skill()

        # when
        template = skill.split("## Template")[1].split("## Rules")[0]

        # then
        self.assertIn("- End-to-end in CI:", template)
        self.assertIn("- Needs Taylor (pre-merge, script):", template)
        self.assertIn("- Needs Taylor (pre-merge, manual because", template)
        self.assertNotIn("<the hand test in the repo's try command", template)

    def test_rules_pick_the_first_rung(self):
        # given
        skill = read_skill()

        # when
        rules = flat(skill.split("## Rules")[1])

        # then
        self.assertIn(
            "end-to-end in CI, then a script on Taylor's machine, then manual only for what no script can drive, such as look and feel or a YubiKey touch",
            rules,
        )
        self.assertIn("A script rung gets its own step pair naming the script path and its checks.", rules)
        self.assertIn("Keep only the acceptance lines that apply.", rules)


if __name__ == "__main__":
    unittest.main()
