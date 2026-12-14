#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Collect the open-form legal reviews from GitHub into the review files.

Usage: python3 scripts/collect-reviews.py [--repo OWNER/NAME] [--issues FILE.json]

Reads the issues filed by /pregled (labelled `legal-review`, or carrying the review marker) with
the `gh` CLI, parses the machine-readable block each one carries (apps/web/lib/review.ts) and
writes:

- review/rounds/public/answers.jsonl, one answer per finding review, in the shape of a round's
  answers (review/README.md §8). Reviewer ids are pseudonyms, `H-<issue number>`; `role` is
  `open` (not blind, so not counted towards precision or κ, §7) and the profession is kept in
  `profession`. The issue URL is added to the sources.
- data/reviews/opinions.json, the opinions per finding id that the finding pages show.

Issues closed as not planned (a test, spam, a withdrawn submission) are skipped, and so are
issues without a block. No email or conflict note is ever in an issue, so none is written here.
`--issues` reads a saved `gh issue list --json …` answer instead of calling GitHub."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKER = "<!-- koigonapisa:review v1 -->"
LABEL = "legal-review"
FIELDS = "number,url,body,state,stateReason,createdAt"
VERDICTS = {"confirm", "dispute", "unclear"}
ANSWERS = {"yes", "no", "unclear"}


def parse_block(body: str) -> dict | None:
    """The review record in an issue body, or None.

    >>> parse_block('x\\n' + MARKER + '\\n```json\\n{"v": 1, "item": "f:a", "verdict": "confirm"}\\n```')
    {'v': 1, 'item': 'f:a', 'verdict': 'confirm'}
    >>> parse_block('```json\\n{"v": 1}\\n```') is None
    True
    >>> parse_block(MARKER + '\\n```json\\n{"v": 1, "item": "f:a", "verdict": "maybe"}\\n```') is None
    True
    """
    at = body.find(MARKER)
    if at < 0:
        return None
    rest = body[at + len(MARKER):].lstrip()
    if not rest.startswith("```json"):
        return None
    end = rest.find("\n```", len("```json"))
    if end < 0:
        return None
    try:
        rec = json.loads(rest[len("```json"):end])
    except json.JSONDecodeError:
        return None
    if not isinstance(rec, dict) or rec.get("v") != 1 or not isinstance(rec.get("item"), str):
        return None
    if rec.get("verdict") not in VERDICTS:
        return None
    return rec


def answer(issue: dict, rec: dict) -> dict:
    """One line of answers.jsonl.

    >>> a = answer({"number": 7, "url": "https://x/7"}, {"item": "f:a", "verdict": "dispute",
    ...     "reading": "no", "facts": "yes", "role": "attorney", "conflict": False,
    ...     "reason": "чл. 5 е преномериран", "sources": ["https://dv"], "reviewer": "Иван"})
    >>> a["reviewer"], a["role"], a["profession"], a["sources"]
    ('H-7', 'open', 'attorney', ['https://dv', 'https://x/7'])
    """
    sources = [s for s in rec.get("sources") or [] if isinstance(s, str)]
    return {
        "item": rec["item"],
        "reviewer": f"H-{issue['number']}",
        "verdict": rec["verdict"],
        "role": "open",
        "conflict": bool(rec.get("conflict")),
        "reading": rec.get("reading") if rec.get("reading") in ANSWERS else "unclear",
        "facts": rec.get("facts") if rec.get("facts") in ANSWERS else "unclear",
        "reason": rec.get("reason") or "",
        "sources": [*sources, issue["url"]],
        "profession": rec.get("role") or "other",
    }


def gh_issues(repo: str) -> list[dict]:
    """Issues with the label, plus any carrying the marker without it, newest data from GitHub."""
    def run(*args: str) -> list[dict]:
        out = subprocess.run(
            ["gh", "issue", "list", "-R", repo, "--state", "all", "--limit", "2000", "--json", FIELDS, *args],
            check=True, capture_output=True, text=True,
        ).stdout
        return json.loads(out)

    by_number = {i["number"]: i for i in run("--label", LABEL)}
    for i in run("--search", '"koigonapisa:review v1" in:body'):
        by_number.setdefault(i["number"], i)
    return [by_number[n] for n in sorted(by_number)]


def collect(issues: list[dict]) -> tuple[list[dict], dict[str, list[dict]]]:
    answers: list[dict] = []
    opinions: dict[str, list[dict]] = {}
    for issue in sorted(issues, key=lambda i: i["number"]):
        if (issue.get("stateReason") or "").upper() == "NOT_PLANNED":
            continue
        rec = parse_block(issue.get("body") or "")
        if not rec or not rec["item"].startswith("f:"):
            continue
        a = answer(issue, rec)
        answers.append(a)
        opinions.setdefault(rec["item"][2:], []).append({
            "issue": issue["number"],
            "url": issue["url"],
            "date": (issue.get("createdAt") or "")[:10],
            "verdict": a["verdict"],
            "reading": a["reading"],
            "facts": a["facts"],
            "role": a["profession"],
            "conflict": a["conflict"],
        })
    return answers, opinions


ABOUT = (
    "Opinions from the open review form (/pregled), per finding, as given. Written by "
    "scripts/collect-reviews.py from the public GitHub issues labelled legal-review. Not blind; "
    "not counted towards precision or κ (review/README.md §7)."
)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default="alethialabs-io/koigonapisa")
    ap.add_argument("--issues", type=Path, help="a saved `gh issue list --json` answer, instead of GitHub")
    ap.add_argument("--answers", type=Path, default=ROOT / "review/rounds/public/answers.jsonl")
    ap.add_argument("--opinions", type=Path, default=ROOT / "data/reviews/opinions.json")
    args = ap.parse_args(argv)

    issues = json.loads(args.issues.read_text(encoding="utf-8")) if args.issues else gh_issues(args.repo)
    answers, opinions = collect(issues)

    args.answers.parent.mkdir(parents=True, exist_ok=True)
    args.answers.write_text("".join(json.dumps(a, ensure_ascii=False) + "\n" for a in answers), encoding="utf-8")
    args.opinions.parent.mkdir(parents=True, exist_ok=True)
    doc = {"about": ABOUT, "findings": dict(sorted(opinions.items()))}
    args.opinions.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(answers)} answers on {len(opinions)} findings from {len(issues)} issues", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
