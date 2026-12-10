# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Emit Lean modules from exported acts.

Layout written under ``out`` (a Lake library root, normally ``kernel/Corpus``):

- ``Facts.lean``: the corpus (act and unit records) and ``asOf``
- ``<Act>.lean``: per act, one ``Reference`` and theorem(s) per finding

Every theorem is closed by ``decide +kernel``: the decision procedure is evaluated by the
kernel itself (no elaborator ``whnf``, so real corpora of hundreds of records stay within
recursion limits) and adds no axioms beyond Lean's standard three. Through
``check_sound`` and ``firstBreak_spec`` each one is a statement about the declarative
specification, not just about the checker.
"""

from __future__ import annotations

import datetime as dt
import hashlib
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from murtvi.certify import semantics as sem
from murtvi.model import Act, Finding, Proof, Segment

KIND_TO_LEAN: dict[str, str] = {
    "act-repealed": "actRepealed",
    "dangling": "dangling",
    "repealed": "repealed",
    "ks-voided": "voided",
    "pending": "pending",
    "absent": "absent",
    "misdirected": "misdirected",
    "orphan-delegation": "",  # resolved via classify() from the defect kind
}
LEAN_TO_KIND: dict[str, str] = {v: k for k, v in KIND_TO_LEAN.items() if v}
REFKIND = {
    "explicit": "explicit",
    "self": "self",
    "definition": "definition",
    "delegation": "delegation",
    "deadline": "deadline",
}
UNIT_STATUS = {"live": "live", "repealed": "repealed", "voided": "voided", "pending": "pending"}
ZONES = {"dr", "pr", "zr", "pzr", "pdr"}


def seg_key(s: Segment) -> sem.SegKey:
    return (s.t, s.n, s.s, s.sup, s.zone or "")


def unit_key(act: str, path: Iterable[Segment]) -> sem.UnitKey:
    return (act, tuple(seg_key(s) for s in path))


def lean_seg(k: sem.SegKey) -> str:
    t, n, s, sup, zone = k
    if t in ("part", "division"):
        return f".{t} {n}"
    if t in ("chapter", "section"):
        return f".{t} {n} {s}"
    if t == "letter":
        return f".letter {n}"
    if t == "sec":
        if zone not in ZONES:
            raise ValueError(f"§ segment without a valid zone: {k}")
        return f".sec .{zone} {n} {s} {sup}"
    return f".{t} {n} {s} {sup}"


def lean_date(d: int | None) -> str:
    if d is None:
        return "none"
    x = sem.EPOCH + dt.timedelta(days=d)
    return f"(ymd {x.year} {x.month} {x.day})"


def lean_span(sp: sem.Span) -> str:
    stop = "none" if sp.stop is None else f"some {lean_date(sp.stop)}"
    return f"⟨{lean_date(sp.start)}, {stop}⟩"


def pascal(slug: str) -> str:
    return "".join(p.capitalize() for p in slug.replace("_", "-").split("-") if p)


def ident(s: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in s)


@dataclass
class Emitted:
    """What was generated, so findings can be annotated with their proofs."""

    act_ids: dict[str, int]
    files: dict[Path, str] = field(default_factory=dict)
    proofs: dict[str, dict[str, str]] = field(default_factory=dict)  # finding id -> proof
    mismatches: list[str] = field(default_factory=list)


def build_corpus(acts: list[Act]) -> sem.Corpus:
    act_recs: list[sem.ActRec] = []
    recs: list[sem.Rec] = []
    for a in acts:
        slug = a.summary.slug
        root = [u for u in a.units if not u.path]
        if root:
            for v in root[0].versions:
                st: sem.AStatus = {"live": "inForce", "pending": "pending"}.get(
                    v.status, "repealed"
                )  # type: ignore[assignment]
                act_recs.append(
                    sem.ActRec(slug, sem.Span(sem.day(v.span.from_), _opt(v.span.to)), st)
                )
        else:
            start = a.summary.promulgated.date if a.summary.promulgated else "1879-01-01"
            st2: sem.AStatus = "repealed" if a.summary.status == "repealed" else "inForce"
            act_recs.append(sem.ActRec(slug, sem.Span(sem.day(start), None), st2))
        for u in a.units:
            if not u.path:
                continue
            for v in u.versions:
                recs.append(
                    sem.Rec(
                        unit_key(slug, u.path),
                        sem.Span(sem.day(v.span.from_), _opt(v.span.to)),
                        v.status,
                        v.lineage if v.lineage is not None else _fallback_lineage(slug, u.slug),
                    )
                )
    return sem.Corpus(tuple(act_recs), tuple(recs))


def _opt(d: str | None) -> int | None:
    return None if d is None else sem.day(d)


def _fallback_lineage(act: str, unit_slug: str) -> int:
    # Deterministic, stable id when consolidation has not assigned lineages yet.
    return int.from_bytes(hashlib.sha256(f"{act}/{unit_slug}".encode()).digest()[:6], "big")


CHUNK = 200
"""Records per generated definition; keeps every term shallow for the elaborator and kernel."""


def _chunks(corpus: Any, ids: dict[str, int]) -> dict[str, list[list[Any]]]:
    out: dict[str, list[list[Any]]] = {slug: [] for slug in ids}
    for slug in ids:
        recs = [v for v in corpus.records if v.unit[0] == slug]
        out[slug] = [recs[i : i + CHUNK] for i in range(0, len(recs), CHUNK)]
    return out


def chunk_names(corpus: Any, ids: dict[str, int]) -> dict[str, list[str]]:
    return {
        slug: [f"recs_{ids[slug]}_{k}" for k in range(len(cs))]
        for slug, cs in _chunks(corpus, ids).items()
    }


def chunk_defs(corpus: Any, ids: dict[str, int], uid: Any) -> list[str]:
    out: list[str] = []
    for slug, cs in _chunks(corpus, ids).items():
        for k, recs in enumerate(cs):
            out.append(f"def recs_{ids[slug]}_{k} : List Record := [")
            out.append(
                ",\n".join(
                    f"    ⟨{uid(v.unit)}, {lean_span(v.span)}, "
                    f".{UNIT_STATUS[v.status]}, {v.lineage}⟩"
                    for v in recs
                )
            )
            out.append("  ]")
            out.append("")
    return out


def emit(acts: list[Act], as_of: str, out: Path, lib: str = "Corpus") -> Emitted:
    slugs = sorted(a.summary.slug for a in acts)
    ids = {s: i + 1 for i, s in enumerate(slugs)}
    corpus = build_corpus(acts)
    em = Emitted(ids)
    d = sem.day(as_of)

    def uid(k: sem.UnitKey) -> str:
        act = ids.get(k[0], 0)  # 0 = act outside the corpus
        return f"⟨{act}, [{', '.join(lean_seg(s) for s in k[1])}]⟩"

    lines = [
        "-- GENERATED by `murtvi certify`. Do not edit.",
        "import Murtvi",
        f"namespace {lib}",
        "open Murtvi Murtvi.Date",
        "",
        *(f"-- act {i} = {s}" for s, i in ids.items()),
        "",
        "def acts : List ActRecord := [",
        ",\n".join(f"    ⟨{ids[a.act]}, {lean_span(a.span)}, .{a.status}⟩" for a in corpus.acts),
        "  ]",
        "",
        "/-- Unit records grouped by act: each finding's proof evaluates only its cited act",
        "(`check_parts`, `firstBreak_parts`). Records are split into chunks so that no",
        "single term nests thousands of list cells deep. -/",
        *chunk_defs(corpus, ids, uid),
        "def parts : Parts := [",
        ",\n".join(
            f"    ({ids[slug]}, {' ++ '.join(names) if names else '[]'})"
            for slug, names in chunk_names(corpus, ids).items()
        ),
        "  ]",
        "",
        "def corpus : Corpus := Corpus.ofParts acts parts",
        "",
        "theorem parts_ok : PartsOk parts := partsOk_of_partsOkB (by decide +kernel)",
        "theorem corpus_wf : corpus.WF := wf_of_wfB (by decide +kernel)",
        "",
        f"/-- The day the findings are stated for: {as_of}. -/",
        f"def asOf : Nat := {lean_date(d)}",
        "",
        f"end {lib}",
        "",
    ]
    em.files[out / "Facts.lean"] = "\n".join(lines)

    for a in acts:
        mod = pascal(a.summary.slug)
        refs = {r.id: r for r in a.references}
        body = [
            "-- GENERATED by `murtvi certify`. Do not edit.",
            f"import {lib}.Facts",
            f"namespace {lib}.{mod}",
            "open Murtvi Murtvi.Date",
            "",
        ]
        for f in a.findings:
            if f.tier == "signal" or f.kind not in KIND_TO_LEAN:
                # Signals are heuristics by definition (METHODOLOGY §4); kinds the kernel
                # does not model yet (cycle, ks-partial, expired-deadline) stay signals.
                if f.tier != "signal":
                    em.mismatches.append(f"{f.id}: kind {f.kind} is not kernel-modelled")
                continue
            r = refs.get(f.reference)
            if r is None:
                em.mismatches.append(f"{f.id}: reference {f.reference} not found")
                continue
            sr = sem.Ref(
                r.id,
                unit_key(r.src.act, r.src.path),
                unit_key(r.tgt.act, r.tgt.path),
                r.kind,
                sem.Span(sem.day(r.live.from_), _opt(r.live.to)),
                r.intended,
            )
            verdict = sem.check(corpus, sr, sem.day(f.asOf))
            if not isinstance(verdict, tuple):
                em.mismatches.append(f"{f.id}: data implies '{verdict}', finding says {f.kind}")
                continue
            lk = verdict[1]
            expected = LEAN_TO_KIND[lk]
            if f.kind not in (expected, "orphan-delegation") or (
                f.kind == "orphan-delegation" and r.kind != "delegation"
            ):
                em.mismatches.append(f"{f.id}: data implies {expected}, finding says {f.kind}")
                continue
            n = ident(f.id)
            intended = "none" if r.intended is None else f"some {r.intended}"
            day_expr = lean_date(sem.day(f.asOf))
            thm = f"f_{n}"
            stmt = f"check corpus r_{n} {day_expr} = .defect .{lk}"
            block = [
                f"/-- {f.src.label} → {f.tgt.label} -/",
                f"def r_{n} : Reference :=",
                f"  ⟨{uid(sr.src)}, {uid(sr.tgt)}, .{REFKIND[r.kind]}, "
                f"{lean_span(sr.live)}, {intended}⟩",
                f"theorem {thm} : {stmt} :=",
                f"  (check_parts parts_ok r_{n} {day_expr}).trans (by decide +kernel)",
            ]
            theorems = [f"{lib}.{mod}.{thm}"]
            if r.kind == "delegation":
                block.append(
                    f"theorem {thm}_orphan : classify r_{n} .{lk} = .orphanDelegation .{lk} := "
                    "by decide +kernel"
                )
                theorems.append(f"{lib}.{mod}.{thm}_orphan")
            fb = sem.first_break(corpus, sr)
            if fb is not None:
                block.append(
                    f"theorem {thm}_blame : firstBreak corpus r_{n} = some {lean_date(fb)} :=\n"
                    f"  (firstBreak_parts parts_ok r_{n}).trans (by decide +kernel)"
                )
                theorems.append(f"{lib}.{mod}.{thm}_blame")
                stmt += f"\nfirstBreak corpus r_{n} = some {lean_date(fb)}"
            body += [*block, ""]
            em.proofs[f.id] = {
                "module": f"{lib}.{mod}",
                "theorem": f"{lib}.{mod}.{thm}",
                "theorems": " ".join(theorems),
                "statement": stmt,
                "source": "\n".join(block),
                "brokenSince": ""
                if fb is None
                else (sem.EPOCH + dt.timedelta(days=fb)).isoformat(),
            }
        body += [f"end {lib}.{mod}", ""]
        em.files[out / f"{mod}.lean"] = "\n".join(body)
    return em


def write(em: Emitted) -> None:
    for p, text in em.files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


def annotate(
    findings: list[Finding],
    em: Emitted,
    lean_version: str,
    checked: str,
    axioms: dict[str, list[str]],
) -> None:
    """Attach kernel-proof metadata to findings that were certified."""
    for f in findings:
        p = em.proofs.get(f.id)
        if p is None:
            continue
        f.proof = Proof(
            module=p["module"],
            theorem=p["theorem"],
            statement=p["statement"],
            source=p["source"],
            axioms=axioms.get(p["theorem"], []),
            checked=checked,
            leanVersion=lean_version,
        )
