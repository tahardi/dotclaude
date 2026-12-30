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
        self.assertIn("`force` does not skip them", step)
        self.assertLess(step.index("is a vibe card"), step.index('Then run "Owner Check"'))
        self.assertIn("If the card is not `Done` and its labels include `vibe`", step)

    def test_stop_and_ask_lists_vibe_and_placeholder_cards(self):
        # given
        skill = read_skill()

        # when
        stops = skill.split("## Stop and Ask When")[1]

        # then
        self.assertIn("labeled `awaits-vibe`", stops)
        self.assertIn("is not `Done` and is labeled `vibe`", stops)

    def test_needs_taylor_ladder(self):
        # given
        skill = read_skill()

        # when
        step = flat(skill.split("8. **Verify locally.**")[1].split("9. **Commit and push.**")[0])

        # then
        self.assertLess(step.index("**End-to-end in CI:**"), step.index("**Script on Taylor's machine:**"))
        self.assertLess(step.index("**Script on Taylor's machine:**"), step.index("**Manual:**"))
        for text in ["no script can drive", "look and feel", "a YubiKey touch", "Manual because", "PASS", "FAIL", "trap"]:
            self.assertIn(text, step)
        self.assertIn("git ls-files 'scripts/handtest*'", step)

    def test_hand_test_scripts_follow_the_scripts_folder(self):
        # given
        skill = read_skill()

        # when
        step = flat(skill.split("8. **Verify locally.**")[1].split("9. **Commit and push.**")[0])

        # then
        self.assertIn("`scripts/handtest/<slug>.sh` in Maple", step)
        self.assertIn("`scripts/handtest_<slug>.sh`", step)
        self.assertIn("jira.py test-card", step)
        self.assertIn("`Done` in its cleanup", step)

    def test_recheck_checks_hand_test_scripts(self):
        # given
        skill = read_skill()

        # when
        recheck = flat(skill.split("## Recheck Needs Taylor")[1].split("\n## ")[0])

        # then
        self.assertIn("bash -n", recheck)

    def test_needs_taylor_ladder_rules(self):
        # given
        skill = read_skill()

        # when
        step = flat(skill.split("8. **Verify locally.**")[1].split("9. **Commit and push.**")[0])

        # then
        for text in [
            "Cite its CI job as the evidence. It is not a Needs Taylor step.",
            "exits non-zero on any `FAIL`",
            "Expect: every line starts with `PASS`",
            "read the script in the PR's changed files before running it",
            "touches nothing outside the worktree, its own test cards, and what it starts",
            "whenever it has any manual steps",
            "`make try` also ends on its own once the PR merges or closes or after 24 hours",
            "made-up cards for a manual step",
        ]:
            self.assertIn(text, step)

    def test_recheck_leaves_hand_test_scripts_to_taylor(self):
        # given
        skill = read_skill()

        # when
        recheck = flat(skill.split("## Recheck Needs Taylor")[1].split("\n## ")[0])

        # then
        self.assertIn("Never run a hand-test script", recheck)
        self.assertIn("check that each path it uses exists on the branch", recheck)
        self.assertIn("covers everything the manual steps now start or create", recheck)


if __name__ == "__main__":
    unittest.main()
