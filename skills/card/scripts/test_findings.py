import contextlib
import io
import json
import os
import pwd
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

import findings
from findings import code_hash
from test_trust_model import commit_files


KEY = "MPL-1"
HEAD = "a" * 40
OLD_HEAD = "b" * 40
NOW = "2026-11-12T18:00:00+00:00"
EARLIER = "2026-11-11T18:00:00+00:00"
CODE = "run(input)"
OTHER_CODE = "spawn(input)"
DECIDED = {"kind": "accept-risk", "reason": "local only", "decidedAt": EARLIER}
FIX_NOW = {"kind": "fix-now", "reason": None, "decidedAt": EARLIER}
FIX_LATER = {"kind": "fix-later", "reason": None, "decidedAt": EARLIER}
NOT_REAL = {"kind": "not-real", "reason": "test only", "decidedAt": EARLIER}
APPLIED = {"at": EARLIER, "commit": "c" * 40, "cardKey": None}
LESSON = {"note": "Learning/Security/command-injection.md", "mode": "later", "at": EARLIER}
RESUME = {"round": 1, "sentAt": EARLIER}
USAGE = (
    "usage: findings.py write KEY --head SHA [--base SHA] | read KEY | pending KEY | "
    "applied KEY ID [--commit SHA] [--card KEY]\n"
)
TEMPLATES = Path(__file__).parent.parent / "trust-model"
MODEL = ".maple/trust-model.yaml"
SECURITY = ".maple/security.yaml"
CODE_IDENTITY = {"kind": "code", "class": "command-injection", "file": "src/x.ts", "hash": code_hash(CODE)}
MOVED_IDENTITY = {"kind": "code", "class": "command-injection", "file": "src/x.ts", "code": OTHER_CODE}
MODEL_UPDATE_IDENTITY = {"kind": "code", "class": "trust-model-update", "file": MODEL}
MODEL_CHANGE_IDENTITY = {"kind": "code", "class": "trust-model-change", "file": MODEL}
MODEL_CHANGE_STORED = {**MODEL_CHANGE_IDENTITY, "hash": code_hash(CODE)}
DEPENDENCY_IDENTITY = {"kind": "dependency", "advisory": "GHSA-1", "package": "lodash"}
VISUAL = {
    "path": [
        {
            "actor": "a stranger on the internet",
            "step": "Opens a pull request with a crafted branch name.",
            "zone": "the internet",
        },
        {
            "actor": "the build server",
            "step": "Runs the branch name as part of a shell command.",
            "zone": "the build server",
            "crosses": "the branch name",
        },
    ],
    "reach": {"now": ["Run any command on the build server."], "afterFix": []},
}
OTHER_VISUAL = {
    "path": [
        {"actor": "a teammate", "step": "Runs the deploy script.", "zone": "the build server"},
        {"actor": "the deploy script", "step": "Prints the deploy token to the log.", "zone": "the build server"},
    ],
    "reach": {"now": ["Read the deploy token."], "afterFix": ["Nothing."]},
}
GLANCE = {
    "headline": "Anyone who opens a pull request can run commands on the build server.",
    "attacker": "anyone who can open a pull request",
    "likelihood": "likely",
    "fixSize": "small",
    "recommend": {"decision": "fix-now", "why": "One quoted argument closes it."},
}


def item(**changes):
    base = {
        "severity": "high",
        "handling": "decide",
        "identity": {"kind": "code", "class": "command-injection", "file": "src/x.ts", "code": CODE},
        "line": 3,
        "sources": ["security-pass"],
        "title": "Branch names reach a shell",
        "what": "what text",
        "how": "how text",
        "impact": "impact text",
        "defense": "defense text",
        "chips": ["runs-code"],
        **GLANCE,
        "visual": VISUAL,
    }
    return {**base, **changes}


def other_item(**changes):
    identity = {"kind": "code", "class": "command-injection", "file": "src/y.ts", "code": OTHER_CODE}
    return item(identity=identity, **changes)


def stored(finding_id, code=CODE, file="src/x.ts", **changes):
    base = {
        "id": finding_id,
        "identity": {"kind": "code", "class": "command-injection", "file": file, "hash": code_hash(code)},
        "line": 3,
        "severity": "high",
        "sources": ["security-pass"],
        "title": "Branch names reach a shell",
        "what": "what text",
        "how": "how text",
        "impact": "impact text",
        "defense": "defense text",
        "chips": ["runs-code"],
        **GLANCE,
        "visual": VISUAL,
        "applied": None,
        "decision": None,
        "severityOverride": None,
    }
    return {**base, **changes}


def other_stored(finding_id, **changes):
    return stored(finding_id, code=OTHER_CODE, file="src/y.ts", **changes)


def file(round_number, found, head=HEAD, updated=NOW, resume=None):
    return {
        "version": 1,
        "card": KEY,
        "round": round_number,
        "headSha": head,
        "updatedAt": updated,
        "resume": resume,
        "findings": found,
    }


def model_update_stored(finding_id, code, **changes):
    identity = {"kind": "code", "class": "trust-model-update", "file": MODEL, "hash": code_hash(code)}
    return stored(finding_id, identity=identity, **changes)


def old_file(found, resume=None):
    return file(1, found, head=OLD_HEAD, updated=EARLIER, resume=resume)


