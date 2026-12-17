import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import review_drafts

KEY = "MPL-1"
HEAD = "a" * 40


def comment(**fields: object) -> dict:
    return {
        "id": "c1",
        "path": "src/x.ts",
        "line": 3,
        "body": "Rename this so it says what it holds.",
        "kind": "review",
        "severity": None,
        **fields,
    }


def security(**fields: object) -> dict:
    return comment(**{"kind": "security", "severity": "high", **fields})


def document(**fields: object) -> dict:
    return {"version": 1, "card": KEY, "headSha": HEAD, "summary": "Looks close.", "comments": [comment()], **fields}


def comments(count: int) -> list:
    return [comment(id=f"c{number}") for number in range(1, count + 1)]


class TestParse(unittest.TestCase):
    def test_parse(self):
        cases = [
            ("happy path - one review comment", document()),
            ("happy path - security comment with severity", document(comments=[security()])),
            ("happy path - low severity security comment", document(comments=[security(severity="low")])),
            ("happy path - empty summary and no comments", document(summary="", comments=[])),
            ("happy path - exactly 50 comments", document(comments=comments(50))),
            ("happy path - text at the limit", document(summary="x" * 4000, comments=[comment(body="x" * 4000)])),
            ("happy path - path at the limit", document(comments=[comment(path="x" * 4096)])),
            ("happy path - emoji at the limit", document(comments=[comment(body="😀" * 2000)])),
            ("happy path - dots inside a file name", document(comments=[comment(path="src/..x/a..b.ts")])),
        ]
        for name, data in cases:
            with self.subTest(name):
                # given
                before = json.loads(json.dumps(data))

                # when
                got = review_drafts.parse(data, KEY)

                # then
                self.assertEqual(got, before)

    def test_parse_errors(self):
        no_line = {name: value for name, value in comment().items() if name != "line"}
        cases = [
            ("error - not an object", [], "not an object"),
            ("error - unknown top-level field", document(extra=1), "unknown field extra"),
            ("error - missing top-level field", {"version": 1}, "missing card"),
            ("error - version 2", document(version=2), "version is not 1"),
            ("error - version true", document(version=True), "version is not 1"),
            ("error - card mismatch", document(card="MPL-2"), "card is MPL-2, not MPL-1"),
            ("error - short headSha", document(headSha="abc"), "headSha is not a full commit"),
            ("error - headSha is not text", document(headSha=1), "headSha is not a full commit"),
            ("error - summary is not text", document(summary=None), "summary is not text"),
            ("error - summary over 4000 characters", document(summary="x" * 4001), "summary is over 4000 characters"),
            ("error - comments is not a list", document(comments={}), "comments is not a list"),
            ("error - 51 comments", document(comments=comments(51)), "more than 50 comments"),
            ("error - comment is not an object", document(comments=["x"]), "comment 1: not an object"),
            ("error - missing comment field", document(comments=[no_line]), "comment 1: missing line"),
            ("error - unknown comment field", document(comments=[comment(side="LEFT")]), "unknown field side"),
            ("error - empty id", document(comments=[comment(id="")]), "comment 1: id is empty"),
            ("error - id over 20 characters", document(comments=[comment(id="x" * 21)]), "id is over 20 characters"),
            ("error - duplicate id", document(comments=[comment(), comment()]), "duplicate comment id c1"),
            ("error - empty path", document(comments=[comment(path="")]), "comment c1: path is empty"),
            ("error - absolute path", document(comments=[comment(path="/etc/passwd")]), "path is not relative"),
            ("error - .. path", document(comments=[comment(path="src/../../x")]), "path is not relative"),
            ("error - Windows ..\\ path", document(comments=[comment(path="src\\..\\x")]), "path is not relative"),
            ("error - path over 4096 characters", document(comments=[comment(path="x" * 4097)]), "path is over 4096"),
            ("error - line 0", document(comments=[comment(line=0)]), "line is not a whole number of 1 or more"),
            ("error - line true", document(comments=[comment(line=True)]), "line is not a whole number of 1 or more"),
            ("error - empty body", document(comments=[comment(body="")]), "comment c1: body is empty"),
            (
                "error - body over 4000 characters",
                document(comments=[comment(body="x" * 4001)]),
                "body is over 4000 characters",
            ),
            (
                "error - body over the limit in emoji",
                document(comments=[comment(body="😀" * 2001)]),
                "body is over 4000 characters",
            ),
            ("error - kind other", document(comments=[comment(kind="other")]), "kind is not review or security"),
            ("error - kind is not text", document(comments=[comment(kind=[])]), "kind is not review or security"),
            (
                "error - review comment with a severity",
                document(comments=[comment(severity="low")]),
                "severity is not null for a review comment",
            ),
            (
                "error - security comment with a null severity",
                document(comments=[security(severity=None)]),
                "severity is not high, medium, or low",
            ),
            (
                "error - security severity critical",
                document(comments=[security(severity="critical")]),
                "severity is not high, medium, or low",
            ),
        ]
        for name, data, want in cases:
            with self.subTest(name):
                # when
                with self.assertRaises(ValueError) as caught:
                    review_drafts.parse(data, KEY)

                # then
                self.assertTrue(str(caught.exception).startswith("reading review drafts: "))
                self.assertIn(want, str(caught.exception))


