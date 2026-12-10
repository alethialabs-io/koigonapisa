# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Reference extractor v0 over normalized unit text.

Recognized:

* explicit paths, with enumerations and ranges: "чл. 12, ал. 3, т. 2",
  "ал. 1 и 3", "чл. 5–8", optionally followed by an act designation
  "от/на/по <act>": a registry name, acronym or inflected title
  ("от Закона за задълженията и договорите", "от ГПК", "от Конституцията");
* self-designations: "от този закон", "на настоящия кодекс", "този правилник",
  "тази наредба" — with a path (kind ``self``) or alone (whole act, ``self``);
* ДР definitions: "по смисъла на § 1, т. 5 от допълнителните разпоредби"
  (kind ``definition``);
* whole-act mentions of registry acts without a path ("по реда на
  Административнопроцесуалния кодекс", kind ``explicit``, empty path).

Relative citations without an act designation are completed from the citing
unit: inside чл. 2, ал. 3, "по ал. 1" → чл. 2, ал. 1 and "т. 4" → чл. 2, ал. 3,
т. 4. Unknown acts (not in the registry) get act slug ``unresolved`` and keep
the name in the label, so nothing is dropped silently.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from murtvi.legal.paths import RANK, format_path, parse_citation, path_slug
from murtvi.model import Interval, Path, Reference, ReferenceKind, UnitRef
from murtvi.refs.registry import Registry

UNRESOLVED = "unresolved"

_KW_START = re.compile(
    r"(?<![\w.])(?:чл\.|член|ал\.|алинея|алинеи|т\.|точка|точки|б\.|буква|букви|§|параграф)",
    re.IGNORECASE,
)
_SELF_RE = re.compile(
    r"(?:този|тази|това|настоящия|настоящият|настоящата|настоящото)\s+"
    r"(?:закон|кодекс|правилник|наредба|наредбата|постановление|устав|акт)\b",
    re.IGNORECASE,
)
_LINK_RE = re.compile(r"\s*,?\s*(?:от|на|по|съгласно|към)\s+")
_PREP_RE = re.compile(
    r"(?:по|съгласно|съобразно|на основание|при условията на|по реда на)\s+$", re.IGNORECASE
)
_DEFINITION_RE = re.compile(r"по\s+смисъла\s+на\s+$", re.IGNORECASE)
#: Act-like names outside the registry: capture up to punctuation.
_UNKNOWN_ACT_RE = re.compile(
    r"(?:(?:Закона|Кодекса|Правилника|Наредбата|Наредба|Регламент|Регламента|Директива|"
    r"Директивата|Договора|Конвенцията|Устава|Постановление)"
    r"(?:\s*\((?:ЕС|ЕО|ЕИО|Евратом)\)\s*(?:№\s*)?\d+/\d+(?:/[А-Я]+)?)?"
    r"(?:\s+(?:№|за|на|относно)[^,;.()]*)?|[А-Я]{2,}[а-я]?[А-Я]+(?![\w-]))"
)


@dataclass(frozen=True)
class RefMatch:
    start: int
    end: int
    quote: str
    kind: ReferenceKind
    act: str  # registry slug, the citing act's slug (self), or UNRESOLVED
    act_text: str | None
    path: Path


def _complete(src: Path, cited: Path) -> Path:
    """Complete a same-act relative citation from the citing unit's path."""
    if not cited or not src:
        return cited
    r = RANK[cited[0].t]
    if r <= 0:
        return cited
    prefix = [s for s in src if 0 <= RANK[s.t] < r]
    if not prefix:
        return cited
    return (*prefix, *cited)


def _act_tail(
    text: str, pos: int, registry: Registry, self_slug: str
) -> tuple[str, str | None, int, bool] | None:
    """Act designation right after a citation: (slug, text, end, is_self)."""
    m = _LINK_RE.match(text, pos)
    if not m:
        return None
    at = m.end()
    if ms := _SELF_RE.match(text, at):
        return self_slug, ms.group(0), ms.end(), True
    if nm := registry.match_at(text, at):
        return nm.slug, nm.text, nm.end, False
    if mu := _UNKNOWN_ACT_RE.match(text, at):
        return UNRESOLVED, mu.group(0).strip(), at + len(mu.group(0).rstrip()), False
    return None


def extract_refs(
    text: str,
    *,
    act: str,
    src: Path,
    registry: Registry,
    exists: Callable[[Path], bool] | None = None,
) -> list[RefMatch]:
    """All references in one unit's normalized text, in order of appearance.

    ``exists`` (optional) tells whether a unit of this act ever existed. It settles
    elliptical continuations: in "мерките по ал. 1, т. 1 и 2 …, мерките по т. 3"
    the bare "т. 3" continues "ал. 1" rather than the citing unit, when only that
    reading names a real unit.
    """
    out: list[RefMatch] = []
    prev_same: Path | None = None
    covered: list[tuple[int, int]] = []
    pos = 0
    while (k := _KW_START.search(text, pos)) is not None:
        cm = parse_citation(text, k.start())
        if cm is None:
            pos = k.end()
            continue
        end = cm.end
        tail = _act_tail(text, end, registry, act)
        target_act, act_text, is_self = act, None, False
        if tail is not None:
            target_act, act_text, end, is_self = tail
        before = text[: k.start()]
        start = k.start()
        if mp := _PREP_RE.search(before):
            start = mp.start()
        definition = bool(_DEFINITION_RE.search(before))
        kind: ReferenceKind
        if definition:
            kind = "definition"
            start = _DEFINITION_RE.search(before).start()  # type: ignore[union-attr]
        elif is_self:
            kind = "self"
        else:
            kind = "explicit"
        same_act = target_act == act
        for t in cm.targets:
            for p in t.expand():
                path = _complete(src, p) if same_act and tail is None else p
                if (
                    exists is not None
                    and same_act
                    and tail is None
                    and prev_same is not None
                    and path != p
                    and not exists(path)
                    and exists(alt := _complete(prev_same, p))
                ):
                    path = alt
                out.append(RefMatch(start, end, text[start:end], kind, target_act, act_text, path))
                if same_act:
                    prev_same = path
        covered.append((start, end))
        pos = end

    def free(a: int, b: int) -> bool:
        return all(b <= x or a >= y for x, y in covered)

    for ms in _SELF_RE.finditer(text):
        if free(ms.start(), ms.end()):
            out.append(RefMatch(ms.start(), ms.end(), ms.group(0), "self", act, ms.group(0), ()))
            covered.append(ms.span())
    for nm in registry.find_all(text):
        if free(nm.start, nm.end) and nm.slug != act:
            out.append(RefMatch(nm.start, nm.end, nm.text, "explicit", nm.slug, nm.text, ()))
            covered.append((nm.start, nm.end))
    out.sort(key=lambda r: (r.start, r.end))
    return out


def unit_ref(act: str, path: Path, *, act_label: str | None = None) -> UnitRef:
    label = format_path(path)
    if act_label:
        label = f"{label} от {act_label}" if label else act_label
    return UnitRef(act=act, path=list(path), label=label, slug=path_slug(path))


def to_references(
    matches: list[RefMatch],
    *,
    act: str,
    src: Path,
    live: Interval,
    registry: Registry,
) -> list[Reference]:
    """RefMatch → schema ``Reference`` (ids ``<src-slug>--r<i>``)."""
    src_ref = unit_ref(act, src)
    base = src_ref.slug or "act"
    refs: list[Reference] = []
    for i, m in enumerate(matches, start=1):
        if m.act == act:
            label = None
        elif m.act == UNRESOLVED:
            label = m.act_text
        else:
            label = registry.get(m.act).short
        refs.append(
            Reference(
                id=f"{base}--r{i}",
                src=src_ref,
                tgt=unit_ref(m.act, m.path, act_label=label),
                kind=m.kind,
                quote=m.quote,
                start=m.start,
                end=m.end,
                live=live,
            )
        )
    return refs


__all__ = ["UNRESOLVED", "RefMatch", "extract_refs", "to_references", "unit_ref"]