class TestWrite(unittest.TestCase):
    def test_write(self):
        cases = [
            (
                "no file creates round 1",
                None,
                [item(), other_item()],
                file(1, [stored("F1"), other_stored("F2")]),
                {"round": 1, "ids": ["F1", "F2"], "dropped": 0},
            ),
            (
                "low is dropped",
                None,
                [item(severity="low"), other_item()],
                file(1, [other_stored("F1")]),
                {"round": 1, "ids": ["F1"], "dropped": 1},
            ),
            (
                "unknown severity becomes high",
                None,
                [item(severity="critical")],
                file(1, [stored("F1")]),
                {"round": 1, "ids": ["F1"], "dropped": 0},
            ),
            (
                "two inputs with one identity merge their sources",
                None,
                [item(), item(severity="medium", sources=["agent-review", "security-pass"])],
                file(1, [stored("F1", sources=["security-pass", "agent-review"])]),
                {"round": 1, "ids": ["F1"], "dropped": 0},
            ),
            (
                "undecided finding missing from input is removed",
                old_file([stored("F1")]),
                [other_item()],
                file(2, [other_stored("F2")]),
                {"round": 2, "ids": ["F2"], "dropped": 0},
            ),
            (
                "decided finding is kept and its repeat skipped",
                old_file([stored("F1", decision=DECIDED)]),
                [item(title="New title")],
                file(2, [stored("F1", decision=DECIDED)]),
                {"round": 2, "ids": [], "dropped": 0},
            ),
            (
                "applied fix-now finding that repeats gets a new id",
                old_file([stored("F1", decision=FIX_NOW, applied=APPLIED)]),
                [item()],
                file(2, [stored("F1", decision=FIX_NOW, applied=APPLIED), stored("F2")]),
                {"round": 2, "ids": ["F2"], "dropped": 0},
            ),
            (
                "fix-later finding whose code moved holds back its repeat",
                old_file([stored("F1", decision=FIX_LATER)]),
                [item(identity=MOVED_IDENTITY)],
                file(2, [stored("F1", decision=FIX_LATER)]),
                {"round": 2, "ids": [], "dropped": 0, "held": 1},
            ),
            (
                "accept-risk finding whose code moved holds back its repeat",
                old_file([stored("F1", decision=DECIDED)]),
                [item(identity=MOVED_IDENTITY)],
                file(2, [stored("F1", decision=DECIDED)]),
                {"round": 2, "ids": [], "dropped": 0, "held": 1},
            ),
            (
                "not-real finding whose code moved holds back its repeat",
                old_file([stored("F1", decision=NOT_REAL)]),
                [item(identity=MOVED_IDENTITY)],
                file(2, [stored("F1", decision=NOT_REAL)]),
                {"round": 2, "ids": [], "dropped": 0, "held": 1},
            ),
            (
                "applied fix-now finding whose code moved gets a new id",
                old_file([stored("F1", decision=FIX_NOW, applied=APPLIED)]),
                [item(identity=MOVED_IDENTITY)],
                file(2, [stored("F1", decision=FIX_NOW, applied=APPLIED), stored("F2", code=OTHER_CODE)]),
                {"round": 2, "ids": ["F2"], "dropped": 0},
            ),
            (
                "applied fix-now trust model update whose lines moved is held back",
                old_file([model_update_stored("F1", CODE, decision=FIX_NOW, applied=APPLIED)]),
                [item(identity={**MODEL_UPDATE_IDENTITY, "code": OTHER_CODE})],
                file(2, [model_update_stored("F1", CODE, decision=FIX_NOW, applied=APPLIED)]),
                {"round": 2, "ids": [], "dropped": 0, "held": 1},
            ),
            (
                "a more severe finding whose code moved is not held back",
                old_file([stored("F1", severity="medium", decision=DECIDED)]),
                [item(identity=MOVED_IDENTITY)],
                file(2, [stored("F1", severity="medium", decision=DECIDED), stored("F2", code=OTHER_CODE)]),
                {"round": 2, "ids": ["F2"], "dropped": 0},
            ),
            (
                "a severity override sets the bar for holding back a moved finding",
                old_file([stored("F1", decision=DECIDED, severityOverride="medium")]),
                [item(identity=MOVED_IDENTITY)],
                file(
                    2,
                    [stored("F1", decision=DECIDED, severityOverride="medium"), stored("F2", code=OTHER_CODE)],
                ),
                {"round": 2, "ids": ["F2"], "dropped": 0},
            ),
            (
                "a moved finding is not held back while the decided code is still reported",
                old_file([stored("F1", decision=DECIDED)]),
                [item(), item(identity=MOVED_IDENTITY)],
                file(2, [stored("F1", decision=DECIDED), stored("F2", code=OTHER_CODE)]),
                {"round": 2, "ids": ["F2"], "dropped": 0},
            ),
            (
                "a decided trust model change does not hold back a later edit",
                old_file([stored("F1", identity=MODEL_CHANGE_STORED, decision=DECIDED)]),
                [item(identity={**MODEL_CHANGE_IDENTITY, "code": OTHER_CODE})],
                file(
                    2,
                    [
                        stored("F1", identity=MODEL_CHANGE_STORED, decision=DECIDED),
                        stored("F2", identity={**MODEL_CHANGE_STORED, "hash": code_hash(OTHER_CODE)}),
                    ],
                ),
                {"round": 2, "ids": ["F2"], "dropped": 0},
            ),
            (
                "a decided finding in another file does not hold back",
                old_file([stored("F1", file="a.ts", decision=DECIDED)]),
                [item(identity={**item()["identity"], "file": "b.ts"})],
                file(2, [stored("F1", file="a.ts", decision=DECIDED), stored("F2", file="b.ts")]),
                {"round": 2, "ids": ["F2"], "dropped": 0},
            ),
            (
                "a decided dependency finding does not hold back another advisory",
                old_file([{**stored("F1", decision=DECIDED), "identity": DEPENDENCY_IDENTITY}]),
                [item(identity={**DEPENDENCY_IDENTITY, "advisory": "GHSA-2"})],
                file(
                    2,
                    [
                        {**stored("F1", decision=DECIDED), "identity": DEPENDENCY_IDENTITY},
                        {**stored("F2"), "identity": {**DEPENDENCY_IDENTITY, "advisory": "GHSA-2"}},
                    ],
                ),
                {"round": 2, "ids": ["F2"], "dropped": 0},
            ),
            (
                "a decided finding of another class in the same file does not hold back",
                old_file([stored("F1", decision=DECIDED)]),
                [item(identity={**MOVED_IDENTITY, "class": "path-traversal"})],
                file(
                    2,
                    [
                        stored("F1", decision=DECIDED),
                        stored(
                            "F2",
                            identity={**CODE_IDENTITY, "class": "path-traversal", "hash": code_hash(OTHER_CODE)},
                        ),
                    ],
                ),
                {"round": 2, "ids": ["F2"], "dropped": 0},
            ),
            (
                "an undecided exact match is updated next to a decided finding whose code moved",
                old_file([stored("F1", code=OTHER_CODE, decision=DECIDED), stored("F2")]),
                [item(title="New")],
                file(2, [stored("F1", code=OTHER_CODE, decision=DECIDED), stored("F2", title="New")]),
                {"round": 2, "ids": ["F2"], "dropped": 0},
            ),
            (
                "an undecided finding whose code moved is replaced, not updated",
                old_file([stored("F1")]),
                [item(identity=MOVED_IDENTITY)],
                file(2, [stored("F2", code=OTHER_CODE)]),
                {"round": 2, "ids": ["F2"], "dropped": 0},
            ),
            (
                "ids continue from the highest used",
                old_file([other_stored("F7", decision=DECIDED), stored("F9")]),
                [item(identity={"kind": "dependency", "advisory": "GHSA-1", "package": "lodash"})],
                file(
                    2,
                    [
                        other_stored("F7", decision=DECIDED),
                        {
                            **stored("F10"),
                            "identity": {"kind": "dependency", "advisory": "GHSA-1", "package": "lodash"},
                        },
                    ],
                ),
                {"round": 2, "ids": ["F10"], "dropped": 0},
            ),
            (
                "code hash ignores indentation and blank lines",
                old_file([stored("F4", code="if x:\n    run(x)")]),
                [item(identity={**item()["identity"], "code": "  if x:\n\n        run(x)  \n"}, title="New")],
                file(2, [stored("F4", code="if x:\n    run(x)", title="New")]),
                {"round": 2, "ids": ["F4"], "dropped": 0},
            ),
            (
                "merged repeats keep the higher severity",
                None,
                [item(severity="medium"), item(sources=["agent-review"])],
                file(1, [stored("F1", sources=["security-pass", "agent-review"])]),
                {"round": 1, "ids": ["F1"], "dropped": 0},
            ),
            (
                "a later medium repeat keeps high",
                None,
                [item(), item(severity="medium", sources=["agent-review"])],
                file(1, [stored("F1", sources=["security-pass", "agent-review"])]),
                {"round": 1, "ids": ["F1"], "dropped": 0},
            ),
            (
                "null severity becomes high and repeated chips collapse",
                None,
                [item(severity=None, chips=["runs-code", "runs-code"])],
                file(1, [stored("F1")]),
                {"round": 1, "ids": ["F1"], "dropped": 0},
            ),
            (
                "empty input clears undecided findings and keeps decided ones",
                old_file([stored("F1", decision=DECIDED), other_stored("F2")]),
                [],
                file(2, [stored("F1", decision=DECIDED)]),
                {"round": 2, "ids": [], "dropped": 0},
            ),
            (
                "maple fields are kept on an update",
                old_file([stored("F1", severityOverride="low", lesson=LESSON)], resume=RESUME),
                [item(severity="medium", title="New")],
                file(
                    2,
                    [stored("F1", severity="medium", title="New", severityOverride="low", lesson=LESSON)],
                    resume=RESUME,
                ),
                {"round": 2, "ids": ["F1"], "dropped": 0},
            ),
            (
                "a visual is stored on its finding",
                None,
                [item(visual=VISUAL), other_item()],
                file(1, [stored("F1", visual=VISUAL), other_stored("F2")]),
                {"round": 1, "ids": ["F1", "F2"], "dropped": 0},
            ),
            (
                "a valid input stores the five glance fields unchanged",
                None,
                [
                    item(
                        headline="h" * 160,
                        attacker="a" * 60,
                        likelihood="unlikely",
                        fixSize="large",
                        recommend={"decision": "not-real", "why": "w" * 200},
                    )
                ],
                file(
                    1,
                    [
                        stored(
                            "F1",
                            headline="h" * 160,
                            attacker="a" * 60,
                            likelihood="unlikely",
                            fixSize="large",
                            recommend={"decision": "not-real", "why": "w" * 200},
                        )
                    ],
                ),
                {"round": 1, "ids": ["F1"], "dropped": 0},
            ),
            (
                "two inputs with one identity keep the first visual",
                None,
                [item(), item(visual=OTHER_VISUAL)],
                file(1, [stored("F1", visual=VISUAL)]),
                {"round": 1, "ids": ["F1"], "dropped": 0},
            ),
            (
                "an undecided finding updated with a visual takes it",
                old_file([stored("F1", visual=OTHER_VISUAL)]),
                [item(visual=VISUAL)],
                file(2, [stored("F1", visual=VISUAL)]),
                {"round": 2, "ids": ["F1"], "dropped": 0},
            ),
            (
                "a decided finding keeps its visual",
                old_file([stored("F1", decision=DECIDED, visual=VISUAL)]),
                [item(visual=OTHER_VISUAL)],
                file(2, [stored("F1", decision=DECIDED, visual=VISUAL)]),
                {"round": 2, "ids": [], "dropped": 0},
            ),
        ]

        untrusted = [
            (
                "a decision with no decisions file does not hold back its repeat",
                old_file([stored("F1", decision=DECIDED)]),
                None,
                [item()],
                file(2, [stored("F1")]),
                {"round": 2, "ids": ["F1"], "dropped": 0},
            ),
            (
                "a decision only in the findings file does not hold back its repeat",
                old_file([stored("F1", decision=DECIDED)]),
                [],
                [item()],
                file(2, [stored("F1")]),
                {"round": 2, "ids": ["F1"], "dropped": 0},
            ),
            (
                "a decision only in the findings file does not hold back a finding whose code moved",
                old_file([stored("F1", decision=DECIDED)]),
                [],
                [item(identity=MOVED_IDENTITY)],
                file(2, [stored("F2", code=OTHER_CODE)]),
                {"round": 2, "ids": ["F2"], "dropped": 0},
            ),
            (
                "a decision whose finding text changed does not hold back its repeat",
                old_file([stored("F1", decision=DECIDED, title="Rewritten by a session")]),
                [record(stored("F1", decision=DECIDED))],
                [item()],
                file(2, [stored("F1")]),
                {"round": 2, "ids": ["F1"], "dropped": 0},
            ),
            (
                "a severity override only in the findings file does not set the bar for a moved finding",
                old_file([stored("F1", severity="medium", decision=DECIDED, severityOverride="high")]),
                [record(stored("F1", severity="medium", decision=DECIDED))],
                [item(identity=MOVED_IDENTITY)],
                file(2, [stored("F1", severity="medium", decision=DECIDED), stored("F2", code=OTHER_CODE)]),
                {"round": 2, "ids": ["F2"], "dropped": 0},
            ),
            (
                "an applied trust model update decided only in the findings file does not hold back a moved update",
                old_file([model_update_stored("F1", CODE, decision=FIX_NOW, applied=APPLIED)]),
                [],
                [item(identity={**MODEL_UPDATE_IDENTITY, "code": OTHER_CODE})],
                file(2, [model_update_stored("F2", OTHER_CODE)]),
                {"round": 2, "ids": ["F2"], "dropped": 0},
            ),
        ]
        trusted = [
            (
                name,
                existing,
                None
                if existing is None
                else [
                    record(finding)
                    for finding in existing["findings"]
                    if finding["decision"] is not None or finding["severityOverride"] is not None
                ],
                items,
                want_file,
                want_summary,
            )
            for name, existing, items, want_file, want_summary in cases
        ]

        for name, existing, decisions, items, want_file, want_summary in [*trusted, *untrusted]:
            with self.subTest(name):
                # given
                with (
                    tempfile.TemporaryDirectory() as folder,
                    tempfile.TemporaryDirectory() as decisions_folder,
                    mock.patch.dict(
                        os.environ,
                        {"MAPLE_FINDINGS_DIR": folder, "MAPLE_DECISIONS_DIR": decisions_folder},
                    ),
                    mock.patch.object(findings, "trusted_decisions_folder", return_value=Path(decisions_folder)),
                ):
                    path = os.path.join(folder, f"{KEY}.json")
                    if existing is not None:
                        with open(path, "w") as handle:
                            json.dump(existing, handle)
                    if decisions is not None:
                        Path(decisions_folder, f"{KEY}.json").write_text(json.dumps(decisions))

                    # when
                    got = findings.write(KEY, HEAD, items, NOW)

                    # then
                    with open(path) as handle:
                        self.assertEqual(json.load(handle), want_file)
                    self.assertEqual(got, want_summary)
                    self.assertEqual(os.listdir(folder), [f"{KEY}.json"])

        errors = [
            ("a decisions file that is not valid JSON", None, "{", f"reading decisions: {KEY}.json: not valid JSON"),
            (
                "a decisions file that is not a list",
                None,
                json.dumps({"id": "F1"}),
                f"reading decisions: {KEY}.json: not a decisions file",
            ),
            (
                "a decisions folder other than the trusted one",
                Path("/m/decisions"),
                json.dumps([]),
                "refusing decisions folder {folder}: only /m/decisions is trusted",
            ),
        ]

        for name, trusted_folder, decisions_text, want_error in errors:
            with self.subTest(name):
                # given
                existing = json.dumps(old_file([stored("F1", decision=DECIDED)]))
                with (
                    tempfile.TemporaryDirectory() as folder,
                    tempfile.TemporaryDirectory() as decisions_folder,
                    mock.patch.dict(
                        os.environ,
                        {"MAPLE_FINDINGS_DIR": folder, "MAPLE_DECISIONS_DIR": decisions_folder},
                    ),
                    mock.patch.object(
                        findings,
                        "trusted_decisions_folder",
                        return_value=trusted_folder or Path(decisions_folder),
                    ),
                ):
                    path = os.path.join(folder, f"{KEY}.json")
                    with open(path, "w") as handle:
                        handle.write(existing)
                    Path(decisions_folder, f"{KEY}.json").write_text(decisions_text)

                    # when
                    with self.assertRaises(ValueError) as raised:
                        findings.write(KEY, HEAD, [item()], NOW)

                    # then
                    self.assertEqual(str(raised.exception), want_error.format(folder=decisions_folder))
                    with open(path) as handle:
                        self.assertEqual(handle.read(), existing)
                    self.assertEqual(os.listdir(folder), [f"{KEY}.json"])


