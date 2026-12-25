# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Find the ДВ materials that amend an act, from official sources only.

Input: the act's history note as printed in ДВ by its latest amending act,
"(обн., ДВ, бр. 105 от 2005 г.; изм., бр. 30, 33 и 34 от 2006 г., …)". It lists
every issue that changed the act, but not *which* material in the issue.

Join path, per issue (all official, all cache-first):

1. parliament.bg adopted-laws lists (``fn-acts`` per assembly) → the laws
   published in that issue (``L_Act_dv_iss``/``L_Act_dv_year``);
2. ``/act/{id}`` of a candidate → its adopted text (does it amend our act?) and
   ``L_Act_dv_ID`` (= ДВ ``idObj``). Ratifications are skipped, laws titled for
   our act are tried first, and the search stops at the first law that names our
   act followed by "(обн.";
3. ДВ issue TOC (``materiali.faces?idObj``) → the material with the same title → ``idMat``.

When parliament.bg lists no law of the issue (before 2010), the issue is found in the ДВ
issue search (``broeveList.faces``) and its laws are read from the ДВ.

An issue can carry two laws that both amend the act; only the first is found.
Issues of acts not adopted by parliament (decrees of the Council of Ministers,
which amend правилници) have no parliament.bg entry and are reported unresolved.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from murtvi.parse.normalize import normalize_inline
from murtvi.sources import dv, parliament
from murtvi.sources.fetcher import Fetcher

#: "бр. 48 и 70 от 2004 г., 77, 83 и 103 от 2005 г." (ДВ бр. 85/2026, note of ЗВО): the "бр."
#: of a year's group may be left out after the year before
_ISSUES_RE = re.compile(r"(?:бр\.\s*|(?<=г\.,\s))((?:\d+\s*(?:,|и)\s*)*\d+)\s+от\s+(\d{4})\s*г")


@dataclass(frozen=True)
class NoteIssue:
    number: int
    year: int
    #: "ks" when the note attributes the issue to a Constitutional Court ruling.
    kind: str = "amend"


def parse_history_note(note: str) -> list[NoteIssue]:
    """Every ДВ issue in an "(обн., ДВ, бр. …; изм., бр. …)" note, in order.
    The first is the promulgation."""
    out: list[NoteIssue] = []
    for m in _ISSUES_RE.finditer(note):
        before = note[max(0, m.start() - 80) : m.start()]
        ks = "Конституционния съд" in before.split(";")[-1]
        for n in re.split(r"\s*(?:,|и)\s*", m.group(1)):
            out.append(NoteIssue(int(n), int(m.group(2)), "ks" if ks else "amend"))
    return out


def acronym(title: str) -> str:
    """ "Закон за изменение и допълнение на Закона за кредитните институции" → "ЗИД на ЗКИ"."""
    t = normalize_inline(title)
    m = re.match(
        r"^Закон\s+за\s+(?:изменение\s+и\s+допълнение|изменение|допълнение)\s+на\s+(.*)$", t
    )
    prefix = ""
    if m:
        prefix, t = "ЗИД на ", m.group(1)
    small = {"за", "на", "и", "в", "във", "с", "със", "от", "по", "при", "към", "до", "или"}
    letters = [w[0].upper() for w in re.findall(r"[А-Яа-я]+", t) if w.lower() not in small]
    return prefix + "".join(letters)


def _norm_title(s: str) -> str:
    return " ".join(normalize_inline(s).lower().replace("законо ", "закон ").split())


@dataclass
class Located:
    issue: NoteIssue
    parliament: int | None = None
    title: str | None = None
    id_obj: int | None = None
    id_mat: int | None = None
    tried: list[int] = field(default_factory=list)
    tried_titles: list[str] = field(default_factory=list)
    note: str | None = None

    def recipe(self) -> dict[str, Any]:
        return {
            "idMat": self.id_mat,
            "idObj": self.id_obj,
            "parliament": self.parliament,
            "short": acronym(self.title or ""),
            "act": self.title,
        }


def parliament_index(fetcher: Fetcher, assemblies: list[int]) -> dict[tuple[int, int], list[Any]]:
    by: dict[tuple[int, int], list[Any]] = {}
    for a in assemblies:
        _, acts = parliament.fetch_acts(fetcher, a)
        for x in acts:
            if x.dv_number and x.dv_year:
                by.setdefault((x.dv_number, x.dv_year), []).append(x)
    return by


def names_act(body: str, genitive: str) -> bool:
    text = " ".join(re.sub(r"<[^>]+>", " ", body).split())
    text = normalize_inline(text)
    return re.search(re.escape(genitive) + r"\s*\(\s*(?:обн|ДВ)", text) is not None


def _is_law_title(title: str) -> bool:
    """A law or a code of the Народно събрание, not a ratification: "Закон за …",
    "Административнопроцесуален кодекс" (ДВ бр. 30/2006 amends ЗППЦК by the АПК)."""
    if re.match(r"^Закон\s+за\s+(?:ратифициране|денонсиране)", title):
        return False
    return title.startswith("Закон ") or re.search(r"\bкодекс\b", title, re.IGNORECASE) is not None


