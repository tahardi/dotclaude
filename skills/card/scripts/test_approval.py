import io
import json
import unittest
from contextlib import redirect_stdout
from unittest import mock

from approval import latest_review, main


def review(body: str, commit: str = "aaa", login: str = "tahardi", at: str | None = "2026-12-01T10:00:00Z") -> dict:
    return {"author": {"login": login}, "body": body, "submittedAt": at, "commit": {"oid": commit}}


def run_main(stdin: str, argv: tuple[str, ...] = ("approval.py", "tahardi")) -> str:
    out = io.StringIO()
    with mock.patch("sys.argv", list(argv)), mock.patch("sys.stdin", io.StringIO(stdin)), redirect_stdout(out):
        main()
    return out.getvalue()


class TestApproval(unittest.TestCase):
    def test_latest_review(self):
        # given
        lgtm = {"commit": "aaa", "body": "LGTM"}
        later = review("wait, fix the name", "bbb", at="2026-12-01T11:00:00Z")
        cases = [
            ("happy path - one review", [review("LGTM")], lgtm),
            ("happy path - later review wins when listed first", [later, review("LGTM")],
             {"commit": "bbb", "body": "wait, fix the name"}),
            ("happy path - later empty review leaves the earlier one",
             [review("LGTM"), review("", "bbb", at="2026-12-01T11:00:00Z")], lgtm),
            ("ignored - another login", [review("LGTM", login="mallory")], None),
            ("ignored - deleted author", [{**review("LGTM"), "author": None}], None),
            ("ignored - empty body", [review("")], None),
            ("ignored - whitespace body", [review(" \n\t")], None),
            ("ignored - reviewer fix", [review("**Reviewer fix:** LGTM")], None),
            ("ignored - reviewer note", [review("**Reviewer note:** LGTM")], None),
            ("ignored - claude reply", [review("**Claude:** LGTM")], None),
            ("ignored - marker after whitespace", [review("\n **Claude:** LGTM")], None),
            ("ignored - draft review not submitted", [review("LGTM"), review("LGTM", "bbb", at=None)], lgtm),
            ("no reviews", [], None),
        ]
        for name, reviews, want in cases:
            with self.subTest(name):
                # when
                got = latest_review(reviews, "tahardi")

                # then
                self.assertEqual(got, want)

    def test_main(self):
        # given
        cases = [
            ("happy path - review found", [review("LGTM")], {"commit": "aaa", "body": "LGTM", "head": "bbb"}),
            ("happy path - no review qualifies", [review("")], None),
        ]
        for name, reviews, want in cases:
            with self.subTest(name):
                # when
                out = run_main(json.dumps({"headRefOid": "bbb", "reviews": reviews}))

                # then
                self.assertEqual(out.count("\n"), 1)
                self.assertEqual(json.loads(out), want)

    def test_main_errors(self):
        # given
        no_commit = {"headRefOid": "bbb", "reviews": [{**review("LGTM"), "commit": None}]}
        cases = [
            ("error - not JSON", "nope"),
            ("error - not an object", "[]"),
            ("error - no head", json.dumps({"reviews": [review("LGTM")]})),
            ("error - review without a commit", json.dumps(no_commit)),
        ]
        for name, stdin in cases:
            with self.subTest(name):
                # when
                with self.assertRaises(SystemExit) as raised:
                    run_main(stdin)

                # then
                self.assertRegex(str(raised.exception), "^reading PR reviews: ")

    def test_main_usage(self):
        # when
        with self.assertRaises(SystemExit) as raised:
            run_main("{}", ("approval.py",))

        # then
        self.assertRegex(str(raised.exception), "^usage: ")


if __name__ == "__main__":
    unittest.main()