def parsed(**changes):
    return findings.parse([item(**changes)])[0]


def model_with(**changes):
    return {**yaml.safe_load((TEMPLATES / "trust-model.yaml").read_text()), **changes}


def security_with(**changes):
    return {**yaml.safe_load((TEMPLATES / "security.yaml").read_text()), **changes}


def step(actor="a stranger on the internet", text="Opens a pull request.", zone="a", **changes):
    return {"actor": actor, "step": text, "zone": zone, **changes}


REACH = {"now": ["Run code."], "afterFix": []}


def visual(path=None, reach=None, **changes):
    return {"path": path or [step(), step()], "reach": reach or REACH, **changes}


def zoned(*zones):
    return visual([step(zone=zone) for zone in zones])


class TestCheckVisual(unittest.TestCase):
    def test_check_visual(self):
        cases = [
            ("a full visual is returned as is", VISUAL, VISUAL, None),
            (
                "unknown keys are dropped",
                {
                    "path": [{**step(), "color": "red"}, step(crosses="x")],
                    "reach": {"now": ["Run code."], "afterFix": [], "later": ["x"]},
                    "chart": "pie",
                },
                visual([step(), step(crosses="x")]),
                None,
            ),
            ("an empty object", {}, None, "missing path"),
            ("a visual without a path", {"reach": REACH}, None, "missing path"),
            ("a visual without reach", {"path": [step(), step()]}, {"path": [step(), step()]}, None),
            ("a visual with reach keeps it", visual(), visual(), None),
            (
                "a fixStopsAfter inside the path is kept",
                {"path": [step()] * 3, "fixStopsAfter": 2},
                {"path": [step()] * 3, "fixStopsAfter": 2},
                None,
            ),
            *[
                (
                    f"a fixStopsAfter of {stops!r}",
                    {"path": [step()] * 3, "fixStopsAfter": stops},
                    None,
                    "visual fixStopsAfter is not a step number from 1 to 2",
                )
                for stops in (3, 0, -1, 2.0, "2", True)
            ],
            (
                "a fixStopsAfter of 1 on a two-step path is kept",
                {"path": [step(), step()], "fixStopsAfter": 1},
                {"path": [step(), step()], "fixStopsAfter": 1},
                None,
            ),
            (
                "a null fixStopsAfter is left out",
                {"path": [step(), step()], "fixStopsAfter": None},
                {"path": [step(), step()]},
                None,
            ),
            ("null parts", {"path": None, "reach": None}, None, "missing path"),
            (
                "a visual with a map",
                visual(map={"zones": ["a", "b"], "from": "a", "to": "b"}),
                None,
                "visual.map is no longer accepted",
            ),
            ("one path step", visual([step()]), None, "path is not a list of 2 to 6 steps"),
            ("seven path steps", visual([step()] * 7), None, "path is not a list of 2 to 6 steps"),
            (
                "a 41-character actor",
                visual([step(), step(actor="a" * 41)]),
                None,
                "path step 2 actor is over 40 characters",
            ),
            (
                "a 121-character step",
                visual([step(text="a" * 121), step()]),
                None,
                "path step 1 step is over 120 characters",
            ),
            (
                "a path step without a zone",
                visual([step(), {"actor": "a stranger", "step": "Opens a PR."}]),
                None,
                "path step 2 zone is not a non-empty string",
            ),
            ("a 41-character zone", zoned("a", "b" * 41), None, "path step 2 zone is over 40 characters"),
            ("zones a, b, c pass", zoned("a", "b", "c"), zoned("a", "b", "c"), None),
            ("a zone held over steps passes", zoned("a", "a", "b", "b"), zoned("a", "a", "b", "b"), None),
            ("zones a, b, a", zoned("a", "b", "a"), None, "path returns to zone a"),
            ("four distinct zones", zoned("a", "b", "c", "d"), None, "path has more than 3 zones"),
            (
                "a 61-character crosses",
                visual([step(), step(zone="b", crosses="x" * 61)]),
                None,
                "path step 2 crosses is over 60 characters",
            ),
            (
                "an empty crosses",
                visual([step(), step(zone="b", crosses=" ")]),
                None,
                "path step 2 crosses is not a non-empty string",
            ),
            ("a null crosses is left out", visual([step(), step(crosses=None)]), visual(), None),
            (
                "an empty now",
                visual(reach={"now": [], "afterFix": []}),
                None,
                "reach now is not a list of 1 to 4 items",
            ),
            (
                "five afterFix items",
                visual(reach={"now": ["Run code."], "afterFix": ["x"] * 5}),
                None,
                "reach afterFix is not a list of 0 to 4 items",
            ),
            ("not an object", ["path"], None, "is not an object"),
            (
                "a missing afterFix is stored as empty",
                visual(reach={"now": ["Run code."]}),
                visual(),
                None,
            ),
            ("a path step that is not an object", visual([step(), "x"]), None, "path step 2 is not an object"),
            ("a reach that is not an object", visual(reach=["x"]), None, "reach is not an object"),
            (
                "a reach item that is not a string",
                visual(reach={"now": [3]}),
                None,
                "reach now item is not a non-empty string",
            ),
            (
                "an empty afterFix item",
                visual(reach={"now": ["Run code."], "afterFix": [""]}),
                None,
                "reach afterFix item is not a non-empty string",
            ),
            (
                "a 121-character reach item",
                visual(reach={"now": ["a" * 121]}),
                None,
                "reach now item is over 120 characters",
            ),
        ]

        for name, given_visual, want, want_error in cases:
            with self.subTest(name):
                # given
                given = json.loads(json.dumps(given_visual))

                # when
                if want_error is None:
                    got = findings.check_visual(given)
                else:
                    with self.assertRaises(ValueError) as raised:
                        findings.check_visual(given)

                # then
                if want_error is None:
                    self.assertEqual(got, want)
                else:
                    self.assertEqual(str(raised.exception), want_error)


