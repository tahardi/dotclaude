import json
import sys

from review_notes import FIX_MARKER, MARKER

IGNORED = (FIX_MARKER, MARKER, "**Claude:**")
USAGE = "usage: approval.py LOGIN < PR_JSON"


def counts(review: dict, login: str) -> bool:
    body = review["body"].strip()
    return (
        (review["author"] or {}).get("login") == login
        and bool(review["submittedAt"])
        and bool(body)
        and not body.startswith(IGNORED)
    )


def latest_review(reviews: list[dict], login: str) -> dict | None:
    latest = max(
        (review for review in reviews if counts(review, login)),
        key=lambda review: review["submittedAt"],
        default=None,
    )
    return latest and {"commit": latest["commit"]["oid"], "body": latest["body"]}


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(USAGE)
    try:
        pr = json.loads(sys.stdin.read())
        head = pr["headRefOid"]
        found = latest_review(pr["reviews"], sys.argv[1])
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        sys.exit(f"reading PR reviews: {error}")
    print(json.dumps(found and {**found, "head": head}))


if __name__ == "__main__":
    main()
