import fnmatch
import json
import os
import re
import subprocess
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DESKTOP = os.path.join(REPO, "settings", "desktop.json")
VM_MANAGED = os.path.join(REPO, "settings", "vm-managed.json")
PROMOTE_SKILL = os.path.join(REPO, "skills", "promote", "SKILL.md")


def read_skill():
    with open(PROMOTE_SKILL) as f:
        return f.read()


def read_settings(path):
    with open(path) as f:
        return json.load(f)


def spans(skill):
    return re.findall(r"`([^`]+)`", skill)


def command_spans(skill):
    return [span for span in spans(skill) if re.match(r"(git|gh|python3|make) ", span)]


def without_git_dir(span):
    return re.sub(r"^git -C \S+ ", "git ", span)


class TestPromoteSkill(unittest.TestCase):
    def test_frontmatter(self):
        # given
        skill = read_skill()

        # when
        front = skill.split("---")[1]

        # then
        self.assertIn("\nname: promote\n", front)
        self.assertIn('\nargument-hint: "[rebase]"\n', front)
        self.assertIn("\ndisable-model-invocation: true\n", front)

    def test_lists_vibe_commits_of_both_repos(self):
        # given
        skill = read_skill()

        # when
        found = [text for text in ["origin/main..origin/vibe", "~/Documents/code/maple", "~/Documents/code/dotclaude"]
                 if text in skill]

        # then
        self.assertEqual(found, ["origin/main..origin/vibe", "~/Documents/code/maple", "~/Documents/code/dotclaude"])

    def test_rebases_the_vibe_session_worktrees(self):
        # given
        skill = read_skill()

        # when
        named = [wt for wt in ["maple-vibe-work", "dotclaude-vibe"] if wt in skill]

        # then
        self.assertEqual(named, ["maple-vibe-work", "dotclaude-vibe"])
        self.assertIsNone(re.search(r"maple-vibe(?!-work)", skill))

    def test_rebuilds_vibe_on_main_and_fixes_the_cards(self):
        # given
        rebase = read_skill().split("## Rebase")[1]
        commands = command_spans(rebase)

        # when
        missing = [
            want
            for want in [
                "git -C <wt> switch --detach origin/main",
                "git -C <wt> cherry-pick <sha>",
                "git -C <wt> cherry-pick --continue",
                "git -C <wt> cherry-pick --skip",
                "git -C <wt> switch -C vibe",
                "python3 ${CLAUDE_SKILL_DIR}/../card/scripts/jira.py update <key> --description - < <file>",
                "python3 ${CLAUDE_SKILL_DIR}/../card/scripts/jira.py list MPL --label from-vibe --done",
                "git -C <wt> log --oneline --fixed-strings --grep='[<key>]' origin/main",
            ]
            if want not in commands
        ]

        # then
        self.assertEqual(missing, [])
        self.assertNotIn("merge-base", rebase)

    def test_promote_skips_commits_of_merged_cards(self):
        # given
        promote = read_skill().split("## Rebase")[0]

        # when
        commands = command_spans(promote)

        # then
        self.assertIn("python3 ${CLAUDE_SKILL_DIR}/../card/scripts/jira.py list MPL --label from-vibe --done", commands)
        self.assertNotIn("merge-base", promote)

    def test_follows_the_refine_template(self):
        # given
        skill = read_skill()

        # when
        found = [text for text in ["${CLAUDE_SKILL_DIR}/../refine/SKILL.md", "**Vibe commits:**"] if text in skill]

        # then
        self.assertEqual(found, ["${CLAUDE_SKILL_DIR}/../refine/SKILL.md", "**Vibe commits:**"])

    def test_files_cards_in_the_active_sprint(self):
        # given
        skill = read_skill()

        # when
        creates = [span for span in spans(skill) if "jira.py create" in span]

        # then
        self.assertTrue(creates)
        for span in creates:
            with self.subTest(span):
                self.assertIn('MPL "$(cat ', span)
                self.assertIn("--labels from-vibe", span)
        self.assertIn("jira.py sprint-add MPL", skill)

    def test_fills_a_waiting_placeholder(self):
        # given
        promote = read_skill().split("## Promote")[1].split("## Rebase")[0]

        # when
        commands = command_spans(promote)
        updates = [span for span in commands if "jira.py update <key>" in span]

        # then
        self.assertIn("python3 ${CLAUDE_SKILL_DIR}/../card/scripts/jira.py list MPL --label awaits-vibe", commands)
        self.assertTrue(
            any("--add-labels from-vibe" in span and "--remove-labels awaits-vibe" in span for span in updates),
            updates,
        )
        self.assertIn("python3 ${CLAUDE_SKILL_DIR}/../card/scripts/jira.py transition <vibe key> Done", commands)
        self.assertIn("Taylor confirms", " ".join(promote.split()))

    def test_filled_placeholder_drops_needs_refinement(self):
        # given
        promote = read_skill().split("## Promote")[1].split("## Rebase")[0]

        # when
        update = next(
            span
            for span in command_spans(promote)
            if span.startswith("python3 ${CLAUDE_SKILL_DIR}/../card/scripts/jira.py update <key>")
            and "--add-labels from-vibe" in span
        )

        # then
        self.assertIn("--remove-labels awaits-vibe,needs-refinement", update)

    def test_filled_placeholder_keeps_its_release_and_joins_the_sprint(self):
        # given
        promote = read_skill().split("## Promote")[1].split("## Rebase")[0]

        # when
        update = next(span for span in command_spans(promote) if "--remove-labels awaits-vibe" in span)
        after = " ".join(promote[promote.index("transition <vibe key> Done"):].split())

        # then
        self.assertNotIn("--epic", update)
        self.assertNotIn("--fix-version", update)
        self.assertIn("every new and filled card", after)
        self.assertIn("jira.py sprint-add MPL", after)

    def test_commands_pass_the_desktop_and_vm_deny_rules(self):
        # given
        rules = [
            (path, rule[5:-1])
            for path in [DESKTOP, VM_MANAGED]
            for rule in read_settings(path)["permissions"]["deny"]
            if rule.startswith("Bash(")
        ]

        # when
        commands = command_spans(read_skill())

        # then
        self.assertTrue(commands)
        for span in commands:
            with self.subTest(span):
                blocked = [(path, rule) for path, rule in rules if fnmatch.fnmatchcase(without_git_dir(span), rule)]
                self.assertEqual(blocked, [], f"denying {span}")

    def test_commands_pass_the_desktop_and_vm_push_hooks(self):
        # given
        entries = [e for path in [DESKTOP, VM_MANAGED] for e in read_settings(path)["hooks"]["PreToolUse"]]
        hooks = [h["command"] for e in entries if e["matcher"] == "Bash" for h in e["hooks"]]

        # when
        commands = [span for span in command_spans(read_skill()) if span.startswith("git ")]

        # then
        self.assertTrue(hooks)
        self.assertTrue(commands)
        for hook in hooks:
            for span in commands:
                with self.subTest(hook=hook, span=span):
                    payload = json.dumps({"tool_input": {"command": without_git_dir(span)}})
                    result = subprocess.run(["sh", "-c", hook], input=payload, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_taylor_runs_the_force_push(self):
        # given
        skill = read_skill()

        # when
        pushes = [span for span in spans(skill) if "push" in span and "force" in span]

        # then
        self.assertTrue(pushes)
        for span in pushes:
            with self.subTest(span):
                self.assertTrue(span.startswith("! git -C "), span)
                self.assertIn("--force-with-lease=vibe:<old vibe> origin vibe", span)

    def test_checks_session_branches_for_unpushed_work(self):
        # given
        skill = read_skill()

        # when
        commands = [without_git_dir(span) for span in command_spans(skill)]

        # then
        self.assertIn("git log --oneline --branches='vibe-*' --not origin/vibe", commands)
        self.assertIn("close every open Vibe session", " ".join(skill.split()))

    def test_removes_session_worktrees_after_the_rebase(self):
        # given
        skill = read_skill()

        # when
        commands = [without_git_dir(span) for span in command_spans(skill)]

        # then
        self.assertIn("git worktree remove <path>", commands)
        self.assertIn("git branch -D vibe-<id>", commands)
        self.assertIn("git log --oneline <old vibe>..HEAD", commands)
        self.assertLess(skill.index("Ask Taylor to push"), skill.index("Remove the Vibe session worktrees"))

    def test_keeps_its_own_session_worktrees(self):
        # given
        skill = " ".join(read_skill().split())

        # when
        step = skill[skill.index("Remove the Vibe session worktrees"):]

        # then
        self.assertIn("Keep this session's own worktrees", step)
        self.assertIn("close this vibe last", step)
        self.assertIn("closing this one last, after the final report", skill[: skill.index("Confirm and fix the cards")])

    def test_creates_the_vibe_worktree_when_it_is_missing(self):
        # given
        skill = read_skill()

        # when
        commands = [without_git_dir(span) for span in command_spans(skill)]

        # then
        self.assertIn("git worktree add <wt> vibe", commands)

    def test_never_says_beta(self):
        # given
        skill = read_skill()

        # when
        found = re.search(r"beta", skill, re.I)

        # then
        self.assertIsNone(found)


if __name__ == "__main__":
    unittest.main()