class TestSkipKnown(unittest.TestCase):
    def test_skip_known(self):
        dependency = {**DEPENDENCY_IDENTITY}
        other_hash = {**CODE_IDENTITY, "hash": code_hash(OTHER_CODE)}
        cases = [
            (
                "code identity in accepted is skipped",
                [parsed()],
                model_with(accepted=[{"identity": CODE_IDENTITY, "title": "t", "reason": "r"}]),
                security_with(),
                [],
                1,
            ),
            (
                "same class and file with another hash is kept",
                [parsed()],
                model_with(accepted=[{"identity": other_hash, "title": "t"}]),
                security_with(),
                [parsed()],
                0,
            ),
            (
                "dependency identity in tracked is skipped",
                [parsed(identity=dependency), parsed()],
                model_with(),
                security_with(tracked=[{"identity": DEPENDENCY_IDENTITY, "card": None}]),
                [parsed()],
                1,
            ),
            (
                "override raises a low input to medium",
                [parsed(severity="low")],
                model_with(overrides=[{"identity": CODE_IDENTITY, "severity": "medium"}]),
                security_with(),
                [parsed(severity="medium")],
                0,
            ),
            (
                "override turns medium into high",
                [parsed(severity="medium")],
                model_with(overrides=[{"identity": CODE_IDENTITY, "severity": "high"}]),
                security_with(),
                [parsed()],
                0,
            ),
            (
                "override of low drops the input",
                [parsed(), parsed(identity=dependency)],
                model_with(overrides=[{"identity": CODE_IDENTITY, "severity": "low"}]),
                security_with(),
                [parsed(identity=dependency)],
                1,
            ),
            (
                "malformed entries are ignored",
                [parsed()],
                model_with(accepted=["MPL-1 F1", {"title": "t"}], overrides=[{"identity": CODE_IDENTITY}]),
                security_with(tracked="none"),
                [parsed()],
                0,
            ),
        ]

        for name, found, model, security, want, want_skipped in cases:
            with self.subTest(name):
                # given
                # when
                got, skipped = findings.skip_known(found, model, security)

                # then
                self.assertEqual(got, want)
                self.assertEqual(skipped, want_skipped)


