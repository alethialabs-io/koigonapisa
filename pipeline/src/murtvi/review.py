# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Human review rounds (review/README.md): the blind sample, and the statistics of a round.

``sample`` draws items from an export: findings stratified by defect kind, plus references that
are judged in order (to measure what we miss). ``score`` computes per-kind precision with Wilson
95% intervals, the false-negative rate, Cohen's κ between the first two reviewers, and which kinds
meet the Доказано bar (docs/METHODOLOGY.md §4).
"""

from __future__ import annotations

import json
import math
import random
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

Z95 = 1.959963984540054
PROVEN_PRECISION = 0.98
PROVEN_LOWER = 0.95
VERDICTS = ("confirm", "dispute", "unclear")


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """Wilson score interval for k successes in n trials; (0, 1) when n is 0."""
    if n == 0:
        return 0.0, 1.0
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def cohen_kappa(pairs: Iterable[tuple[str, str]]) -> float | None:
    """Cohen's κ over paired labels; None when undefined (no pairs, or chance agreement is 1)."""
    pairs = list(pairs)
    n = len(pairs)
    if n == 0:
        return None
    observed = sum(a == b for a, b in pairs) / n
    left = Counter(a for a, _ in pairs)
    right = Counter(b for _, b in pairs)
    expected = sum(left[c] * right[c] for c in left.keys() | right.keys()) / (n * n)
    if expected == 1:
        return None
    return (observed - expected) / (1 - expected)


def items_for_precision(rate: float, half_width: float = 0.05, z: float = Z95) -> int:
    """Smallest n whose Wilson half-width at ``rate`` is at most ``half_width``."""
    for n in range(1, 10_000):
        lo, hi = wilson(round(rate * n), n, z)
        if (hi - lo) / 2 <= half_width:
            return n
    return 10_000


@dataclass(frozen=True)
class Item:
    id: str  # "f:{finding id}" or "r:{reference id}"
    act: str
    kind: str  # defect kind, or "in-order"
    provision: str  # citing provision slug, to keep one reviewer off two items of it
    as_of: str


def _live_on(span: Mapping[str, Any] | None, day: str) -> bool:
    if not span:
        return False
    return str(span.get("from", "")) <= day and (not span.get("to") or day < str(span["to"]))


def candidates(
    acts: Sequence[Mapping[str, Any]], as_of: str | None = None
) -> tuple[list[Item], list[Item]]:
    """(findings, references judged in order) of an export's acts, on ``as_of`` (the export's
    day; by default the day its findings were judged on)."""
    if as_of is None:
        as_of = next((str(a["findings"][0]["asOf"]) for a in acts if a["findings"]), "")
    corpus = {str(a["summary"]["slug"]) for a in acts}
    findings: list[Item] = []
    in_order: list[Item] = []
    for a in acts:
        slug = str(a["summary"]["slug"])
        flagged = {str(f["reference"]) for f in a["findings"]}
        for f in a["findings"]:
            src = f["src"]["slug"] if isinstance(f.get("src"), dict) else ""
            findings.append(
                Item(f"f:{f['id']}", slug, str(f["kind"]), f"{slug}/{src}", str(f["asOf"]))
            )
        # every act on the same day: an act with no findings still has one
        day = as_of
        for r in a["references"]:
            if r["kind"] != "explicit" or r["id"] in flagged or r["tgt"].get("act") not in corpus:
                continue
            if day and not _live_on(r.get("live"), day):
                continue
            in_order.append(
                Item(f"r:{r['id']}", slug, "in-order", f"{slug}/{r['src']['slug']}", day)
            )
    return findings, in_order


