# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""References in a spent amending § (decision of 20.12.2026, docs/SCALE.md "Decisions").

A § of an act's supplementary provisions (ДР, ПР, ЗР, ПЗР, ПДР, ДЗР) that only amends
another act („§ 3. В Закона за … (обн., ДВ, …) се правят следните изменения: 1. В чл. 5 …“)
has done its work once it is in force: its words are instructions to another act, and the
units they name are that act's as it stood then. Its references are kept in the export, but
nothing judges them: no finding, no kernel verdict, counted apart (``Coverage.spent``), as
references outside the corpus are. A § that also governs something (a deadline, a
transitional regime, the entry into force of other provisions) does not open so and stays
checked; so does an amending § not yet in force.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from murtvi.legal.paths import path_slug
from murtvi.model import Reference, Unit, Version

#: „В Закона за … (обн., ДВ, бр. …)“, „В Кодекса …“, „В преходните и заключителните разпоредби
#: на Закона за … (ДВ, бр. …)“: the § opens on another act and its history note
_AMENDS_OTHER_RE = re.compile(
    # „В82 от преходните и заключителните разпоредби на Закона за …“ (ЗИСС ПЗР § 6, a scan:
    # „В § 2“): the sign read as a digit and run into the preposition
    r"^В(?:ъв)?(?:\s+|(?=\d))(?:[^„“()]{0,120}?\s)?"
    # „В чл. 9, ал. 2 от Валутния закон (ДВ, бр. 83 от 1999 г.) думите …“ (ЗЗКИ ПЗР § 15)
    r"(?:Закона|Кодекса|Указа|Правилника|Наредбата|Устава|[А-Я][а-я]+ия\s+(?:закон|кодекс))\s?"
    # „(о0н., ДВ, бр. 58 от 1998 г. …)“ (ЗРА ПЗР § 10, ЗСН ПЗР § 7, scans): „обн.“ misread
    r"[^()]{0,400}?\(\s*(?:о[б0]н\.|ДВ\b)"
)
#: and goes on as an instruction („… се правят следните изменения:“, „… в чл. 5 думите …
#: се заменят …“)
_CHANGE_RE = re.compile(
    r"\)\s*(?:.{0,300}?\s)?се\s+(?:правят\s+следни\w*|изменя|изменят|създава|създават|отменя|"
    r"отменят|заличава|заличават|заменя|заменят|добавя|добавят|поставя|поставят)\b"
)
#: words that govern something rather than amend: such a § stays checked
_GOVERNS_RE = re.compile(
    r"\bвлиза(?:т)?\s+в\s+сила\b|\bв\s+срок\b|\bсрокът\b|\bдо\s+\d{1,2}\s+\w+\s+\d{4}"
)


def _at(u: Unit, day: str) -> Version | None:
    for v in u.versions:
        if v.span.from_ <= day and (v.span.to is None or day < v.span.to):
            return v
    return None


def amends_only(text: str) -> bool:
    """The § text opens on another act with its note and goes on as an amendment of it."""
    t = " ".join(text.split())
    m = _AMENDS_OTHER_RE.match(t)
    if m is None or _CHANGE_RE.search(t, m.start()) is None:
        return False
    # the lead-in alone (up to its first quote) must not govern anything itself
    lead = t.split("„", 1)[0]
    return _GOVERNS_RE.search(lead) is None


#: „§ 3. Думите „Селскостопанска академия“ се заменят с „Национален център за аграрни
#: науки“:“ (ЗНЦАН ПЗР, ДВ бр. 113/1999): a change of words whose points name the acts
_WORDS_LEAD_RE = re.compile(
    r"^(?:[Нн]авсякъде\s+)?(?:[Дд]умите|[Дд]умата)\s+„[^“]+“.*\sсе\s+(?:заменят|заменя|заличават|"
    r"заличава)\b[^:]*:$"
)
#: „1. в чл. 9, ал. 3, т. 6, … от Закона за висшето образование (обн., ДВ, бр. 112 от 1995 г.;
#: …);“: a point that names an act with its history note
_NAMES_ACT_RE = re.compile(
    r"(?:Закона|Кодекса|Указа|Правилника|Наредбата|Устава)\s[^()]{3,300}?\(\s*(?:обн\.|ДВ\b)"
)


def spent_secs(units: Iterable[Unit], as_of: str) -> set[str]:
    """The slugs of the act's supplementary §§ that only amend another act and are in force
    on ``as_of``."""
    us = list(units)
    out: set[str] = set()
    for u in us:
        if len(u.path) != 1 or u.path[0].t != "sec" or u.path[0].zone is None:
            continue
        v = _at(u, as_of)
        if v is None or v.status != "live" or not v.text:
            continue
        text = " ".join(v.text.split())
        if amends_only(text):
            out.add(u.slug)
            continue
        if _WORDS_LEAD_RE.match(text) and _GOVERNS_RE.search(text) is None:
            kids = [k for k in us if len(k.path) == 2 and k.parent == u.slug]
            texts = [(w.text or "") for k in kids if (w := _at(k, as_of)) is not None]
            if texts and all(_NAMES_ACT_RE.search(t) for t in texts):
                out.add(u.slug)
    return out


def spent_refs(units: list[Unit], refs: Iterable[Reference], as_of: str) -> set[str]:
    """The ids of the references made in a spent amending § and in force with it on
    ``as_of``."""
    secs = spent_secs(units, as_of)
    if not secs:
        return set()
    by = {u.slug: u for u in units}
    out: set[str] = set()
    for r in refs:
        if not r.src.path or path_slug(r.src.path[:1]) not in secs:
            continue
        v = _at(by[r.src.slug], as_of) if r.src.slug in by else None
        if v is not None and v.status == "live":
            out.add(r.id)
    return out


__all__ = ["amends_only", "spent_refs", "spent_secs"]