class TestMain(unittest.TestCase):
    def test_main(self):
        good = json.dumps([item()])
        argv = ["findings.py", "write", KEY, "--head", HEAD]
        newer = json.dumps({**file(1, []), "version": 2})
        cases = [
            ("writes to MAPLE_FINDINGS_DIR", argv, good, None, 0, "", {"round": 1, "ids": ["F1"], "dropped": 0}),
            (
                "bad key",
                ["findings.py", "write", "mpl-1", "--head", HEAD],
                good,
                None,
                1,
                "reading findings input: bad card key mpl-1\n",
                None,
            ),
            (
                "unknown chip",
                argv,
                json.dumps([item(chips=["scary"])]),
                None,
                1,
                "reading findings input: item 1: unknown chip scary\n",
                None,
            ),
            (
                "bad visual",
                argv,
                json.dumps([item(), item(visual={**VISUAL, "path": VISUAL["path"][:1]})]),
                None,
                1,
                "reading findings input: item 2 visual: path is not a list of 2 to 6 steps\n",
                None,
            ),
            (
                "missing headline",
                argv,
                json.dumps([{key: value for key, value in item().items() if key != "headline"}]),
                None,
                1,
                "reading findings input: item 1: missing headline\n",
                None,
            ),
            (
                "missing attacker",
                argv,
                json.dumps([{key: value for key, value in item().items() if key != "attacker"}]),
                None,
                1,
                "reading findings input: item 1: missing attacker\n",
                None,
            ),
            (
                "headline over 160 characters",
                argv,
                json.dumps([item(headline="x" * 161)]),
                None,
                1,
                "reading findings input: item 1: headline is over 160 characters\n",
                None,
            ),
            (
                "attacker over 60 characters",
                argv,
                json.dumps([item(attacker="x" * 61)]),
                None,
                1,
                "reading findings input: item 1: attacker is over 60 characters\n",
                None,
            ),
            (
                "likelihood maybe",
                argv,
                json.dumps([item(likelihood="maybe")]),
                None,
                1,
                "reading findings input: item 1: likelihood is not likely, possible, or unlikely\n",
                None,
            ),
            (
                "fixSize huge",
                argv,
                json.dumps([item(fixSize="huge")]),
                None,
                1,
                "reading findings input: item 1: fixSize is not small, medium, or large\n",
                None,
            ),
            (
                "recommend not an object",
                argv,
                json.dumps([item(recommend="fix-now")]),
                None,
                1,
                "reading findings input: item 1: recommend is not an object\n",
                None,
            ),
            (
                "recommend decision ignore",
                argv,
                json.dumps([item(recommend={"decision": "ignore", "why": "w"})]),
                None,
                1,
                "reading findings input: item 1: recommend decision is not "
                "fix-now, fix-later, accept-risk, or not-real\n",
                None,
            ),
            (
                "recommend why over 200 characters",
                argv,
                json.dumps([item(recommend={"decision": "fix-now", "why": "w" * 201})]),
                None,
                1,
                "reading findings input: item 1: recommend why is over 200 characters\n",
                None,
            ),
            (
                "a visual with a map",
                argv,
                json.dumps([item(visual={**VISUAL, "map": {"zones": ["a", "b"], "from": "a", "to": "b"}})]),
                None,
                1,
                "reading findings input: visual.map is no longer accepted\n",
                None,
            ),
            (
                "missing visual",
                argv,
                json.dumps([{key: value for key, value in item().items() if key != "visual"}]),
                None,
                1,
                "reading findings input: item 1: missing visual\n",
                None,
            ),
            (
                "null visual",
                argv,
                json.dumps([item(visual=None)]),
                None,
                1,
                "reading findings input: item 1 visual: is not an object\n",
                None,
            ),
            (
                "a fixStopsAfter past the path",
                argv,
                json.dumps([item(visual={"path": VISUAL["path"], "fixStopsAfter": 2})]),
                None,
                1,
                "reading findings input: item 1 visual: visual fixStopsAfter is not a step number from 1 to 1\n",
                None,
            ),
            (
                "prose over 300 characters",
                argv,
                json.dumps([item(what="x" * 301)]),
                None,
                1,
                "reading findings input: item 1: what is over 300 characters\n",
                None,
            ),
            (
                "missing field",
                argv,
                json.dumps([{key: value for key, value in item().items() if key != "how"}]),
                None,
                1,
                "reading findings input: item 1: missing how\n",
                None,
            ),
            (
                "over 3 chips",
                argv,
                json.dumps([item(chips=["runs-code", "leaks-data", "costs-money", "supply-chain"])]),
                None,
                1,
                "reading findings input: item 1: chips is not a list of up to 3\n",
                None,
            ),
            (
                "unknown source",
                argv,
                json.dumps([item(sources=["someone"])]),
                None,
                1,
                "reading findings input: item 1: unknown source someone\n",
                None,
            ),
            (
                "empty sources",
                argv,
                json.dumps([item(sources=[])]),
                None,
                1,
                "reading findings input: item 1: sources is not a non-empty list\n",
                None,
            ),
            (
                "line 0",
                argv,
                json.dumps([item(line=0)]),
                None,
                1,
                "reading findings input: item 1: line is not a positive number or null\n",
                None,
            ),
            (
                "line true",
                argv,
                json.dumps([item(line=True)]),
                None,
                1,
                "reading findings input: item 1: line is not a positive number or null\n",
                None,
            ),
            (
                "line text",
                argv,
                json.dumps([item(line="3")]),
                None,
                1,
                "reading findings input: item 1: line is not a positive number or null\n",
                None,
            ),
            (
                "unknown identity kind",
                argv,
                json.dumps([item(identity={"kind": "other"})]),
                None,
                1,
                "reading findings input: item 1: identity kind is not code or dependency\n",
                None,
            ),
            (
                "class not kebab-case",
                argv,
                json.dumps([item(identity={**item()["identity"], "class": "Command Injection"})]),
                None,
                1,
                "reading findings input: item 1: identity class is not a kebab-case slug\n",
                None,
            ),
            (
                "identity without code",
                argv,
                json.dumps([item(identity={"kind": "code", "class": "x", "file": "a.ts"})]),
                None,
                1,
                "reading findings input: item 1: identity code is not a non-empty string\n",
                None,
            ),
            (
                "title over 120 characters",
                argv,
                json.dumps([item(title="x" * 121)]),
                None,
                1,
                "reading findings input: item 1: title is over 120 characters\n",
                None,
            ),
            (
                "existing file not json",
                argv,
                good,
                "{",
                1,
                f"reading findings: {KEY}.json: not valid JSON\n",
                None,
            ),
            (
                "existing file without findings",
                argv,
                good,
                json.dumps({"version": 1}),
                1,
                f"reading findings: {KEY}.json: not a findings file\n",
                None,
            ),
            (
                "existing file without a round",
                argv,
                good,
                json.dumps({k: v for k, v in file(1, []).items() if k != "round"}),
                1,
                f"reading findings: {KEY}.json: not a findings file\n",
                None,
            ),
            (
                "existing finding with a text identity",
                argv,
                good,
                json.dumps(file(1, [stored("F1", identity="x")])),
                1,
                f"reading findings: {KEY}.json: not a findings file\n",
                None,
            ),
            (
                "existing finding with a text decision",
                argv,
                good,
                json.dumps(file(1, [stored("F1", decision="fix-now")])),
                1,
                f"reading findings: {KEY}.json: not a findings file\n",
                None,
            ),
            (
                "existing finding without an id",
                argv,
                good,
                json.dumps(file(1, [{"decision": None}])),
                1,
                f"reading findings: {KEY}.json: not a findings file\n",
                None,
            ),
            ("not json", argv, "{", None, 1, "reading findings input: not valid JSON\n", None),
            ("not an array", argv, "{}", None, 1, "reading findings input: expected a JSON array\n", None),
            (
                "newer file version",
                argv,
                good,
                newer,
                1,
                f"reading findings: {KEY}.json is from a newer version\n",
                None,
            ),
            ("no arguments", ["findings.py"], good, None, 2, USAGE, None),
            ("no head", ["findings.py", "write", KEY], good, None, 2, USAGE, None),
            ("base without a sha", [*argv, "--base"], good, None, 2, USAGE, None),
            ("unknown option", [*argv, "--bass", "x"], good, None, 2, USAGE, None),
            (
                "rename fails",
                argv,
                good,
                None,
                1,
                f"writing findings: {KEY}.json: Permission denied\n",
                None,
            ),
        ]
        rename_errors = {"rename fails": OSError(13, "Permission denied")}

        for name, args, stdin_text, existing, want_code, want_stderr, want_output in cases:
            with self.subTest(name):
                # given
                stdout = io.StringIO()
                stderr = io.StringIO()
                code = 0
                with (
                    tempfile.TemporaryDirectory() as folder,
                    tempfile.TemporaryDirectory() as decisions_folder,
                    mock.patch.dict(
                        os.environ,
                        {"MAPLE_FINDINGS_DIR": folder, "MAPLE_DECISIONS_DIR": decisions_folder},
                    ),
                    mock.patch.object(findings, "trusted_decisions_folder", return_value=Path(decisions_folder)),
                ):
                    path = os.path.join(folder, f"{KEY}.json")
                    if existing is not None:
                        with open(path, "w") as handle:
                            handle.write(existing)

                    rename = mock.patch.object(findings.os, "replace", side_effect=rename_errors.get(name, os.replace))

                    # when
                    with mock.patch.object(sys, "argv", args), mock.patch.object(
                        sys, "stdin", io.StringIO(stdin_text)
                    ), rename:
                        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                            try:
                                findings.main()
                            except SystemExit as exit_error:
                                code = exit_error.code

                    # then
                    self.assertEqual(code, want_code)
                    self.assertEqual(stderr.getvalue(), want_stderr)
                    self.assertEqual(json.loads(stdout.getvalue()) if stdout.getvalue() else None, want_output)
                    self.assertEqual(os.path.exists(path), want_code == 0 or existing is not None)
                    self.assertEqual([entry for entry in os.listdir(folder) if entry.endswith(".tmp")], [])

        model_text = (TEMPLATES / "trust-model.yaml").read_text()
        security_text = (TEMPLATES / "security.yaml").read_text()
        model_data = yaml.safe_load(model_text)
        accepted = yaml.safe_dump({**model_data, "accepted": [{"identity": CODE_IDENTITY}]})
        raised = yaml.safe_dump({**model_data, "overrides": [{"identity": CODE_IDENTITY, "severity": "high"}]})
        lifted = yaml.safe_dump({**model_data, "overrides": [{"identity": CODE_IDENTITY, "severity": "medium"}]})
        two = json.dumps([item(), other_item()])
        base_cases = [
            (
                "base opted in skips the accepted input",
                {MODEL: accepted, SECURITY: security_text},
                None,
                two,
                {"round": 1, "ids": ["F1"], "dropped": 0, "skipped": 1},
                {"F1": "high"},
            ),
            (
                "base opted in with nothing to skip prints skipped 0",
                {MODEL: model_text, SECURITY: security_text},
                None,
                two,
                {"round": 1, "ids": ["F1", "F2"], "dropped": 0, "skipped": 0},
                {"F1": "high", "F2": "high"},
            ),
            (
                "undecided finding accepted at the base is removed",
                {MODEL: accepted, SECURITY: security_text},
                old_file([stored("F1")]),
                json.dumps([item()]),
                {"round": 2, "ids": [], "dropped": 0, "skipped": 1},
                {},
            ),
            (
                "override at the base sets the written severity",
                {MODEL: raised, SECURITY: security_text},
                None,
                json.dumps([item(severity="medium")]),
                {"round": 1, "ids": ["F1"], "dropped": 0, "skipped": 0},
                {"F1": "high"},
            ),
            (
                "override at the base raises a low input",
                {MODEL: lifted, SECURITY: security_text},
                None,
                json.dumps([item(severity="low"), other_item(severity="low")]),
                {"round": 1, "ids": ["F1"], "dropped": 1, "skipped": 0},
                {"F1": "medium"},
            ),
            (
                "base with security off keeps everything",
                {MODEL: accepted, SECURITY: security_text.replace("enabled: true", "enabled: false")},
                None,
                two,
                {"round": 1, "ids": ["F1", "F2"], "dropped": 0},
                {"F1": "high", "F2": "high"},
            ),
            (
                "base without the files keeps everything",
                {},
                None,
                two,
                {"round": 1, "ids": ["F1", "F2"], "dropped": 0},
                {"F1": "high", "F2": "high"},
            ),
            (
                "bad yaml at the base keeps everything and warns",
                {MODEL: "assets: [\n", SECURITY: security_text},
                None,
                two,
                {"round": 1, "ids": ["F1", "F2"], "dropped": 0},
                {"F1": "high", "F2": "high"},
            ),
        ]

        for name, files, existing, stdin_text, want_output, want_severities in base_cases:
            with self.subTest(name):
                # given
                stdout = io.StringIO()
                stderr = io.StringIO()
                with (
                    tempfile.TemporaryDirectory() as folder,
                    tempfile.TemporaryDirectory() as repo,
                    tempfile.TemporaryDirectory() as decisions_folder,
                    mock.patch.dict(
                        os.environ,
                        {"MAPLE_FINDINGS_DIR": folder, "MAPLE_DECISIONS_DIR": decisions_folder},
                    ),
                    mock.patch.object(findings, "trusted_decisions_folder", return_value=Path(decisions_folder)),
                ):
                    base = commit_files(repo, files)
                    args = ["findings.py", "write", KEY, "--head", HEAD, "--base", base]
                    path = os.path.join(folder, f"{KEY}.json")
                    if existing is not None:
                        with open(path, "w") as handle:
                            json.dump(existing, handle)

                    # when
                    with contextlib.chdir(repo), mock.patch.object(sys, "argv", args), mock.patch.object(
                        sys, "stdin", io.StringIO(stdin_text)
                    ), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                        findings.main()

                    # then
                    got = json.loads(stdout.getvalue())
                    warning = got.pop("warning", None)
                    self.assertEqual(got, want_output)
                    self.assertEqual(stderr.getvalue(), "")
                    with open(path) as handle:
                        written = json.load(handle)["findings"]
                    self.assertEqual({finding["id"]: finding["severity"] for finding in written}, want_severities)
                    if name.endswith("warns"):
                        self.assertRegex(warning, rf"\Areading trust model: {MODEL}: .+; findings unfiltered\Z")
                    else:
                        self.assertIsNone(warning)