def sample(
    acts: Sequence[Mapping[str, Any]],
    *,
    size: int = 400,
    in_order: int = 100,
    seed: int = 0,
    as_of: str | None = None,
) -> list[Item]:
    """The round's items, deterministic for a given export and seed.

    At least ``in_order`` references without a finding, then the rest of ``size`` split over
    the defect kinds: smallest kinds first, each taking at most an even share of what is left, so
    a small kind is reviewed in full and its unused share goes to the larger ones. Budget no kind
    can use goes to more in-order references, so the round has ``size`` items when the export
    allows it.
    """
    rng = random.Random(seed)
    found, clean = candidates(acts, as_of)
    by_kind: dict[str, list[Item]] = defaultdict(list)
    for it in found:
        by_kind[it.kind].append(it)
    clean_order = sorted(clean, key=lambda x: x.id)
    rng.shuffle(clean_order)
    n_clean = min(in_order, len(clean_order))
    budget = max(0, size - n_clean)
    picked: list[Item] = []
    kinds = sorted(by_kind, key=lambda k: (len(by_kind[k]), k))
    for i, kind in enumerate(kinds):
        pool = sorted(by_kind[kind], key=lambda x: x.id)
        take = min(len(pool), budget // (len(kinds) - i))
        chosen = pool if take == len(pool) else rng.sample(pool, take)
        picked.extend(sorted(chosen, key=lambda x: x.id))
        budget -= len(chosen)
    n_clean = min(len(clean_order), n_clean + budget)
    return picked + sorted(clean_order[:n_clean], key=lambda x: x.id)


def load_acts(export_dir: Path) -> list[dict[str, Any]]:
    return [json.loads(p.read_text()) for p in sorted((export_dir / "acts").glob("*.json"))]


def export_day(export_dir: Path) -> str | None:
    """The day an export judges on (index.json ``asOf``)."""
    index = export_dir / "index.json"
    return str(json.loads(index.read_text())["asOf"]) if index.exists() else None


@dataclass(frozen=True)
class Answer:
    item: str
    reviewer: str
    verdict: str  # confirm | dispute | unclear
    role: str = "first"  # first | second | adjudicator
    conflict: bool = False


def final_verdicts(answers: Iterable[Answer]) -> dict[str, str]:
    """Adjudicated verdict per item: agreement of the first two stands, else the adjudicator's;
    an item left undecided is "unclear". Answers with a declared conflict are ignored."""
    by_item: dict[str, list[Answer]] = defaultdict(list)
    for a in answers:
        if not a.conflict:
            by_item[a.item].append(a)
    out: dict[str, str] = {}
    for item, ans in by_item.items():
        adj = [a for a in ans if a.role == "adjudicator"]
        pair = [a for a in ans if a.role != "adjudicator"][:2]
        if adj:
            out[item] = adj[-1].verdict
        elif len(pair) == 2 and pair[0].verdict == pair[1].verdict:
            out[item] = pair[0].verdict
        else:
            out[item] = "unclear"
    return out


def score(items: Sequence[Item], answers: Sequence[Answer]) -> dict[str, Any]:
    """Statistics of a round (review/README.md §6)."""
    final = final_verdicts(answers)
    kind_of = {it.id: it.kind for it in items}
    per: dict[str, Counter[str]] = defaultdict(Counter)
    for item, v in final.items():
        if item in kind_of:
            per[kind_of[item]][v] += 1
    kinds: dict[str, Any] = {}
    for kind, c in sorted(per.items()):
        if kind == "in-order":
            continue
        n = c["confirm"] + c["dispute"]
        lo, hi = wilson(c["confirm"], n)
        precision = c["confirm"] / n if n else None
        proven = precision is not None and precision >= PROVEN_PRECISION and lo >= PROVEN_LOWER
        kinds[kind] = {
            "confirm": c["confirm"], "dispute": c["dispute"], "unclear": c["unclear"],
            "precision": precision, "wilson": [lo, hi],
            "proven": proven,
        }  # fmt: skip
    clean = per.get("in-order", Counter())
    # on an in-order item, "confirm" means the reviewer agrees it is in order; "dispute" is a miss
    m = clean["confirm"] + clean["dispute"]
    first_two: dict[str, list[str]] = defaultdict(list)
    for a in answers:
        if not a.conflict and a.role != "adjudicator" and len(first_two[a.item]) < 2:
            first_two[a.item].append(a.verdict)
    pairs = [(v[0], v[1]) for v in first_two.values() if len(v) == 2]
    kappa_by_kind = {
        kind: cohen_kappa(
            (v[0], v[1]) for i, v in first_two.items() if len(v) == 2 and kind_of.get(i) == kind
        )
        for kind in sorted({kind_of[i] for i in first_two if i in kind_of})
    }
    return {
        "kinds": kinds,
        "missed": {
            "dispute": clean["dispute"],
            "of": m,
            "wilson": list(wilson(clean["dispute"], m)),
        },
        "agreement": {
            "pairs": len(pairs),
            "raw": (sum(a == b for a, b in pairs) / len(pairs)) if pairs else None,
            "kappa": cohen_kappa(pairs),
            "kappaByKind": kappa_by_kind,
        },
    }