def locate(
    fetcher: Fetcher,
    issue: NoteIssue,
    index: dict[tuple[int, int], list[Any]],
    *,
    genitive: str,
    max_candidates: int = 6,
) -> Located:
    loc = Located(issue)
    cands = [
        x
        for x in index.get((issue.number, issue.year), [])
        if not re.match(r"^\s*Закон\s+за\s+(?:ратифициране|денонсиране)", x.title)
    ]
    cands.sort(key=lambda x: genitive.lower() not in _norm_title(x.title))
    if not cands:
        # parliament.bg lists no law before 2010 (бр. 37/2004, ЗППЦК): find the issue in
        # the ДВ issue search and read its laws
        found = dv.find_issue(fetcher, issue.number, issue.year) if issue.year >= 2003 else None
        if found is not None:
            return _scan_issue(fetcher, loc, found[0], genitive, max_materials=40)
        loc.note = "no law of this issue on parliament.bg"
        return loc
    any_obj: int | None = None
    for x in cands[:max_candidates]:
        loc.tried.append(x.id)
        loc.tried_titles.append(_norm_title(x.title))
        _, d = parliament.fetch_act(fetcher, x.id)
        any_obj = any_obj or d.dv_id
        own = genitive.lower() in _norm_title(x.title)
        if own or names_act(d.final_body or "", genitive):
            loc.parliament, loc.title, loc.id_obj = x.id, normalize_inline(x.title), d.dv_id
            break
    else:
        # parliament.bg lists are incomplete for some issues (бр. 30/2026 lists one of six
        # laws): read the issue's other laws from ДВ itself.
        if any_obj is not None:
            return _scan_issue(fetcher, loc, any_obj, genitive, max_materials=4)
        loc.note = f"none of {len(loc.tried)} laws of the issue names the act"
        return loc
    if loc.id_obj is None:
        loc.note = "parliament.bg has no L_Act_dv_ID"
        return loc
    _, toc = dv.fetch_issue_all(fetcher, loc.id_obj)
    want = _norm_title(loc.title or "")
    hit = next((m for m in toc.materials if _norm_title(m.title)[:80] == want[:80]), None)
    if hit is None:
        # the promulgated title can differ from the bill's ("ЗИД" adopted as "Закон за
        # изменение на …"); for the act's own amending law, match on its name
        hit = next(
            (
                m
                for m in toc.materials
                if genitive.lower() in _norm_title(m.title) and genitive.lower() in want
            ),
            None,
        )
    if hit is None:
        loc.note = "title not found in the ДВ table of contents"
        return loc
    loc.id_mat, loc.title = hit.id_mat, hit.title
    # The TOC header is unreliable; the material page carries the real issue number.
    _, mat = dv.fetch_material(fetcher, hit.id_mat)
    if (mat.issue_number, int((mat.issue_date or "0")[:4])) != (issue.number, issue.year):
        loc.note = f"idMat={loc.id_mat} is in бр. {mat.issue_number}, not бр. {issue.number}"
        loc.id_mat = None
    return loc


def locate_all(
    fetcher: Fetcher,
    issue: NoteIssue,
    index: dict[tuple[int, int], list[Any]],
    *,
    genitive: str,
) -> list[Located]:
    """Every law of the issue that amends the act (#120): the one :func:`locate` finds,
    then every other law of the Народно събрание in the issue's ДВ table of contents whose
    text names the act ("В Закона за … (обн., …)"). ДВ бр. 60/2012 amends ЗДвП in the ЗИД на
    ЗДвП and in the ЗИД на Закона за горите (§ 83 on ПЗР § 12а)."""
    first = locate(fetcher, issue, index, genitive=genitive)
    if first.id_obj is None:
        return [first]
    out = [first] if first.id_mat is not None else []
    _, toc = dv.fetch_issue_all(fetcher, first.id_obj)
    for m in toc.materials:
        if m.id_mat == first.id_mat or not m.issuer.startswith("Народно събрание"):
            continue
        if not _is_law_title(m.title):
            continue
        _, mat = dv.fetch_material(fetcher, m.id_mat)
        if (mat.issue_number, int((mat.issue_date or "0")[:4])) != (issue.number, issue.year):
            continue
        own = genitive.lower() in _norm_title(m.title)
        if own or names_act("\n".join(mat.lines), genitive):
            out.append(Located(issue, title=m.title, id_obj=first.id_obj, id_mat=m.id_mat,
                               note="another law of the same issue"))  # fmt: skip
    return out or [first]


def _scan_issue(
    fetcher: Fetcher, loc: Located, id_obj: int, genitive: str, *, max_materials: int
) -> Located:
    _, toc = dv.fetch_issue_all(fetcher, id_obj)
    tried = set(loc.tried_titles)
    laws = [
        m
        for m in toc.materials
        if m.issuer.startswith("Народно събрание")
        and _is_law_title(m.title)
        and _norm_title(m.title) not in tried
    ]
    for m in laws[:max_materials]:
        _, mat = dv.fetch_material(fetcher, m.id_mat)
        if names_act("\n".join(mat.lines), genitive):
            loc.id_obj, loc.id_mat, loc.title = id_obj, m.id_mat, m.title
            loc.note = "found by reading the ДВ issue (not on parliament.bg for this issue)"
            return loc
    loc.note = (
        f"none of {len(loc.tried)} parliament.bg laws or {len(laws[:max_materials])} "
        "ДВ laws names the act"
    )
    return loc


__all__ = [
    "Located",
    "NoteIssue",
    "acronym",
    "locate",
    "locate_all",
    "names_act",
    "parse_history_note",
]
