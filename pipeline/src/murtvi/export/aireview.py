# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""AI review of findings against the official ДВ text (docs/REVIEW-AI.md).

Verdicts live in git, ``data/review/ai/<act>.jsonl`` (the citing act), one JSON object per
line::

    {"id": "<finding id>", "fingerprint": "<16 hex>", "verdict": "holds|false|unsettled",
     "reason": "…", "evidence": [{"dv": "ДВ бр. 86/2023", "quote": "…"}],
     "reviewer": "claude", "date": "2026-12-16"}

A later line for the same id supersedes an earlier one. A verdict is *current* when its
fingerprint is the finding's: a hash of the finding's kind, its target, the citing unit's text
on the finding's day and the target unit's versions (or, for a unit that does not exist, its
nearest ancestor's). When the export changes any of them the verdict goes stale and is ignored.

The export (:func:`apply`): a current „holds“ makes a finding that involves an automatic act
„Вероятно“ (never „Потвърдено от юрист“) and records ``review``; a curated finding only gets
``review``. „false“ moves the finding to the act's ``rejected`` list, out of the counts.
„unsettled“ changes nothing.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

from murtvi import config
from murtvi.amend.ai import provenance
from murtvi.model import Act, Finding, Review, Unit

VERDICTS = ("holds", "false", "unsettled")
REVIEWERS = ("claude",)
MAX_QUOTE = 200
FIELDS = {"id", "fingerprint", "verdict", "reason", "evidence", "reviewer", "date"}

#: an automatic finding a review found to hold: what replaces the cap's sentence
AI_HOLDS_BG = (
    "Проверено спрямо текста в „Държавен вестник“ от ИИ, не от юрист: затова е „Вероятно“, "
    "а не „Потвърдено от юрист“."
)
AI_HOLDS_EN = (
    "Checked against the State Gazette text by an AI reviewer, not a lawyer: probable, never "
    "lawyer-confirmed."
)

#: per citing act: finding id -> its verdict lines, oldest first
Verdicts = dict[str, dict[str, list[dict[str, Any]]]]


def review_dir() -> Path:
    env = os.environ.get("MURTVI_AI_REVIEW")
    return Path(env) if env else config.repo_root() / "data" / "review" / "ai"


# --------------------------------------------------------------------------- fingerprint


def _version_at(versions: list[dict[str, Any]], day: str) -> dict[str, Any] | None:
    for v in versions:
        span = v["span"]
        if span["from"] <= day and (span.get("to") is None or day < span["to"]):
            return v
    return None


def _text_key(v: dict[str, Any] | None) -> str:
    if v is None:
        return ""
    if v.get("text") is not None:
        return hashlib.sha256(str(v["text"]).encode("utf-8")).hexdigest()
    return str(v.get("textSha256") or "")


def nearest(units: Mapping[str, Any], slug: str) -> Any | None:
    """The unit at ``slug`` or, when the rebuild has none, its nearest ancestor."""
    parts = slug.split("/")
    while parts:
        u = units.get("/".join(parts))
        if u is not None:
            return u
        parts.pop()
    return None


def fingerprint(
    finding: Mapping[str, Any],
    src_unit: Mapping[str, Any] | None,
    tgt_unit: Mapping[str, Any] | None,
) -> str:
    """What a verdict on ``finding`` rests on, hashed. Units in export form (JSON dicts):
    ``src_unit`` the citing unit, ``tgt_unit`` the target unit or its nearest ancestor."""
    day = str(finding["asOf"])
    citing = _version_at(list(src_unit["versions"]), day) if src_unit else None
    target = (
        [
            [v["span"]["from"], v["span"].get("to"), v["status"], _text_key(v)]
            for v in tgt_unit["versions"]
        ]
        if tgt_unit
        else []
    )
    payload = {
        "kind": finding["kind"],
        "tgt": f"{finding['tgt']['act']}/{finding['tgt']['slug']}",
        "at": tgt_unit["slug"] if tgt_unit else None,
        "citing": _text_key(citing),
        "target": target,
    }
    blob = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def _unit_dict(u: Unit | Mapping[str, Any] | None) -> dict[str, Any] | None:
    if u is None:
        return None
    if isinstance(u, Unit):
        return u.model_dump(mode="json", by_alias=True, exclude_none=True)
    return dict(u)


def finding_fingerprint(
    f: Finding | Mapping[str, Any], units_of: Callable[[str], Mapping[str, Any] | None]
) -> str:
    """:func:`fingerprint` of a finding (model or export dict); ``units_of(act)``: that act's
    units by slug (models or dicts), or None when the act is not in the corpus."""
    fd = (
        f.model_dump(mode="json", by_alias=True, exclude_none=True) if isinstance(f, Finding) else f
    )
    src_units = units_of(fd["src"]["act"]) or {}
    tgt_units = units_of(fd["tgt"]["act"]) or {}
    return fingerprint(
        fd,
        _unit_dict(src_units.get(fd["src"]["slug"])),
        _unit_dict(nearest(tgt_units, fd["tgt"]["slug"])),
    )


# --------------------------------------------------------------------------- the store


def load(root: Path | None = None) -> Verdicts:
    """Every verdict line under ``root`` (default :func:`review_dir`); a line that is not a
    JSON object is skipped here (the validator reports it)."""
    root = root or review_dir()
    out: Verdicts = {}
    if not root.is_dir():
        return out
    for p in sorted(root.glob("*.jsonl")):
        act = p.stem
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                v = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(v, dict) and isinstance(v.get("id"), str):
                out.setdefault(act, {}).setdefault(v["id"], []).append(v)
    return out


def current(lines: Iterable[dict[str, Any]] | None, fp: str) -> dict[str, Any] | None:
    """The latest verdict line whose fingerprint is ``fp``, if the latest line overall has it
    (a newer line on another fingerprint means the finding was re-read since)."""
    last = None
    for v in lines or []:
        last = v
    if last is None or last.get("fingerprint") != fp or last.get("verdict") not in VERDICTS:
        return None
    return last


# --------------------------------------------------------------------------- the export


def apply(
    a: Act,
    verdicts: Verdicts,
    units_of: Callable[[str], Mapping[str, Any] | None],
    automatic: set[str],
) -> int:
    """Apply the current verdicts on ``a``'s findings (module doc). Returns how many findings
    changed (tier, review or list)."""
    mine = verdicts.get(a.summary.slug)
    if not mine:
        return 0
    kept: list[Finding] = []
    rejected = list(a.rejected or [])
    changed = 0
    # a finding renumbered since its verdict (its id ends in the reference's ordinal in the
    # act, which moves when the act cites more: ЗВД ПЗР § 27, т. 4 „--r60“ → „--r126“ once the
    # laws cut from pre-2003 PDFs were built) keeps the verdict whose fingerprint it has; the
    # fingerprint is everything the verdict rests on. Ids still in use keep theirs only
    ids = {f.id for f in a.findings}
    by_fp: dict[str, dict[str, Any]] = {}
    for fid, lines in mine.items():
        if fid not in ids and (v := current(lines, (lines or [{}])[-1].get("fingerprint", ""))):
            by_fp[v["fingerprint"]] = v
    for f in a.findings:
        fp = finding_fingerprint(f, units_of)
        v = current(mine.get(f.id), fp) if f.id in mine else by_fp.get(fp)
        if v is None or v["verdict"] == "unsettled":
            kept.append(f)
            continue
        f.review = Review(by="ai", date=v["date"], verdict=v["verdict"],
                          reason=v.get("reason") or None)  # fmt: skip
        changed += 1
        if v["verdict"] == "false":
            rejected.append(f)
            continue
        # a range member is a signal by design, whatever the reading (build: range)
        # nor one that rests on an AI-applied step (docs/AI-STEPS.md): never lifted
        if (
            {f.src.act, f.tgt.act} & automatic
            and f.tier == "signal"
            and not f.range
            and not provenance.capped(f)
        ):
            f.tier = "probable"
            f.explanation.bg = _swap(f.explanation.bg, "bg")
            f.explanation.en = _swap(f.explanation.en, "en")
        kept.append(f)
    a.findings = kept
    a.rejected = rejected or None
    return changed


_CAP_RE = {
    "bg": re.compile(
        # „проблемът“ as build.py writes it; „находката“ as exports before 12.2026 did
        r"Препратката засяга автоматично сглобен акт, затова (?:проблемът|находката) "
        r"е най-много „За проверка“\."
    ),
    "en": re.compile(
        r"The reference involves an automatically assembled act, so this is at most a signal\."
    ),
}


def _swap(text: str, lang: str) -> str:
    new = AI_HOLDS_BG if lang == "bg" else AI_HOLDS_EN
    if _CAP_RE[lang].search(text):
        return _CAP_RE[lang].sub(new, text)
    return f"{text} {new}".strip()
