#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Borislav Borisov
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

And the lawyers' verdicts from /za-yuristi (docs/REVIEW-LAWYERS.md), from issues labelled
`lawyer-verdict` and `lawyer-registry` that the site filed (their author must be the site's
GitHub login, `--trusted`; anyone else's issue with the same marker is ignored):

- data/reviews/lawyer-verdicts.json, every verdict with its pseudonymous reviewer id;
- data/reviews/lawyers.json, the lawyers checked against a public register: pseudonymous id,
  route, when and how they were checked, and a name only for those who opted in;
- review/rounds/lawyers/score.json, κ and per-kind precision from them (murtvi.lawyers).

Issues closed as not planned (a test, spam, a withdrawn submission) are skipped, and so are
issues without a block. No email or conflict note is ever in an issue, so none is written here.
`--issues` reads a saved `gh issue list --json …` answer instead of calling GitHub."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKER = "<!-- koigonapisa:review v1 -->"
LABEL = "legal-review"
FIELDS = "number,url,body,state,stateReason,createdAt,author,labels"
LAWYER_VERDICT = "<!-- koigonapisa:lawyer-verdict v1 -->"
LAWYER_REGISTRY = "<!-- koigonapisa:lawyer v1 -->"
ROUTES = {"advocate", "magistrate", "notary", "academic"}
VERDICTS = {"confirm", "dispute", "unclear"}
ANSWERS = {"yes", "no", "unclear"}


def json_block(body: str, marker: str) -> dict | None:
    """The JSON object in the fenced block right after ``marker``, or None.

    >>> json_block('x\\n' + LAWYER_REGISTRY + '\\n```json\\n{"v": 1, "id": "L-a"}\\n```', LAWYER_REGISTRY)
    {'v': 1, 'id': 'L-a'}
    """
    at = body.find(marker)
    if at < 0:
        return None
    rest = body[at + len(marker):].lstrip()
    if not rest.startswith("```json"):
        return None
    end = rest.find("\n```", len("```json"))
    if end < 0:
        return None
    try:
        rec = json.loads(rest[len("```json"):end])
    except json.JSONDecodeError:
        return None
    return rec if isinstance(rec, dict) and rec.get("v") == 1 else None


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


def _labels(issue: dict) -> set[str]:
    return {(x.get("name") if isinstance(x, dict) else str(x)) for x in issue.get("labels") or []}


def _trusted(issue: dict, trusted: set[str]) -> bool:
    login = (issue.get("author") or {}).get("login") or ""
    return login in trusted and (issue.get("stateReason") or "").upper() != "NOT_PLANNED"


def collect_lawyers(issues: list[dict], trusted: set[str]) -> tuple[list[dict], dict[str, dict]]:
    """(verdicts, registry) from the site's lawyer issues (module doc).

    A registry entry counts only when a maintainer approved it (``by: maintainer``) or the site
    checked a КЕП and found exactly that name under the number in the register (``by: kep``).
    ``by: register`` (a name and number someone typed, matched by CI) proves nobody's identity
    and never counts, ``register-ok`` or not. ``revoked`` on any of the id's issues revokes it.
    A verdict counts only for an id in this registry (lawyers.py ``countable``).

    >>> bot = {"login": "bot"}
    >>> reg = lambda n, rec, labels=(): {"number": n, "url": f"u/{n}", "createdAt": "2026-12-23T10:00:00Z",
    ...     "author": bot, "labels": [{"name": x} for x in labels],
    ...     "body": LAWYER_REGISTRY + "\\n```json\\n" + json.dumps({"v": 1, **rec}) + "\\n```"}
    >>> _, r = collect_lawyers([reg(1, {"id": "L-a", "route": "academic", "by": "maintainer"}),
    ...     reg(2, {"id": "L-b", "route": "advocate", "by": "register", "name": "Анна", "number": "1100"}),
    ...     reg(3, {"id": "L-c", "route": "advocate", "by": "register", "number": "7"}, ["register-ok"]),
    ...     reg(4, {"id": "L-k", "route": "notary", "by": "kep", "holder": "H-0123456789abcdef"}),
    ...     reg(5, {"id": "L-x", "route": "notary", "by": "anything"})], {"bot"})
    >>> sorted(r), r["L-k"]
    (['L-a', 'L-k'], {'route': 'notary', 'verified': '2026-12-23', 'by': 'kep', 'holder': 'H-0123456789abcdef'})
    """
    verdicts: list[dict] = []
    registry: dict[str, dict] = {}
    revoked: set[str] = set()
    for issue in sorted(issues, key=lambda i: i["number"]):
        if not _trusted(issue, trusted):
            continue
        body = issue.get("body") or ""
        labels = _labels(issue)
        day = (issue.get("createdAt") or "")[:10]
        if (rec := json_block(body, LAWYER_REGISTRY)) is not None:
            rid, route = rec.get("id"), rec.get("route")
            if not isinstance(rid, str) or route not in ROUTES:
                continue
            if "revoked" in labels:
                revoked.add(rid)
                continue
            by = rec.get("by")
            ok = by in ("maintainer", "kep")
            if not ok:
                continue
            entry = {"route": route, "verified": day, "by": by}
            if isinstance(rec.get("holder"), str) and re.fullmatch(r"H-[0-9a-f]{16}", rec["holder"]):
                entry["holder"] = rec["holder"]
            if isinstance(rec.get("name"), str) and rec["name"].strip():
                entry["name"] = rec["name"].strip()
            # the first check stands; a later issue may only add or change the opted-in name
            registry.setdefault(rid, entry)
            if "holder" in entry and "holder" not in registry[rid]:
                registry[rid]["holder"] = entry["holder"]
            if "name" in entry:
                registry[rid]["name"] = entry["name"]
            continue
        if (rec := json_block(body, LAWYER_VERDICT)) is not None:
            if rec.get("verdict") not in VERDICTS or not isinstance(rec.get("finding"), str):
                continue
            if not isinstance(rec.get("reviewer"), str):
                continue
            verdicts.append({
                "issue": issue["number"],
                "url": issue["url"],
                "date": day,
                "finding": rec["finding"],
                "fingerprint": rec.get("fingerprint") if isinstance(rec.get("fingerprint"), str) else None,
                "kind": str(rec.get("kind") or ""),
                "tgt": str(rec.get("tgt") or ""),
                "reviewer": rec["reviewer"],
                "verdict": rec["verdict"],
                "classification": rec.get("classification") if isinstance(rec.get("classification"), str) else None,
                "note": str(rec.get("note") or ""),
                "conflict": bool(rec.get("conflict")),
                "adjudicates": bool(rec.get("adjudicates")),
            })
    for rid in revoked:
        if rid in registry:
            registry[rid]["revoked"] = True
    return verdicts, dict(sorted(registry.items()))


LAWYERS_ABOUT = (
    "Lawyers checked against a public register (docs/REVIEW-LAWYERS.md), by pseudonymous id. "
    "A name is shown only when the lawyer opted in. Written by scripts/collect-reviews.py."
)
VERDICTS_ABOUT = (
    "Lawyers' verdicts on single findings from /za-yuristi (docs/REVIEW-LAWYERS.md), by "
    "pseudonymous reviewer id. Written by scripts/collect-reviews.py from the site's GitHub "
    "issues labelled lawyer-verdict. Only verified lawyers' verdicts count."
)


def lawyer_issues(repo: str) -> list[dict]:
    def run(label: str) -> list[dict]:
        out = subprocess.run(
            ["gh", "issue", "list", "-R", repo, "--state", "all", "--limit", "5000",
             "--label", label, "--json", FIELDS],
            check=True, capture_output=True, text=True,
        ).stdout
        return json.loads(out)

    by_number = {i["number"]: i for label in ("lawyer-verdict", "lawyer-registry") for i in run(label)}
    return [by_number[n] for n in sorted(by_number)]


def write_score(reviews: Path, out: Path) -> None:
    """κ and precision from the stored verdicts (murtvi.lawyers, standard library only)."""
    sys.path.insert(0, str(ROOT / "pipeline" / "src"))
    from murtvi import lawyers  # noqa: PLC0415

    rep = lawyers.report(
        lawyers.load_verdicts(reviews / "lawyer-verdicts.json"),
        lawyers.load_registry(reviews / "lawyers.json"),
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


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
    ap.add_argument("--reviews", type=Path, default=ROOT / "data/reviews",
                    help="where lawyers.json and lawyer-verdicts.json go")
    ap.add_argument("--score", type=Path, default=ROOT / "review/rounds/lawyers/score.json")
    ap.add_argument("--trusted", default=os.environ.get("REVIEW_BOT_LOGIN", ""),
                    help="comma-separated GitHub logins whose lawyer issues count (the site's token)")
    ap.add_argument("--lawyer-issues", type=Path, help="a saved answer for the lawyer issues")
    args = ap.parse_args(argv)

    issues = json.loads(args.issues.read_text(encoding="utf-8")) if args.issues else gh_issues(args.repo)
    answers, opinions = collect(issues)

    args.answers.parent.mkdir(parents=True, exist_ok=True)
    args.answers.write_text("".join(json.dumps(a, ensure_ascii=False) + "\n" for a in answers), encoding="utf-8")
    args.opinions.parent.mkdir(parents=True, exist_ok=True)
    doc = {"about": ABOUT, "findings": dict(sorted(opinions.items()))}
    args.opinions.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(answers)} answers on {len(opinions)} findings from {len(issues)} issues", file=sys.stderr)

    trusted = {x.strip() for x in args.trusted.split(",") if x.strip()}
    if not trusted:
        print("lawyers: no --trusted login (REVIEW_BOT_LOGIN): lawyer issues not collected", file=sys.stderr)
        return 0
    if args.lawyer_issues:
        lissues = json.loads(args.lawyer_issues.read_text(encoding="utf-8"))
    else:
        lissues = lawyer_issues(args.repo)
    verdicts, registry = collect_lawyers(lissues, trusted)
    args.reviews.mkdir(parents=True, exist_ok=True)
    (args.reviews / "lawyers.json").write_text(json.dumps(
        {"about": LAWYERS_ABOUT, "lawyers": registry}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (args.reviews / "lawyer-verdicts.json").write_text(json.dumps(
        {"about": VERDICTS_ABOUT, "verdicts": verdicts}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_score(args.reviews, args.score)
    print(f"lawyers: {len(verdicts)} verdicts, {len(registry)} verified lawyers", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
