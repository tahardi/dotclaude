import os
import unittest

import yaml

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(REPO, ".maple", "trust-model.yaml")
DOC = os.path.join(REPO, "docs", "security", "trust-model.md")


def entry_text(section, name):
    with open(MODEL) as f:
        model = yaml.safe_load(f)

    for entry in model[section]:
        if entry.get("id") == name:
            return " ".join(value for value in entry.values() if isinstance(value, str))

    raise AssertionError(f"missing {name} in {section}")


def bullet(prefix):
    with open(DOC) as f:
        lines = [line for line in f.read().splitlines() if line.startswith(prefix)]

    if len(lines) != 1:
        raise AssertionError(f"missing a {prefix} bullet")

    return lines[0]


def paragraph(heading):
    with open(DOC) as f:
        lines = f.read().splitlines()

    if heading not in lines:
        raise AssertionError(f"missing the {heading} section")

    start = lines.index(heading) + 1
    while start < len(lines) and not lines[start]:
        start += 1

    end = next((i for i in range(start, len(lines)) if not lines[i]), len(lines))
    return " ".join(lines[start:end])


class TestTrustModelDoc(unittest.TestCase):
    def test_vm_skills_link(self):
        # given
        cases = [
            ("install-script entry", lambda: entry_text("components", "install-script"),
             ["Claude folder", "skills link", "repoint"]),
            ("install-script bullet", lambda: bullet("- `install-script`:"),
             ["Claude folder", "skills link", "repoint"]),
            ("main-to-vm entry", lambda: entry_text("boundaries", "main-to-vm"), ["skills link", "repoint"]),
            ("main-to-vm bullet", lambda: bullet("- `main-to-vm`:"), ["skills link", "repoint"]),
            ("claude-config asset", lambda: entry_text("assets", "claude-config"), ["skills link", "repoint"]),
            ("claude-config bullet", lambda: bullet("- `claude-config`:"), ["skills link", "repoint"]),
            ("build paragraph", lambda: paragraph("## Build, Deploy, and Monitor"), ["skills link"]),
        ]

        for name, read, wants in cases:
            with self.subTest(name):
                # when
                text = read()

                # then
                for want in wants:
                    with self.subTest(f"{name}: {want}"):
                        self.assertIn(want, text, f"missing {want!r} in the {name}")


if __name__ == "__main__":
    unittest.main()