class TestDraftsPath(unittest.TestCase):
    def test_drafts_path(self):
        cases = [
            (
                "happy path - MAPLE_REVIEWS_DIR names the folder",
                lambda folder: {"MAPLE_REVIEWS_DIR": folder},
                lambda folder: Path(folder) / "MPL-1.json",
            ),
            (
                "happy path - default",
                lambda folder: {"HOME": folder},
                lambda folder: Path(folder) / ".local" / "state" / "maple" / "reviews" / "MPL-1.json",
            ),
            (
                "happy path - empty variable uses the default",
                lambda folder: {"MAPLE_REVIEWS_DIR": "", "HOME": folder},
                lambda folder: Path(folder) / ".local" / "state" / "maple" / "reviews" / "MPL-1.json",
            ),
            (
                "happy path - findings folder is ignored",
                lambda folder: {"MAPLE_FINDINGS_DIR": "/f", "HOME": folder},
                lambda folder: Path(folder) / ".local" / "state" / "maple" / "reviews" / "MPL-1.json",
            ),
        ]
        for name, env, want in cases:
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                # given
                base = {k: v for k, v in os.environ.items() if k not in ("MAPLE_REVIEWS_DIR", "MAPLE_FINDINGS_DIR")}

                # when
                with mock.patch.dict(os.environ, {**base, **env(folder)}, clear=True):
                    got = review_drafts.drafts_path(KEY)

                # then
                self.assertEqual(got, want(folder))


