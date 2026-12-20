# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Emit Lean modules from exported acts.

Layout written under ``out`` (a Lake library root, normally ``kernel/Corpus``):

- ``Acts.lean``: the act records
- ``<Act>B<n>.lean``: one *bucket* per run of neighbouring articles of an act: its unit
  records grouped by article, the bucket's own facts (``bucketOk``) and, per unit, its
  timeline over the bucket's group. An unchanged bucket keeps its source, so Lake reuses
  its build (#6).
- ``Facts.lean``: the corpus (the buckets joined), its facts from the buckets' facts, and
  ``asOf``
- ``<Act>.lean``: per act, one ``Reference`` and theorem(s) per finding
- ``<Act>Tl<n>.lean``: per unit, its timeline stated about the whole corpus
- ``<Bucket>R.lean`` (``RefsAbsent.lean``): every reference in scope, in verdict lists by
  cited group, decided over the group alone; ``<Act>Refs<n>.lean`` restates each list
  about the whole corpus (``emit_refs``)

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
from murtvi.export.spent import spent_refs
from murtvi.model import Act, Finding, Proof, Segment

KIND_TO_LEAN: dict[str, str] = {
    "act-repealed": "actRepealed",
    "dangling": "dangling",
    "repealed": "repealed",
    "ks-voided": "voided",
    "pending": "pending",
    "absent": "absent",
    "misdirected": "misdirected",
    "ambiguous": "ambiguous",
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
ZONES = {"dr", "pr", "zr", "pzr", "pdr", "dzr"}


def seg_key(s: Segment) -> sem.SegKey:
    return (s.t, s.n, s.s, s.sup, s.zone or "")


def unit_key(act: str, path: Iterable[Segment]) -> sem.UnitKey:
    return (act, tuple(seg_key(s) for s in path))


def lean_seg(k: sem.SegKey) -> str:
    t, n, s, sup, zone = k
    if t in ("part", "division", "chapter", "section", "annex"):
        # "част четвърта „а“" (ЗДДС, ДВ бр. 96/2019): a part may carry a suffix too; an
        # annex is `.annex n s` (the sole unnumbered "Приложение" is `.annex 0 0`)
        return f".{t} {n} {s}"
    if t == "letter":
        # a подбуква („бб“) is `.letter 2 2`; a plain буква keeps the short form
        return f".letter {n} {s}" if s else f".letter {n}"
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
    #: reference id -> where its verdict on ``asOf`` is proved: ``theorem``, ``index`` in the
    #: theorem's list, ``verdict`` (``ok``, ``inactive``, ``defect:<kind>``), ``module``
    refs: dict[str, dict[str, Any]] = field(default_factory=dict)
    #: reference id -> why nothing judges it: ``outside`` (cited act not in the corpus) or
    #: ``act`` (the act as a whole is cited)
    scope: dict[str, str] = field(default_factory=dict)
    #: verdict-list module -> the local modules whose theorems it restates
    ref_deps: dict[str, set[str]] = field(default_factory=dict)
    #: references the rule judges defective on ``asOf`` that have no finding (the pipeline
    #: keeps them on purpose, e.g. the legislator repealed the citation with its target)
    no_finding: list[str] = field(default_factory=list)


def build_corpus(acts: list[Act]) -> sem.Corpus:
    act_recs: list[sem.ActRec] = []
    recs: list[sem.Rec] = []
    seeded: set[str] = set()
    unknown: set[str] = set()
    partial: set[str] = set()
    for a in acts:
        slug = a.summary.slug
        if a.summary.partial:
            partial.add(slug)
        if any(v.cause.type == "seed" for u in a.units for v in u.versions[:1]):
            seeded.add(slug)
        if any(unknown_text(v) for u in a.units for v in u.versions[:1]):
            unknown.add(slug)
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
            # a second unit under the same number in a numbering clash: a record of its own
            for v in [*u.versions, *(u.parallel or [])]:
                recs.append(
                    sem.Rec(
                        unit_key(slug, u.path),
                        sem.Span(sem.day(v.span.from_), _opt(v.span.to)),
                        v.status,
                        v.lineage if v.lineage is not None else _fallback_lineage(slug, u.slug),
                    )
                )
    return sem.Corpus(
        tuple(act_recs), tuple(recs), frozenset(seeded), frozenset(unknown), frozenset(partial)
    )


def unknown_text(v: Any) -> bool:
    """A unit's first version whose words no source we hold prints: put in by the
    amendments of an act whose earliest text is not available (a "seed" cause, partial,
    no text; a seed's own units are "derived" and have their text)."""
    return bool(v.cause.type == "seed" and v.consolidation == "partial" and not v.text)


def _opt(d: str | None) -> int | None:
    return None if d is None else sem.day(d)


def _fallback_lineage(act: str, unit_slug: str) -> int:
    # Deterministic, stable id when consolidation has not assigned lineages yet.
    return int.from_bytes(hashlib.sha256(f"{act}/{unit_slug}".encode()).digest()[:6], "big")


GROUP_CHUNK = 60
"""Records per generated definition: keeps every term shallow for the elaborator."""
BUCKET_SPAN = 8192
"""Top-level segment codes per bucket: 16 articles (``Seg.code`` = (n·64 + s)·8 + sup)."""
TIMELINES_PER_MODULE = 500
"""Timeline theorems per generated module, so Lake checks them in parallel."""

_ZONE_IDX = {"dr": 0, "pr": 1, "zr": 2, "pzr": 3, "pdr": 4, "dzr": 5}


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
    """Records grouped by ``unitKey``, keys ascending, cut into buckets of neighbouring
    articles of one act (each checked once by the kernel, in its own module)."""

    keys: list[int]
    records: dict[int, list[sem.Rec]]
    buckets: list[tuple[str, list[int]]] = field(default_factory=list)  # (name, keys)

    def __post_init__(self) -> None:
        self._where: dict[int, tuple[int, int]] = {}
        for j, (_, ks) in enumerate(self.buckets):
            for m, k in enumerate(ks):
                self._where[k] = (j, m)

    def member(self, k: int) -> str:
        """Lean proof that group ``k`` is in ``parts``: its bucket is (``in_<bucket>``, proved
        once in Facts), and it is in its bucket (a short indexed lookup)."""
        j, m = self._where[k]
        return f"(mem_join in_{self.buckets[j][0]} (List.mem_of_getElem? (i := {m}) rfl))"

    def restrict(self, lemma: str, k: int) -> str:
        """The restriction lemma for a target with key ``k`` (``check``/``firstBreak``/
        ``timeline``), present group or absent."""
        if k in self.records:
            return f"{lemma}_member parts_ok parts_asc (p := ({k}, g{k})) {self.member(k)} rfl"
        return f"{lemma}_absent parts_ok (by decide +kernel)"


BUCKET_RECORDS = 600
"""A run of articles with more records than this is cut further, between articles, into
buckets of at most about this many records (one module stays small; the cut moves only
when that run changes)."""


def bucket_of(k: int) -> tuple[int, int]:
    """The run of articles of a group key: its act and ``Seg.code // BUCKET_SPAN``."""
    act, code = divmod(k, 1000000000)
    return act, code // BUCKET_SPAN


def group(corpus: sem.Corpus, ids: dict[str, int]) -> Groups:
    recs: dict[int, list[sem.Rec]] = {}
    for v in corpus.records:
        recs.setdefault(unit_key_code(ids, v.unit), []).append(v)
    keys = sorted(recs)
    slug = {i: s for s, i in ids.items()}
    runs: dict[tuple[int, int], list[int]] = {}
    for k in keys:
        runs.setdefault(bucket_of(k), []).append(k)
    buckets: list[tuple[str, list[int]]] = []
    for (act, n), ks in runs.items():  # in key order
        name = f"bk_{pascal(slug.get(act, 'x'))}_{n}"
        if sum(len(recs[k]) for k in ks) <= BUCKET_RECORDS * 4 // 3:
            buckets.append((name, ks))
            continue
        cut: list[list[int]] = [[]]
        size = 0
        for k in ks:  # a group (one article and its lettered siblings' codes) is never cut
            if cut[-1] and size + len(recs[k]) > BUCKET_RECORDS:
                cut.append([])
                size = 0
            cut[-1].append(k)
            size += len(recs[k])
        buckets += [(f"{name}s{i}", c) for i, c in enumerate(cut)]
    return Groups(keys, recs, buckets)


def bucket_module(name: str) -> str:
    """``bk_Zdds_12`` → ``ZddsB12``."""
    _, act, n = name.split("_")
    return f"{act}B{n}"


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

    em.files[out / "Acts.lean"] = "\n".join(
        [
            "-- GENERATED by `murtvi certify`. Do not edit.",
            "import Murtvi",
            f"namespace {lib}",
            "open Murtvi Murtvi.Date",
            "",
            *(f"-- act {i} = {s}" for s, i in ids.items()),
            "",
            "def acts : List ActRecord := [",
            ",\n".join(
                f"    ⟨{ids[a.act]}, {lean_span(a.span)}, .{a.status}⟩" for a in corpus.acts
            ),
            "  ]",
            "",
            f"end {lib}",
            "",
        ]
    )
    local: dict[int, list[str]] = {}  # group key -> per-unit timeline theorems (in its bucket)
    for a in acts:
        emit_timelines(em, a, corpus=corpus, gr=gr, ids=ids, uid=uid, out=out, lib=lib, local=local)
    for name, ks in gr.buckets:
        em.files[out / f"{bucket_module(name)}.lean"] = "\n".join(
            [
                "-- GENERATED by `murtvi certify`. Do not edit.",
                f"import {lib}.Acts",
                f"namespace {lib}",
                "open Murtvi Murtvi.Date",
                "",
                *group_defs(gr, ks, uid),
                f"/-- Groups {ks[0]} … {ks[-1]}, with their own facts. -/",
                f"noncomputable def {name} : Bucket acts :=",
                f"  ⟨[{', '.join(f'({k}, g{k})' for k in ks)}], by decide +kernel⟩",
                "",
                *(t for k in ks for t in local.get(k, [])),
                f"end {lib}",
                "",
            ]
        )
    lines = [
        "-- GENERATED by `murtvi certify`. Do not edit.",
        "import Murtvi",
        f"import {lib}.Acts",
        *(f"import {lib}.{bucket_module(name)}" for name, _ in gr.buckets),
        f"namespace {lib}",
        "open Murtvi Murtvi.Date",
        "set_option maxRecDepth 8192",
        "",
        "/-- Unit records grouped by act and article (`unitKey`), one definition per group, in",
        "buckets of neighbouring articles, so every proof evaluates only the cited unit's own",
        "group (`check_member`, `firstBreak_member`, `timeline_member`). -/",
        "noncomputable def buckets : List (Bucket acts) := [",
        ",\n".join(f"    {name}" for name, _ in gr.buckets),
        "  ]",
        "noncomputable def parts : KParts Nat := Bucket.join buckets",
        *(
            f"theorem in_{name} : {name} ∈ buckets := List.mem_of_getElem? (i := {j}) rfl"
            for j, (name, _) in enumerate(gr.buckets)
        ),
        "noncomputable def corpus : Corpus := Corpus.ofKParts acts parts",
        "",
        "theorem parts_ok : KParts.ok unitKey parts = true := buckets_ok buckets",
        "theorem parts_asc : ascending (parts.map (·.1)) = true :=",
        "  buckets_asc buckets (by decide +kernel)",
        "theorem corpus_wf : corpus.WF := buckets_wf buckets",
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
            if f.kind not in KIND_TO_LEAN:
                # Kinds the kernel does not model yet (cycle, ks-partial, expired-deadline)
                # stay unproved signals. A signal of a modelled kind (a member inside a range
                # that still leads somewhere) is proved like any finding: the kernel checks
                # the member's state; the tier says how much the defect matters.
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
                sem.checkable(
                    corpus,
                    r.tgt.act,
                    sem.Span(sem.day(r.carriedFrom or r.live.from_), _opt(r.live.to)),
                    unit_key(r.tgt.act, r.tgt.path),
                ),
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
    emit_refs(em, acts, corpus=corpus, gr=gr, ids=ids, uid=uid, out=out, lib=lib, as_of=as_of)
    return em


REFS_PER_THEOREM = 60
"""References per verdict list: one list literal stays as shallow as a group chunk."""
REF_THEOREMS_PER_MODULE = 250
"""Restated verdict lists per module of a citing act."""


def verdict_str(v: sem.Verdict) -> str:
    """``ok``, ``inactive``, ``outOfScope`` or ``defect:<kind>``, as in the timelines."""
    return v if isinstance(v, str) else f"defect:{v[1]}"


def emit_refs(
    em: Emitted,
    acts: list[Act],
    *,
    corpus: sem.Corpus,
    gr: Groups,
    ids: dict[str, int],
    uid: Any,
    out: Path,
    lib: str,
    as_of: str,
) -> None:
    """Every reference's verdict on ``asOf``, as verdict lists (``Murtvi.Defects.Refs``).

    The references of one citing act that cite units of one group (``unitKey``) form lists
    of at most ``REFS_PER_THEOREM``. Each list is decided over its group alone, next to the
    group's bucket, in ``<Bucket>R`` (``RefsAbsent`` for keys with no record): that module
    imports only the acts and the bucket, so it rebuilds only when the bucket, the citing
    references or the day change. ``<Act>Refs<n>`` restates each list about the whole
    corpus through ``map_check_member``/``map_check_absent``, which evaluates no record.

    A reference whose cited act is outside the corpus, or that cites an act as a whole, is
    judged by nothing: it gets no theorem and is counted out of scope. References with
    findings are in the lists too, with their defect verdict, proved a second time."""
    d = sem.day(as_of)
    date = lean_date(d)
    where: dict[int, str] = {}  # group key -> its bucket's local module
    for name, ks in gr.buckets:
        for k in ks:
            where[k] = bucket_module(name)
    # (key, citing act id) -> [(reference, its Lean term, verdict)]
    lists: dict[tuple[int, int], list[tuple[str, str, sem.Verdict]]] = {}
    for a in acts:
        slug = a.summary.slug
        found = {f.reference for f in a.findings}
        kept: dict[str, str] = {d.reference: d.rule for d in a.deliberate or []}
        # a finding an AI review found false against ДВ (docs/REVIEW-AI.md): out of the
        # findings, its kernel verdict stays on the reference
        kept |= {f.reference: "ai-rejected" for f in a.rejected or []}
        spent = spent_refs(a.units, a.references, as_of)
        for r in sorted(a.references, key=lambda r: r.id):
            if r.tgt.act not in ids:
                em.scope[r.id] = "outside"
                continue
            if r.id in spent and r.tgt.path:
                em.scope[r.id] = "spent"
                continue
            if not r.tgt.path:
                em.scope[r.id] = "act"
                continue
            sr = sem.Ref(
                r.id,
                unit_key(r.src.act, r.src.path),
                unit_key(r.tgt.act, r.tgt.path),
                r.kind,
                sem.checkable(
                    corpus,
                    r.tgt.act,
                    sem.Span(sem.day(r.carriedFrom or r.live.from_), _opt(r.live.to)),
                    unit_key(r.tgt.act, r.tgt.path),
                ),
                r.intended,
            )
            v = sem.check(corpus, sr, d)
            if isinstance(v, tuple) and r.id not in found:
                if r.id in kept:
                    em.no_finding.append(f"{r.id}: {verdict_str(v)} ({kept[r.id]})")
                else:  # a defect is a finding or a deliberate reference, never dropped
                    em.mismatches.append(f"{r.id}: {verdict_str(v)}, neither found nor kept")
            intended = "none" if r.intended is None else f"some {r.intended}"
            term = (
                f"⟨{uid(sr.src)}, {uid(sr.tgt)}, .{REFKIND[r.kind]}, {lean_span(sr.live)}, "
                f"{intended}⟩"
            )
            k = unit_key_code(ids, sr.tgt)
            lists.setdefault((k, ids[slug]), []).append((r.id, term, v))
    local: dict[str, list[str]] = {}  # local module -> its blocks
    restated: dict[int, list[tuple[list[str], str, list[tuple[str, sem.Verdict]]]]] = {}
    for (k, act), rows in sorted(lists.items()):
        mod = f"{where[k]}R" if k in gr.records else "RefsAbsent"
        corp = f"⟨acts, g{k}⟩" if k in gr.records else "⟨acts, []⟩"
        for c in range(0, len(rows), REFS_PER_THEOREM):
            chunk = rows[c : c + REFS_PER_THEOREM]
            n = f"{k}_{act}_{c // REFS_PER_THEOREM}"
            vs = ", ".join(lean_verdict(v) for _, _, v in chunk)
            local.setdefault(mod, []).append(
                "\n".join(
                    [
                        f"noncomputable def rs{n} : List Reference := [",
                        ",\n".join(f"  {t}" for _, t, _ in chunk),
                        "]",
                        f"theorem rv{n} : rs{n}.map (fun r => check {corp} r {date}) =",
                        f"    [{vs}] := by decide +kernel",
                        "",
                    ]
                )
            )
            if k in gr.records:
                restrict = (
                    f"(map_check_member parts_ok parts_asc (p := ({k}, g{k})) {gr.member(k)} "
                    "(by decide +kernel) asOf)"
                )
            else:
                restrict = "(map_check_absent parts_ok (by decide +kernel) asOf)"
            block = [
                f"theorem v{n} : rs{n}.map (fun r => check corpus r asOf) =",
                f"    [{vs}] :=",
                f"  {restrict}.trans rv{n}",
            ]
            restated.setdefault(act, []).append((block, mod, [(rid, v) for rid, _, v in chunk]))
    for mod, blocks in local.items():
        bucket = "" if mod == "RefsAbsent" else f"import {lib}.{mod[:-1]}"
        em.files[out / f"{mod}.lean"] = "\n".join(
            [
                "-- GENERATED by `murtvi certify`. Do not edit.",
                f"import {lib}.Acts",
                *([bucket] if bucket else []),
                f"namespace {lib}",
                "open Murtvi Murtvi.Date",
                "",
                *blocks,
                f"end {lib}",
                "",
            ]
        )
    slug_of = {i: s for s, i in ids.items()}
    for act, items in sorted(restated.items()):
        base = pascal(slug_of[act])
        for c in range(0, len(items), REF_THEOREMS_PER_MODULE):
            vm = f"{base}Refs{c // REF_THEOREMS_PER_MODULE}"
            part = items[c : c + REF_THEOREMS_PER_MODULE]
            deps = sorted({m for _, m, _ in part})
            em.ref_deps[f"{lib}.{vm}"] = {f"{lib}.{m}" for m in deps}
            body = [
                "-- GENERATED by `murtvi certify`. Do not edit.",
                f"import {lib}.Facts",
                *(f"import {lib}.{m}" for m in deps),
                f"namespace {lib}.{vm}",
                "open Murtvi Murtvi.Date",
                "",
            ]
            for block, _, entries in part:
                body += [*block, ""]
                thm = f"{lib}.{vm}.{block[0].split()[1]}"
                for i, (rid, v) in enumerate(entries):
                    em.refs[rid] = {
                        "theorem": thm,
                        "index": i,
                        "verdict": verdict_str(v),
                        "module": f"{lib}.{vm}",
                    }
            body += [f"end {lib}.{vm}", ""]
            em.files[out / f"{vm}.lean"] = "\n".join(body)


def group_defs(gr: Groups, keys: list[int], uid: Any) -> list[str]:
    out: list[str] = []
    for k in keys:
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
    local: dict[int, list[str]],
) -> None:
    """One theorem per unit: its verdict on every day, as a table (`timeline_at`). The
    table is decided over the unit's group in its bucket (``tl<key>_<i>``, rebuilt only
    when the bucket changes); the published theorem restates it about the whole corpus."""
    slug = a.summary.slug
    mod = pascal(slug)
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
        stmt = f"(probe {uid(key)}) = [{lit}]"
        if k in gr.records:
            tl = f"tl{k}_{len(local.setdefault(k, []))}"
            local[k].append(f"theorem {tl} : timeline ⟨acts, g{k}⟩ {stmt} := by decide +kernel\n")
            proof = f"  ({gr.restrict('timeline', k)}).trans {tl}"
        else:
            proof = f"  ({gr.restrict('timeline', k)}).trans (by decide +kernel)"
        blocks.append([f"theorem t{n} : timeline corpus {stmt} :=", proof])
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
        f.basis = "proved"