def run_main(args, existing, decisions=None):
    stdout = io.StringIO()
    stderr = io.StringIO()
    code = 0
    with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as decisions_folder:
        environ = {"MAPLE_FINDINGS_DIR": folder, "MAPLE_DECISIONS_DIR": decisions_folder}
        if decisions is not None:
            Path(decisions_folder, f"{KEY}.json").write_text(json.dumps(decisions))
        path = os.path.join(folder, f"{KEY}.json")
        if existing is not None:
            with open(path, "w") as handle:
                handle.write(existing if isinstance(existing, str) else json.dumps(existing))
        with mock.patch.dict(os.environ, environ), mock.patch.object(
            sys, "argv", ["findings.py", *args]
        ), mock.patch.object(findings, "now", return_value=NOW), mock.patch.object(
            findings, "trusted_decisions_folder", return_value=Path(decisions_folder)
        ):
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                try:
                    findings.main()
                except SystemExit as exit_error:
                    code = exit_error.code
        saved = None
        if os.path.exists(path):
            with open(path) as handle:
                raw = handle.read()
            saved = raw if isinstance(existing, str) else json.loads(raw)
        leftovers = [entry for entry in os.listdir(folder) if entry.endswith(".tmp")]
    return code, stdout.getvalue(), stderr.getvalue(), saved, leftovers


def record(finding):
    return {
        "id": finding["id"],
        "identity": finding["identity"],
        "decision": finding["decision"],
        "severityOverride": finding["severityOverride"],
        "fingerprint": findings.fingerprint(finding),
    }


class TestRead(unittest.TestCase):
    def test_read(self):
        fix_later = {"kind": "fix-later", "reason": None, "decidedAt": EARLIER}
        overridden = stored("F1", decision=DECIDED, severityOverride="medium", lesson=LESSON)
        lowered = stored("F1", decision=FIX_NOW, severityOverride="low")
        applied = stored("F2", decision=FIX_NOW, applied=APPLIED)
        later = other_stored("F3", decision=fix_later)
        cases = [
            ("missing file prints an empty list", None, [], []),
            ("file with no findings prints an empty list", file(1, []), [], []),
            (
                "lists decided unapplied findings only",
                file(2, [stored("F1"), applied, later]),
                [record(applied), record(later)],
                [later],
            ),
            (
                "override replaces the severity",
                file(1, [overridden]),
                [record(overridden)],
                [{**overridden, "severity": "medium"}],
            ),
            (
                "override can lower to low",
                file(1, [lowered]),
                [record(lowered)],
                [{**lowered, "severity": "low"}],
            ),
            ("a decision only in the findings file is not listed", file(1, [later]), [], []),
            (
                "a decision whose finding text changed is not listed",
                file(1, [{**later, "title": "Rewritten by a session"}]),
                [record(later)],
                [],
            ),
        ]

        for name, existing, decisions, want in cases:
            with self.subTest(name):
                # given
                args = ["read", KEY]

                # when
                code, stdout, stderr, _, _ = run_main(args, existing, decisions)

                # then
                self.assertEqual((code, stderr), (0, ""))
                self.assertEqual(json.loads(stdout), want)

    def test_read_errors(self):
        newer = {**file(1, []), "version": 2}
        cases = [
            ("damaged file", ["read", KEY], "{", 1, f"reading findings: {KEY}.json: not valid JSON\n"),
            ("newer file", ["read", KEY], newer, 1, f"reading findings: {KEY}.json is from a newer version\n"),
            ("bad card key", ["read", "mpl-1"], None, 2, USAGE),
            ("extra argument", ["read", KEY, "F1"], None, 2, USAGE),
        ]

        for name, args, existing, want_code, want_stderr in cases:
            with self.subTest(name):
                # given
                given = existing

                # when
                code, stdout, stderr, _, _ = run_main(args, given)

                # then
                self.assertEqual((code, stdout, stderr), (want_code, "", want_stderr))


class TestPending(unittest.TestCase):
    def test_pending(self):
        later = other_stored("F3", decision={"kind": "fix-later", "reason": None, "decidedAt": EARLIER})
        cases = [
            ("missing file has none pending", None, [], 0),
            ("an undecided finding is pending", file(1, [stored("F1")]), [], 1),
            ("a trusted decision is not pending", file(1, [stored("F1"), later]), [record(later)], 1),
            ("a decision only in the findings file is pending", file(1, [later]), [], 1),
            (
                "a decision whose finding text changed is pending",
                file(1, [{**later, "title": "Rewritten by a session"}]),
                [record(later)],
                1,
            ),
        ]
        errors = [
            ("a bad card key prints usage", ["pending", "mpl-1"]),
            ("an extra argument prints usage", ["pending", KEY, "F1"]),
        ]

        for name, existing, decisions, want in cases:
            with self.subTest(name):
                # given
                args = ["pending", KEY]

                # when
                code, stdout, stderr, _, _ = run_main(args, existing, decisions)

                # then
                self.assertEqual((code, stderr), (0, ""))
                self.assertEqual(json.loads(stdout), want)

        for name, args in errors:
            with self.subTest(name):
                # given
                given = None

                # when
                code, stdout, stderr, _, _ = run_main(args, given)

                # then
                self.assertEqual((code, stdout, stderr), (2, "", USAGE))


