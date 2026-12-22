import fnmatch
import json
import os
import re
import subprocess
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DESKTOP = os.path.join(REPO, "settings", "desktop.json")
VM_MANAGED = os.path.join(REPO, "settings", "vm-managed.json")
VIBE_SKILL = os.path.join(REPO, "skills", "vibe", "SKILL.md")


def read_skill():
    with open(VIBE_SKILL) as f:
        return f.read()


def read_settings(path):
    with open(path) as f:
        return json.load(f)


def command_spans(skill):
    return [span for span in re.findall(r"`([^`]+)`", skill) if re.match(r"(git|gh|make|npx) ", span)]


class TestVibeSkill(unittest.TestCase):
    def test_frontmatter(self):
        # given
        skill = read_skill()

        # when
        front = skill.split("---")[1]

        # then
        self.assertIn("\nname: vibe\n", front)
        self.assertIn("\ndisable-model-invocation: true\n", front)
        self.assertIn("\nargument-hint: <maple worktree> <dotclaude worktree> <session name>\n", front)

    def test_commands_pass_the_desktop_and_vm_deny_rules(self):
        # given
        rules = [
            (path, rule[5:-1])
            for path in [DESKTOP, VM_MANAGED]
            for rule in read_settings(path)["permissions"]["deny"]
            if rule.startswith("Bash(")
        ]

        # when
        spans = command_spans(read_skill())

        # then
        self.assertTrue(spans)
        for span in spans:
            with self.subTest(span):
                blocked = [(path, rule) for path, rule in rules if fnmatch.fnmatchcase(span, rule)]
                self.assertEqual(blocked, [], f"denying {span}")

    def test_pushes_pass_the_desktop_and_vm_push_hooks(self):
        # given
        entries = [e for path in [DESKTOP, VM_MANAGED] for e in read_settings(path)["hooks"]["PreToolUse"]]
        hooks = [h["command"] for e in entries if e["matcher"] == "Bash" for h in e["hooks"]]

        # when
        pushes = [span for span in command_spans(read_skill()) if span.startswith("git push")]

        # then
        self.assertTrue(hooks)
        self.assertEqual(pushes, ["git push origin HEAD:vibe"])
        for hook in hooks:
            for push in pushes:
                with self.subTest(hook=hook, push=push):
                    payload = json.dumps({"tool_input": {"command": push}})
                    result = subprocess.run(["sh", "-c", hook], input=payload, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_quick_check_never_runs_live_tests(self):
        # given
        skill = read_skill()

        # when
        vitest = [span for span in command_spans(skill) if span.startswith("npx vitest")]

        # then
        self.assertTrue(vitest)
        for span in vitest:
            self.assertIn("--project node --project web", span, f"{span} can run the live tests")

    def test_quick_check_scans_both_repos_for_secrets(self):
        # given
        skill = read_skill()

        # when
        spans = command_spans(skill)

        # then
        self.assertIn("make secrets SINCE=origin/vibe", spans)
        self.assertIn("make -C <dotclaude worktree> secrets SCAN=<maple worktree> SINCE=origin/vibe", spans)

    def test_commits_take_the_message_from_a_file(self):
        # given
        skill = read_skill()

        # when
        commits = [span for span in command_spans(skill) if span.startswith("git commit")]

        # then
        self.assertEqual(commits, ["git commit -F <file>"])

    def test_merges_main_without_rebasing(self):
        # given
        skill = " ".join(re.sub(r"^git -C \S+ ", "git ", span) for span in command_spans(read_skill()))

        # when
        found = [text for text in ["git merge --no-ff -F", "origin/main", "git pull --no-rebase origin vibe"]
                 if text in skill]

        # then
        self.assertEqual(found, ["git merge --no-ff -F", "origin/main", "git pull --no-rebase origin vibe"])

    def test_merge_runs_the_quick_check_before_pushing(self):
        # given
        skill = read_skill()

        # when
        merge = re.search(r"\*\*Merge main when asked\.\*\*(.*?)(?=\n\d+\. \*\*|\Z)", skill, re.S)

        # then
        self.assertIsNotNone(merge)
        self.assertIn("rule 4", merge.group(1))

    def test_starts_on_an_ask_from_maple(self):
        # given
        skill = " ".join(read_skill().split())
        expected = [
            "a line that starts with `Ask:`",
            "An `Ask:` line in the arguments is Taylor's ask: start on it after rule 2.",
        ]

        # when
        found = [text for text in expected if text in skill]

        # then
        self.assertEqual(found, expected)

    def test_works_on_its_own_session_branch_and_rebases_onto_vibe(self):
        # given
        skill = read_skill()

        # when
        commands = [re.sub(r"^git -C \S+ ", "git ", span) for span in command_spans(skill)]

        # then
        self.assertIn("git pull --rebase origin vibe", commands)
        self.assertIn("git rev-list --count HEAD..origin/main", commands)
        self.assertNotIn("git pull --ff-only origin vibe", commands)
        self.assertIn("`vibe-<id>`", skill)

    def test_session_names_start_with_vibe(self):
        # given
        skill = " ".join(read_skill().split())

        # when
        found = "the session name, which starts with `Vibe:`" in skill

        # then
        self.assertTrue(found)

    def test_merge_main_pushes_without_rebasing(self):
        # given
        skill = " ".join(read_skill().split())

        # when
        merge = re.search(r"\*\*Merge main when asked\.\*\*(.*?)\*\*Leave security files alone", skill)

        # then
        self.assertIsNotNone(merge)
        self.assertNotIn("as rule 5 says", merge.group(1))
        self.assertIn("skipping its rebase", merge.group(1))

    def test_points_at_restart_into_vibemode(self):
        # given
        skill = read_skill()

        # when
        found = "Restart into Vibemode" in skill

        # then
        self.assertTrue(found)

    def test_writes_a_vibe_session_trailer(self):
        # given
        skill = read_skill()

        # when
        found = "`Vibe-Session: <session name>`" in skill

        # then
        self.assertTrue(found)

    def test_never_says_beta(self):
        # given
        skill = read_skill()

        # when
        found = re.search(r"beta", skill, re.I)

        # then
        self.assertIsNone(found)


if __name__ == "__main__":
    unittest.main()
