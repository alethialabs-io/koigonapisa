# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Short names of the laws in force, as official texts write them (docs/SCALE.md).

A law's common short form (ЗМИП, ЗСч, ЗЗДет) is not in its title. Official texts give it
right after the name: „Закона за мерките срещу изпирането на пари (ЗМИП)“, or
„…, наричан по-нататък „ЗСч““. Every ДВ material the bulk crawl read (laws and decisions of
the Constitutional Court) is searched for such a pair. A short form counts when its capitals
spell the title's words in order (so a form defined for another act next to it is not
taken); of several, the one most materials give wins. A law no material abbreviates keeps
the initials of its title (``census.acronym``), and the result says so.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from murtvi.bulk.census import InForce
from murtvi.bulk.scan import _name_before, name_key
from murtvi.sources import dv
from murtvi.store import Manifest, RawStore

#: „(ЗМИП)“, „(наричан по-нататък „ЗСч“)“, „, наричан по-нататък „ГПК““
_ABBR_RE = re.compile(
    r"\s*(?:\(\s*|,\s*)(?:наричан[аоие]?\s+(?:по-нататък|нататък|по-долу)\s+)?"
    r"(?P<q>„)?(?P<a>[А-Я][А-Яа-я]{1,11})(?(q)“)\s*\)?"
)
_WORD_RE = re.compile(r"[А-Яа-я]+")

MIN_SOURCES = 1


def fits(abbr: str, title: str) -> bool:
    """The abbreviation's capitals are the initials of the title's words, in order, the
    first one first (ЗСч ← „Закон за счетоводството“, ДОПК ← „Данъчно-осигурителен
    процесуален кодекс“)."""
    initials = [w[0].upper() for w in _WORD_RE.findall(title)]
    caps = [c for c in abbr if c.isupper()]
    if len(caps) < 2 or not initials or caps[0] != initials[0]:
        return False
    i = 0
    for c in caps:
        while i < len(initials) and initials[i] != c:
            i += 1
        if i == len(initials):
            return False
        i += 1
    return True


@dataclass
class Found:
    count: Counter[str] = field(default_factory=Counter)
    sources: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))


def pairs(lines: Iterable[str]) -> Iterator[tuple[str, str]]:
    """(name, abbreviation) for every act name a line follows with a short form."""
    for ln in lines:
        for m in re.finditer(r"\(|,\s*наричан", ln):
            got = _ABBR_RE.match(ln, m.start())
            if not got or (m.group(0) == "(" and not got.group(0).rstrip().endswith(")")):
                continue
            before = _name_before(ln, m.start())
            if before is not None:
                yield before[1], got.group("a")


def mine(materials: Iterable[tuple[str, list[str]]], acts: list[InForce]) -> dict[str, Found]:
    """Per census id, the short forms official texts give it, and in which materials."""
    by_key: dict[str, list[InForce]] = defaultdict(list)
    for a in acts:
        for nm in {a.title, *a.names}:
            if a not in by_key[name_key(nm)]:
                by_key[name_key(nm)].append(a)
    out: dict[str, Found] = defaultdict(Found)
    for source, lines in materials:
        for name, abbr in pairs(lines):
            cands = by_key.get(name_key(name), [])
            if len(cands) != 1 or not fits(abbr, cands[0].title):
                continue
            f = out[cands[0].id]
            if source not in f.sources[abbr]:
                f.count[abbr] += 1
                f.sources[abbr].add(source)
    return out


def choose(acts: list[InForce], found: dict[str, Found]) -> dict[str, dict[str, object]]:
    """Each act's short name: the form most materials give (at least ``MIN_SOURCES``),
    unless another act of the list has the same one more often; else its initials."""
    best: dict[str, tuple[str, int]] = {}
    for a in acts:
        f = found.get(a.id)
        if f is None:
            continue
        top = [(n, ab) for ab, n in f.count.items() if n >= MIN_SOURCES]
        if top:
            n, ab = max(top)
            best[a.id] = (ab, n)
    owner: dict[str, tuple[int, str]] = {}
    for aid, (ab, n) in best.items():
        if ab not in owner or n > owner[ab][0]:
            owner[ab] = (n, aid)
    out: dict[str, dict[str, object]] = {}
    for a in acts:
        got = best.get(a.id)
        if got and owner[got[0]][1] == a.id:
            ab, n = got
            srcs = sorted(found[a.id].sources[ab])
            out[a.id] = {"short": ab, "from": "ДВ", "materials": n, "examples": srcs[:3]}
        else:
            out[a.id] = {"short": a.short, "from": "initials"}
    return out


def stored_materials(data: Path, skip: set[str] | None = None) -> Iterator[tuple[str, list[str]]]:
    """Every ДВ material page in a raw store, as (idMat, lines); ``skip``: idMats not read (the
    правилници's materials of the regs index: ППЗМСИП, ДВ бр. 3/2019, writes „ЗМФТ“ and would
    rename a law already published under its own short name)."""
    store = RawStore(data / "raw")
    seen: set[str] = set()
    for e in Manifest(data / "manifests" / "dv.jsonl").entries():
        m = re.search(r"[?&]idMat=(\d+)", e.url)
        if not m or m.group(1) in seen or not store.has(e.sha256):
            continue
        if skip is not None and m.group(1) in skip:
            continue
        seen.add(m.group(1))
        try:
            mat = dv.parse_material(dv.decode_html(store.get(e.sha256), e.content_type))
        except Exception:  # a page that does not parse gives no names
            continue
        yield m.group(1), mat.lines


__all__ = ["choose", "fits", "mine", "pairs", "stored_materials"]