def stamp(commit, card):
    return {"at": NOW, "commit": commit, "cardKey": card}


class TestApplied(unittest.TestCase):
    def test_applied(self):
        fix_later = {"kind": "fix-later", "reason": None, "decidedAt": EARLIER}
        maple = {"severityOverride": "medium", "lesson": LESSON, "visual": {"kind": "flow"}}
        existing = file(
            2,
            [stored("F1", decision=FIX_NOW, **maple), other_stored("F2", decision=fix_later), stored("F3")],
            resume=RESUME,
        )
        cases = [
            (
                "stamps a commit and keeps Maple's fields",
                ["applied", KEY, "F1", "--commit", "abc1234"],
                0,
                "",
                file(
                    2,
                    [
                        stored("F1", decision=FIX_NOW, applied=stamp("abc1234", None), **maple),
                        other_stored("F2", decision=fix_later),
                        stored("F3"),
                    ],
                    resume=RESUME,
                ),
            ),
            (
                "stamps a card key",
                ["applied", KEY, "F2", "--card", "MPL-400"],
                0,
                "",
                file(
                    2,
                    [
                        stored("F1", decision=FIX_NOW, **maple),
                        other_stored("F2", decision=fix_later, applied=stamp(None, "MPL-400")),
                        stored("F3"),
                    ],
                    resume=RESUME,
                ),
            ),
            (
                "stamps with neither",
                ["applied", KEY, "F2"],
                0,
                "",
                file(
                    2,
                    [
                        stored("F1", decision=FIX_NOW, **maple),
                        other_stored("F2", decision=fix_later, applied=stamp(None, None)),
                        stored("F3"),
                    ],
                    resume=RESUME,
                ),
            ),
            (
                "unknown id",
                ["applied", KEY, "F9", "--commit", "abc1234"],
                1,
                "marking finding applied: no finding F9\n",
                existing,
            ),
            (
                "undecided finding",
                ["applied", KEY, "F3", "--commit", "abc1234"],
                1,
                "marking finding applied: F3 is not decided\n",
                existing,
            ),
            (
                "stamps both a commit and a card key",
                ["applied", KEY, "F2", "--commit", "abc1234", "--card", "MPL-400"],
                0,
                "",
                file(
                    2,
                    [
                        stored("F1", decision=FIX_NOW, **maple),
                        other_stored("F2", decision=fix_later, applied=stamp("abc1234", "MPL-400")),
                        stored("F3"),
                    ],
                    resume=RESUME,
                ),
            ),
            ("unknown flag", ["applied", KEY, "F1", "--sha", "abc1234"], 2, USAGE, existing),
            ("repeated flag", ["applied", KEY, "F1", "--commit", "abc1234", "--commit", "def5678"], 2, USAGE, existing),
            ("flag without a value", ["applied", KEY, "F1", "--commit"], 2, USAGE, existing),
            ("empty flag value", ["applied", KEY, "F1", "--commit", ""], 2, USAGE, existing),
            ("no finding id", ["applied", KEY], 2, USAGE, existing),
            ("commit is not hex", ["applied", KEY, "F1", "--commit", "abc$(id)"], 2, USAGE, existing),
            ("commit is too short", ["applied", KEY, "F1", "--commit", "abc12"], 2, USAGE, existing),
            ("commit is too long", ["applied", KEY, "F1", "--commit", "a" * 65], 2, USAGE, existing),
            ("bad card key", ["applied", KEY, "F2", "--card", "mpl-400"], 2, USAGE, existing),
        ]

        no_file = (
            "no findings file",
            ["applied", KEY, "F9", "--commit", "abc1234"],
            1,
            "marking finding applied: no finding F9\n",
            None,
        )
        for name, args, want_code, want_stderr, want_file in [*cases, no_file]:
            with self.subTest(name):
                # given
                given = None if want_file is None else json.loads(json.dumps(existing))

                # when
                code, _, stderr, saved, leftovers = run_main(args, given)

                # then
                self.assertEqual(code, want_code)
                self.assertEqual(stderr, want_stderr)
                self.assertEqual(saved, want_file)
                self.assertEqual(leftovers, [])


class TestFindingsPath(unittest.TestCase):
    def test_findings_path(self):
        # given
        environ = {key: value for key, value in os.environ.items() if key != "MAPLE_FINDINGS_DIR"}

        # when
        with mock.patch.dict(os.environ, environ, clear=True):
            got = findings.findings_path(KEY)

        # then
        self.assertEqual(str(got), os.path.expanduser(f"~/.config/maple/findings/{KEY}.json"))


class TestDecisionsPath(unittest.TestCase):
    def test_decisions_path(self):
        home = pwd.getpwuid(os.getuid()).pw_dir
        default = f"{home}/.config/maple/decisions"
        pinned = {"env": {"MAPLE_DECISIONS_DIR": "/m/decisions"}}
        cases = [
            ("default", None, {}, f"{default}/MPL-1.json", None),
            (
                "the findings folder beside the default",
                None,
                {"MAPLE_FINDINGS_DIR": f"{home}/.config/maple/findings"},
                f"{default}/MPL-1.json",
                None,
            ),
            (
                "the default under another HOME is refused",
                None,
                {"HOME": "/w", "MAPLE_FINDINGS_DIR": "/w/.config/maple/findings"},
                None,
                f"refusing decisions folder /w/.config/maple/decisions: only {default} is trusted",
            ),
            (
                "another HOME with no variable uses the real default",
                None,
                {"HOME": "/w"},
                f"{default}/MPL-1.json",
                None,
            ),
            (
                "another folder from the variable is refused",
                None,
                {"MAPLE_DECISIONS_DIR": "/d"},
                None,
                f"refusing decisions folder /d: only {default} is trusted",
            ),
            (
                "a folder beside another findings folder is refused",
                None,
                {"MAPLE_FINDINGS_DIR": "/c/findings"},
                None,
                f"refusing decisions folder /c/decisions: only {default} is trusted",
            ),
            (
                "an empty variable beside another findings folder is refused",
                None,
                {"MAPLE_DECISIONS_DIR": "", "MAPLE_FINDINGS_DIR": "/c/findings"},
                None,
                f"refusing decisions folder /c/decisions: only {default} is trusted",
            ),
            ("the managed folder", pinned, {"MAPLE_DECISIONS_DIR": "/m/decisions"}, "/m/decisions/MPL-1.json", None),
            (
                "another folder than the managed one is refused",
                pinned,
                {"MAPLE_DECISIONS_DIR": "/home/dev/notes"},
                None,
                "refusing decisions folder /home/dev/notes: only /m/decisions is trusted",
            ),
            (
                "the default is refused when the managed settings pin another folder",
                pinned,
                {},
                None,
                f"refusing decisions folder {default}: only /m/decisions is trusted",
            ),
            ("managed settings with no pin use the default", {"env": {}}, {}, f"{default}/MPL-1.json", None),
            (
                "unreadable managed settings",
                "{",
                {},
                None,
                "reading managed settings: managed-settings.json: not valid JSON",
            ),
            (
                "a folder in place of the managed settings",
                FOLDER,
                {},
                None,
                "reading managed settings: managed-settings.json: Is a directory",
            ),
        ]

        for name, managed, env, want, want_error in cases:
            with self.subTest(name), tempfile.TemporaryDirectory() as directory:
                # given
                settings = Path(directory) / "managed-settings.json"
                if managed is FOLDER:
                    settings.mkdir()
                elif isinstance(managed, str):
                    settings.write_text(managed)
                elif managed is not None:
                    settings.write_text(json.dumps(managed))
                environ = {
                    key: value
                    for key, value in os.environ.items()
                    if key not in ("MAPLE_DECISIONS_DIR", "MAPLE_FINDINGS_DIR")
                }

                # when
                with (
                    mock.patch.dict(os.environ, {**environ, **env}, clear=True),
                    mock.patch.object(findings, "MANAGED_SETTINGS", settings),
                ):
                    if want_error is None:
                        got = findings.decisions_path("MPL-1")
                    else:
                        with self.assertRaises(ValueError) as raised:
                            findings.decisions_path("MPL-1")

                # then
                if want_error is None:
                    self.assertEqual(str(got), want)
                else:
                    self.assertEqual(str(raised.exception), want_error)


