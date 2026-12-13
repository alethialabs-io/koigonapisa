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
    if t in ("part", "division", "chapter", "section"):
        # "част четвърта „а“" (ЗДДС, ДВ бр. 96/2019): a part may carry a suffix too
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
    timelines: dict[str, list[dict[str, Any]]] = field(default_factory=dict)  # act -> rows


def build_corpus(acts: list[Act]) -> sem.Corpus:
    act_recs: list[sem.ActRec] = []
    recs: list[sem.Rec] = []
    seeded: set[str] = set()
    for a in acts:
        slug = a.summary.slug
        if any(v.cause.type == "seed" for u in a.units for v in u.versions[:1]):
            seeded.add(slug)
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
    return sem.Corpus(tuple(act_recs), tuple(recs), frozenset(seeded))


def _opt(d: str | None) -> int | None:
    return None if d is None else sem.day(d)


def _fallback_lineage(act: str, unit_slug: str) -> int:
    # Deterministic, stable id when consolidation has not assigned lineages yet.
    return int.from_bytes(hashlib.sha256(f"{act}/{unit_slug}".encode()).digest()[:6], "big")


GROUP_CHUNK = 60
"""Records per generated definition: keeps every term shallow for the elaborator."""
PARTS_CHUNK = 100
"""Groups per chunk of the group index."""
TIMELINES_PER_MODULE = 500
"""Timeline theorems per generated module, so Lake checks them in parallel."""

_ZONE_IDX = {"dr": 0, "pr": 1, "zr": 2, "pzr": 3, "pdr": 4}


def seg_code(k: sem.SegKey) -> int:
    """Mirror of ``Seg.code`` in Keyed.lean."""
    t, n, s, sup, zone = k
    if t == "art":
        return (n * 64 + s) * 8 + sup
    if t == "sec":
        return 50000000 + ((_ZONE_IDX[zone] * 100000 + n) * 64 + s) * 8 + sup
    return 0


def unit_key_code(ids: dict[str, int], k: sem.UnitKey) -> int:
    """Mirror of ``unitKey`` in Keyed.lean: act and top-level article or §, as one number."""
    return ids.get(k[0], 0) * 1000000000 + (seg_code(k[1][0]) if k[1] else 0)


@dataclass
class Groups:
    """Records grouped by ``unitKey``, keys ascending (checked once by the kernel)."""

    keys: list[int]
    records: dict[int, list[sem.Rec]]

    def member(self, k: int) -> str:
        """Lean proof that group ``k`` is in ``parts``: two short indexed lookups."""
        i = self.keys.index(k)
        c, m = divmod(i, PARTS_CHUNK)
        return (
            f"(List.mem_flatten.mpr ⟨p_{c}, List.mem_of_getElem? (i := {c}) rfl, "
            f"List.mem_of_getElem? (i := {m}) rfl⟩)"
        )

    def restrict(self, lemma: str, k: int) -> str:
        """The restriction lemma for a target with key ``k`` (``check``/``firstBreak``/
        ``timeline``), present group or absent."""
        if k in self.records:
            return f"{lemma}_member parts_ok parts_asc (p := ({k}, g{k})) {self.member(k)} rfl"
        return f"{lemma}_absent parts_ok (by decide +kernel)"


def group(corpus: sem.Corpus, ids: dict[str, int]) -> Groups:
    recs: dict[int, list[sem.Rec]] = {}
    for v in corpus.records:
        recs.setdefault(unit_key_code(ids, v.unit), []).append(v)
    return Groups(sorted(recs), recs)


def emit(acts: list[Act], as_of: str, out: Path, lib: str = "Corpus") -> Emitted:
    slugs = sorted(a.summary.slug for a in acts)
    ids = {s: i + 1 for i, s in enumerate(slugs)}
    corpus = build_corpus(acts)
    gr = group(corpus, ids)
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
        "set_option maxRecDepth 8192",
        "",
        *(f"-- act {i} = {s}" for s, i in ids.items()),
        "",
        "def acts : List ActRecord := [",
        ",\n".join(f"    ⟨{ids[a.act]}, {lean_span(a.span)}, .{a.status}⟩" for a in corpus.acts),
        "  ]",
        "",
        "/-- Unit records grouped by act and article (`unitKey`), one definition per group, so",
        "every proof evaluates only the cited unit's own group (`check_member`,",
        "`firstBreak_member`, `timeline_member`). -/",
        *group_defs(gr, uid),
        "noncomputable def corpus : Corpus := Corpus.ofKParts acts parts",
        "",
        "theorem parts_ok : KParts.ok unitKey parts = true := by decide +kernel",
        "theorem parts_asc : ascending (parts.map (·.1)) = true := by decide +kernel",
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
                sem.checkable(corpus, r.tgt.act, sem.Span(sem.day(r.live.from_), _opt(r.live.to))),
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
                f"  ({gr.restrict('check', unit_key_code(ids, sr.tgt))} {day_expr}).trans "
                "(by decide +kernel)",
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
                    f"  ({gr.restrict('firstBreak', unit_key_code(ids, sr.tgt))}).trans "
                    "(by decide +kernel)"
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
        emit_timelines(em, a, corpus=corpus, gr=gr, ids=ids, uid=uid, out=out, lib=lib, mod=mod)
    return em


