import contextlib
import json
import os
import re
import sys
from pathlib import Path
from typing import TextIO

VERSION = 1
MAX_COMMENTS = 50
MAX_TEXT = 4000
MAX_ID = 20
MAX_PATH = 4096
KEY = re.compile(r"\A[A-Z][A-Z0-9]*-\d+\Z")
HEAD = re.compile(r"\A[0-9a-f]{40}\Z")
FIELDS = ("version", "card", "headSha", "summary", "comments")
COMMENT_FIELDS = ("id", "path", "line", "body", "kind", "severity")
SEVERITIES = ("high", "medium", "low")
READING = "reading review drafts"
USAGE = "usage: review_drafts.py write KEY < DRAFTS_JSON | read KEY"


def drafts_path(key: str) -> Path:
    folder = os.environ.get("MAPLE_FINDINGS_DIR") or os.path.expanduser("~/.config/maple/findings")
    return Path(folder) / "reviews" / f"{key}.json"


def save(path: Path, data: dict) -> None:
    temp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp.write_text(json.dumps(data, indent=2) + "\n")
        os.replace(temp, path)
    except OSError as error:
        raise ValueError(f"writing review drafts: {path.name}: {error.strerror or error}") from error
    finally:
        with contextlib.suppress(OSError):
            temp.unlink()


def check_fields(value: object, fields: tuple, where: str) -> None:
    if not isinstance(value, dict):
        raise ValueError(f"{where}: not an object")
    for name in fields:
        if name not in value:
            raise ValueError(f"{where}: missing {name}")
    for name in value:
        if name not in fields:
            raise ValueError(f"{where}: unknown field {name}")


def maple_length(value: str) -> int:
    return len(value.encode("utf-16-le", "surrogatepass")) // 2


def check_text(value: object, limit: int, where: str) -> None:
    if not isinstance(value, str):
        raise ValueError(f"{where} is not text")
    if maple_length(value) > limit:
        raise ValueError(f"{where} is over {limit} characters")


def check_filled(value: object, limit: int, where: str) -> None:
    check_text(value, limit, where)
    if not value:
        raise ValueError(f"{where} is empty")


def check_comment(comment: object, number: int) -> None:
    where = f"{READING}: comment {number}"
    check_fields(comment, COMMENT_FIELDS, where)
    check_filled(comment["id"], MAX_ID, f"{where}: id")
    where = f"{READING}: comment {comment['id']}"
    check_filled(comment["path"], MAX_PATH, f"{where}: path")
    if any(part in ("", ".", "..") for part in re.split(r"[/\\]", comment["path"])):
        raise ValueError(f"{where}: path is not relative")
    if type(comment["line"]) is not int or comment["line"] < 1:
        raise ValueError(f"{where}: line is not a whole number of 1 or more")
    check_filled(comment["body"], MAX_TEXT, f"{where}: body")
    if comment["kind"] not in ("review", "security"):
        raise ValueError(f"{where}: kind is not review or security")
    if comment["kind"] == "review" and comment["severity"] is not None:
        raise ValueError(f"{where}: severity is not null for a review comment")
    if comment["kind"] == "security" and comment["severity"] not in SEVERITIES:
        raise ValueError(f"{where}: severity is not high, medium, or low")


def parse(data: object, key: str) -> dict:
    check_fields(data, FIELDS, READING)
    if type(data["version"]) is not int or data["version"] != VERSION:
        raise ValueError(f"{READING}: version is not {VERSION}")
    if data["card"] != key:
        raise ValueError(f"{READING}: card is {data['card']}, not {key}")
    if not isinstance(data["headSha"], str) or not HEAD.match(data["headSha"]):
        raise ValueError(f"{READING}: headSha is not a full commit")
    check_text(data["summary"], MAX_TEXT, f"{READING}: summary")
    if not isinstance(data["comments"], list):
        raise ValueError(f"{READING}: comments is not a list")
    if len(data["comments"]) > MAX_COMMENTS:
        raise ValueError(f"{READING}: more than {MAX_COMMENTS} comments")
    seen = set()
    for number, comment in enumerate(data["comments"], 1):
        check_comment(comment, number)
        if comment["id"] in seen:
            raise ValueError(f"{READING}: duplicate comment id {comment['id']}")
        seen.add(comment["id"])
    return data


def load(source: TextIO) -> object:
    try:
        return json.load(source)
    except ValueError as error:
        raise ValueError(f"{READING}: not valid JSON") from error


def write(key: str, data: object) -> dict:
    drafts = parse(data, key)
    save(drafts_path(key), drafts)
    return {"comments": len(drafts["comments"])}


def read(key: str) -> dict | None:
    path = drafts_path(key)
    try:
        with path.open(encoding="utf-8") as file:
            return parse(load(file), key)
    except FileNotFoundError:
        return None
    except OSError as error:
        raise ValueError(f"{READING}: {path.name}: {error.strerror or error}") from error


def run(args: list) -> dict | None:
    if len(args) == 2 and KEY.match(args[1]):
        if args[0] == "write":
            return write(args[1], load(sys.stdin))
        if args[0] == "read":
            return read(args[1])
    print(USAGE, file=sys.stderr)
    sys.exit(2)


def main() -> None:
    try:
        result = run(sys.argv[1:])
    except ValueError as error:
        print(error, file=sys.stderr)
        sys.exit(1)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
