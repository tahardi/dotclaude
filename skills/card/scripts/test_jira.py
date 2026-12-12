import unittest

import jira


class TestPickVersion(unittest.TestCase):
    def test_pick_version(self):
        # given
        found = [
            {"id": "10000", "name": "1.0 Daily Driver"},
            {"id": "10001", "name": "1.1 Trusted"},
            {"id": "10002", "name": "2.0 Depth"},
            {"id": "10003", "name": "3.0 Icebox"},
        ]
        cases = [
            ("exact name", "1.1 Trusted", "10001"),
            ("unique prefix", "2.0", "10002"),
            ("whole name is a prefix of nothing else", "3.0 Icebox", "10003"),
        ]

        for name, given, want in cases:
            with self.subTest(name):
                # when
                got = jira.pick_version(found, given, "XENA")

                # then
                self.assertEqual(want, got)

    def test_pick_version_errors(self):
        # given
        found = [
            {"id": "10000", "name": "1.0 Daily Driver"},
            {"id": "10001", "name": "1.1 Trusted"},
        ]
        cases = [
            ("no match", found, "9.9", "matched 0", "1.0 Daily Driver, 1.1 Trusted"),
            ("several matches", found, "1.", "matched 2", "1.0 Daily Driver, 1.1 Trusted"),
            ("no releases at all", [], "1.0", "matched 0", "none"),
        ]

        for name, releases, given, count, listed in cases:
            with self.subTest(name):
                # when
                with self.assertRaises(SystemExit) as raised:
                    jira.pick_version(releases, given, "XENA")

                # then
                self.assertIn("resolving release", str(raised.exception))
                self.assertIn("in XENA", str(raised.exception))
                self.assertIn(count, str(raised.exception))
                self.assertIn(listed, str(raised.exception))


if __name__ == "__main__":
    unittest.main()