TRUSTED_IDENTITY = {"kind": "code", "class": "xss", "file": "a.ts", "hash": "0123456789abcdef"}
FOLDER = object()
TRUSTED_DECISION = {"kind": "accept-risk", "reason": "local only", "decidedAt": "2026-11-13T12:00:00.000Z"}


def trusted_finding(**changes):
    return {
        "id": "F1",
        "identity": TRUSTED_IDENTITY,
        "applied": None,
        "decision": None,
        "severityOverride": None,
        **changes,
    }


def trusted_file(*found):
    return {"version": 1, "round": 1, "card": "MPL-1", "findings": list(found)}


def maple_finding(**changes):
    return {
        "id": "F1",
        "identity": {"kind": "code", "class": "command-injection", "file": "src/main/x.ts", "hash": "0123456789abcdef"},
        "line": 42,
        "severity": "high",
        "sources": ["security-pass"],
        "title": "Branch name reaches a shell",
        "what": "A branch name is pasted into a command — café",
        "how": "Anyone who can push a branch",
        "impact": "Runs code",
        "defense": "Quote it",
        "chips": ["runs-code", "leaks-credentials"],
        "visual": {
            "path": [
                {"actor": "a stranger", "step": "Names a branch.", "zone": "GitHub"},
                {"actor": "Maple", "step": "Runs git.", "zone": "Maple app", "crosses": "the branch name"},
            ],
            "reach": {"now": ["Run any command."], "afterFix": []},
        },
        "applied": None,
        "decision": None,
        "severityOverride": None,
        **changes,
    }


class TestFingerprint(unittest.TestCase):
    def test_fingerprint(self):
        decided = {"kind": "not-real", "reason": None, "decidedAt": "2026-11-16T12:00:00.000Z"}
        changed = [
            ("severity", "medium"),
            ("title", "Other title"),
            ("headline", "Anyone can run commands."),
            ("what", "other"),
            ("how", "other"),
            ("impact", "other"),
            ("defense", "other"),
            ("chips", ["runs-code"]),
            ("visual", {"reach": {"now": ["Nothing."], "afterFix": []}}),
        ]
        ignored = [
            ("id", "F9"),
            ("line", 7),
            ("sources", ["agent-review"]),
            ("recommend", {"decision": "fix-now", "why": "easy"}),
            ("applied", {"at": "2026-11-16T12:00:00.000Z", "commit": "abc1234", "cardKey": None}),
            ("decision", decided),
            ("severityOverride", "low"),
            ("identity", {"kind": "dependency", "advisory": "GHSA-1", "package": "lodash"}),
            ("attacker", "anyone who can open a PR"),
            ("likelihood", "likely"),
            ("fixSize", "large"),
            ("lesson", {"note": "Quote branch names.", "mode": "now", "at": "2026-11-16T12:00:00.000Z"}),
        ]
        before = findings.fingerprint(maple_finding())
        cases = [
            ("the same judged fields give the same 64-character hex", maple_finding(), True),
            *[(f"changes when {name} changes", maple_finding(**{name: value}), False) for name, value in changed],
            *[(f"ignores {name}", maple_finding(**{name: value}), True) for name, value in ignored],
            ("a missing headline hashes like a null headline", maple_finding(headline=None), True),
        ]

        for name, given, same in cases:
            with self.subTest(name):
                # given
                finding = json.loads(json.dumps(given))

                # when
                got = findings.fingerprint(finding)

                # then
                self.assertRegex(got, r"\A[0-9a-f]{64}\Z")
                self.assertEqual(got == before, same)

        with self.subTest("matches Maple"):
            # given
            finding = maple_finding()

            # when
            got = findings.fingerprint(finding)

            # then
            self.assertEqual(got, "fb13a7b295f1ffaefc13101f7f5ff04e16c8d0bc75f5d53b5382585bcbe817bf")


class TestTrustedDecisions(unittest.TestCase):
    def test_trusted_decisions(self):
        record = {
            "id": "F1",
            "identity": TRUSTED_IDENTITY,
            "decision": TRUSTED_DECISION,
            "severityOverride": "low",
            "fingerprint": findings.fingerprint(trusted_finding()),
        }
        no_fingerprint = {key: value for key, value in record.items() if key != "fingerprint"}
        other_identity = {**TRUSTED_IDENTITY, "hash": "fedcba9876543210"}
        cases = [
            (
                "a record whose finding text changed is ignored",
                trusted_file(trusted_finding(title="Rewritten by a session")),
                [record],
                trusted_file(trusted_finding(title="Rewritten by a session")),
            ),
            (
                "a record with no fingerprint is ignored",
                trusted_file(trusted_finding()),
                [no_fingerprint],
                trusted_file(trusted_finding()),
            ),
            (
                "a matching record supplies the decision and override",
                trusted_file(trusted_finding()),
                [record],
                trusted_file(trusted_finding(decision=TRUSTED_DECISION, severityOverride="low")),
            ),
            (
                "a decision only in the findings file is dropped",
                trusted_file(trusted_finding(decision=TRUSTED_DECISION, severityOverride="low")),
                [],
                trusted_file(trusted_finding()),
            ),
            (
                "a record with the same id but another identity is ignored",
                trusted_file(trusted_finding(identity=other_identity, decision=TRUSTED_DECISION)),
                [record],
                trusted_file(trusted_finding(identity=other_identity)),
            ),
            (
                "no records clears every decision",
                trusted_file(
                    trusted_finding(decision=TRUSTED_DECISION),
                    trusted_finding(id="F2", decision=TRUSTED_DECISION, severityOverride="medium"),
                ),
                [],
                trusted_file(trusted_finding(), trusted_finding(id="F2")),
            ),
            (
                "a record with the same identity but another id is ignored",
                trusted_file(trusted_finding(id="F2")),
                [record],
                trusted_file(trusted_finding(id="F2")),
            ),
            (
                "a record that is not an object is skipped",
                trusted_file(trusted_finding()),
                ["F1", None, record],
                trusted_file(trusted_finding(decision=TRUSTED_DECISION, severityOverride="low")),
            ),
            (
                "the first matching record wins",
                trusted_file(trusted_finding()),
                [record, {**record, "severityOverride": "medium"}],
                trusted_file(trusted_finding(decision=TRUSTED_DECISION, severityOverride="low")),
            ),
            (
                "the applied stamp from the findings file is kept",
                trusted_file(trusted_finding(applied={"at": "now", "commit": None, "cardKey": "MPL-400"})),
                [record],
                trusted_file(
                    trusted_finding(
                        applied={"at": "now", "commit": None, "cardKey": "MPL-400"},
                        decision=TRUSTED_DECISION,
                        severityOverride="low",
                    )
                ),
            ),
        ]

        for name, file_data, stored, want in cases:
            with self.subTest(name):
                # given
                given = json.loads(json.dumps(file_data))

                # when
                got = findings.trusted_decisions(given, stored)

                # then
                self.assertEqual(got, want)

    def test_read_decisions(self):
        cases = [
            ("missing file gives no decisions", None, [], None),
            ("a list is read", json.dumps([{"id": "F1"}]), [{"id": "F1"}], None),
            ("bad JSON", "{", None, "reading decisions: MPL-1.json: not valid JSON"),
            ("not a list", json.dumps({"id": "F1"}), None, "reading decisions: MPL-1.json: not a decisions file"),
            ("a folder in place of the file", FOLDER, None, "reading decisions: MPL-1.json: Is a directory"),
        ]

        for name, content, want, want_error in cases:
            with self.subTest(name), tempfile.TemporaryDirectory() as directory:
                # given
                if content is FOLDER:
                    (Path(directory) / "MPL-1.json").mkdir()
                elif content is not None:
                    (Path(directory) / "MPL-1.json").write_text(content)

                # when
                with (
                    mock.patch.dict(os.environ, {"MAPLE_DECISIONS_DIR": directory}),
                    mock.patch.object(findings, "trusted_decisions_folder", return_value=Path(directory)),
                ):
                    if want_error is None:
                        got = findings.read_decisions("MPL-1")
                    else:
                        with self.assertRaises(ValueError) as raised:
                            findings.read_decisions("MPL-1")

                # then
                if want_error is None:
                    self.assertEqual(got, want)
                else:
                    self.assertEqual(str(raised.exception), want_error)


if __name__ == "__main__":
    unittest.main()