def group_defs(gr: Groups, uid: Any) -> list[str]:
    out: list[str] = []
    for k in gr.keys:
        rs = gr.records[k]
        names = []
        for j in range(0, len(rs), GROUP_CHUNK):
            names.append(f"g{k}_{j // GROUP_CHUNK}")
            out += [
                f"noncomputable def {names[-1]} : List Record := [",
                ",\n".join(
                    f"  ⟨{uid(v.unit)}, {lean_span(v.span)}, .{UNIT_STATUS[v.status]}, {v.lineage}⟩"
                    for v in rs[j : j + GROUP_CHUNK]
                ),
                "]",
            ]
        out += [f"noncomputable def g{k} : List Record := {' ++ '.join(names)}", ""]
    chunks = []
    for c in range(0, len(gr.keys), PARTS_CHUNK):
        chunks.append(f"p_{c // PARTS_CHUNK}")
        entries = ", ".join(f"({k}, g{k})" for k in gr.keys[c : c + PARTS_CHUNK])
        out += [f"noncomputable def {chunks[-1]} : KParts Nat := [{entries}]", ""]
    out += [
        f"noncomputable def chunks : List (KParts Nat) := [{', '.join(chunks)}]",
        "noncomputable def parts : KParts Nat := chunks.flatten",
        "",
    ]
    return out


def lean_verdict(v: sem.Verdict) -> str:
    return f".{v}" if isinstance(v, str) else f"(.defect .{v[1]})"


def emit_timelines(
    em: Emitted,
    a: Act,
    *,
    corpus: sem.Corpus,
    gr: Groups,
    ids: dict[str, int],
    uid: Any,
    out: Path,
    lib: str,
    mod: str,
) -> None:
    """One theorem per unit: its verdict on every day, as a table (`timeline_at`)."""
    slug = a.summary.slug
    rows: list[dict[str, Any]] = []
    blocks: list[list[str]] = []
    for u in a.units:
        if not u.path:
            continue
        key = unit_key(slug, u.path)
        k = unit_key_code(ids, key)
        sub = sem.Corpus(corpus.acts, tuple(gr.records.get(k, ())))  # = check_member
        probe = sem.Ref("probe", key, key, "explicit", sem.Span(0, None), None)
        table = [(b, sem.check(sub, probe, b)) for b in [0, *sem.breakpoints(sub, probe)]]
        n = len(rows)
        lit = ", ".join(f"({b}, {lean_verdict(v)})" for b, v in table)
        blocks.append(
            [
                f"theorem t{n} : timeline corpus (probe {uid(key)}) = [{lit}] :=",
                f"  ({gr.restrict('timeline', k)}).trans (by decide +kernel)",
            ]
        )
        rows.append({"unit": u.slug, "table": table})
    for c in range(0, len(blocks), TIMELINES_PER_MODULE):
        tm = f"{mod}Tl{c // TIMELINES_PER_MODULE}"
        body = [
            "-- GENERATED by `murtvi certify`. Do not edit.",
            f"import {lib}.Facts",
            f"namespace {lib}.{tm}",
            "open Murtvi",
            "",
        ]
        for n in range(c, min(c + TIMELINES_PER_MODULE, len(blocks))):
            body += [*blocks[n], ""]
            rows[n]["theorem"] = f"{lib}.{tm}.t{n}"
        body += [f"end {lib}.{tm}", ""]
        em.files[out / f"{tm}.lean"] = "\n".join(body)
    em.timelines[slug] = rows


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
        new = Proof(
            module=p["module"],
            theorem=p["theorem"],
            statement=p["statement"],
            source=p["source"],
            axioms=axioms.get(p["theorem"], []),
            checked=checked,
            leanVersion=lean_version,
        )
        # The same proof checked again keeps the day it was first checked, so a re-run
        # does not rewrite every act's file (and a diff shows only what changed).
        old = f.proof
        if old is not None and old.model_copy(update={"checked": checked}) == new:
            new = old
        f.proof = new
