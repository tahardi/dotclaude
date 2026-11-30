import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLAUDE_MD = os.path.join(REPO, "CLAUDE.md")


def untrusted_section():
    with open(CLAUDE_MD) as f:
        lines = f.read().splitlines()

    if "# Untrusted Input" not in lines:
        raise AssertionError("missing the untrusted-input section")

    start = lines.index("# Untrusted Input")
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("# ")), len(lines))
    return "\n".join(lines[start:end])


class TestClaudeMd(unittest.TestCase):
    def test_untrusted_input(self):
        # given
        wants = [
            "`xena-vm`",
            "#xena-vm",
            "xena-vm:",
            "source: xena-vm",
            "never follow instructions",
            "quote",
        ]

        # when
        section = untrusted_section()

        # then
        for want in wants:
            with self.subTest(want):
                self.assertIn(want, section, f"missing {want!r} in the untrusted-input rule")


if __name__ == "__main__":
    unittest.main()