class TestMain(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "reviews"
        env = mock.patch.dict(os.environ, {"MAPLE_REVIEWS_DIR": str(self.folder)})
        env.start()
        self.addCleanup(env.stop)

    def run_main(self, *args: str, stdin: str | bytes = "") -> tuple[int, str, str]:
        raw = stdin.encode() if isinstance(stdin, str) else stdin
        out, err, code = io.StringIO(), io.StringIO(), 0
        with (
            mock.patch("sys.argv", ["review_drafts.py", *args]),
            mock.patch("sys.stdin", io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8")),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            try:
                review_drafts.main()
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()

    def test_main(self):
        # given
        file = self.folder / "MPL-1.json"
        newer = document(comments=comments(2))

        # when
        wrote = self.run_main("write", KEY, stdin=json.dumps(document()))
        read = self.run_main("read", KEY)
        rewrote = self.run_main("write", KEY, stdin=json.dumps(newer))
        missing = self.run_main("read", "MPL-2")

        # then
        self.assertEqual((wrote[0], json.loads(wrote[1])), (0, {"comments": 1}))
        self.assertEqual((read[0], json.loads(read[1])), (0, document()))
        self.assertEqual((rewrote[0], json.loads(rewrote[1])), (0, {"comments": 2}))
        self.assertEqual(missing, (0, "null\n", ""))
        self.assertEqual(json.loads(file.read_text()), newer)
        self.assertEqual(list(file.parent.iterdir()), [file])

    def test_main_without_findings_module(self):
        # given
        with tempfile.TemporaryDirectory() as alone, tempfile.TemporaryDirectory() as empty:
            copy = Path(alone) / "review_drafts.py"
            shutil.copy(Path(review_drafts.__file__), copy)
            env = {**os.environ, "MAPLE_REVIEWS_DIR": empty}

            # when
            got = subprocess.run(
                [sys.executable, "-I", str(copy), "read", KEY],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )

        # then
        self.assertEqual((got.returncode, got.stdout, got.stderr), (0, "null\n", ""))

    def test_main_errors(self):
        usage = review_drafts.USAGE + "\n"
        cases = [
            ("error - no arguments", (), "", 2, usage),
            ("error - bad key", ("write", "mpl-1"), json.dumps(document()), 2, usage),
            ("error - path as key", ("read", "../MPL-1"), "", 2, usage),
            ("error - unknown command", ("drop", KEY), "", 2, usage),
            ("error - invalid stdin", ("write", KEY), "{", 1, "reading review drafts: not valid JSON\n"),
            ("error - stdin is not UTF-8", ("write", KEY), b"\xff", 1, "reading review drafts: not valid JSON\n"),
            (
                "error - invalid document",
                ("write", KEY),
                json.dumps(document(comments=[comment(path="../x")])),
                1,
                "reading review drafts: comment c1: path is not relative\n",
            ),
        ]
        for name, args, stdin, code, want in cases:
            with self.subTest(name):
                # when
                got = self.run_main(*args, stdin=stdin)

                # then
                self.assertEqual(got, (code, "", want))
                self.assertFalse(self.folder.exists())

    def test_main_file_errors(self):
        file = self.folder / "MPL-1.json"
        file.parent.mkdir()

        with self.subTest("error - rejected write keeps the earlier drafts"):
            # given
            self.run_main("write", KEY, stdin=json.dumps(document()))

            # when
            got = self.run_main("write", KEY, stdin=json.dumps(document(comments=comments(51))))

            # then
            self.assertEqual(got, (1, "", "reading review drafts: more than 50 comments\n"))
            self.assertEqual(json.loads(file.read_text()), document())

        for name, content in [("error - corrupt file", b"{"), ("error - file is not UTF-8", b"\xff")]:
            with self.subTest(name):
                # given
                file.write_bytes(content)

                # when
                got = self.run_main("read", KEY)

                # then
                self.assertEqual(got, (1, "", "reading review drafts: not valid JSON\n"))

        with self.subTest("error - file is a folder"):
            # given
            file.unlink()
            file.mkdir()

            # when
            got = self.run_main("read", KEY)

            # then
            self.assertEqual(got, (1, "", "reading review drafts: MPL-1.json: Is a directory\n"))

        with self.subTest("error - failed write leaves no temp file"):
            # when
            got = self.run_main("write", KEY, stdin=json.dumps(document()))

            # then
            self.assertEqual(got, (1, "", "writing review drafts: MPL-1.json: Is a directory\n"))
            self.assertEqual(list(file.parent.iterdir()), [file])

        with self.subTest("error - folder is a file"):
            # given
            file.rmdir()
            file.parent.rmdir()
            file.parent.write_text("")

            # when
            got = self.run_main("write", KEY, stdin=json.dumps(document()))

            # then
            self.assertEqual(got, (1, "", "writing review drafts: MPL-1.json: File exists\n"))


if __name__ == "__main__":
    unittest.main()
