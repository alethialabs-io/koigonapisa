# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: AGPL-3.0-only

"""ДВ watcher (#35, #80): what did the latest issue of the Държавен вестник do to the corpus?

Reads the ДВ RSS (the materials of the latest issue). For every material of the
issue it asks: does its title name an act of the corpus (its own amending law), or,
for a law of the Народно събрание, does its text amend one through its transitional
provisions („В <Закона за …> (обн., ДВ …)“)? Each hit is an amendment the
consolidation recipe does not have yet: the report lists them with idObj and idMat,
so the recipe entry is one copy away. Polite: one RSS request, one table of contents
per new issue, at most ``max_materials`` material pages per issue, all cached.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from murtvi.bulk.issues import Issue
from murtvi.parse.normalize import normalize_inline
from murtvi.sources import dv
from murtvi.sources.discover import acronym, names_act
from murtvi.sources.fetcher import Fetcher


@dataclass(frozen=True)
class Tracked:
    slug: str
    short: str
    #: The act as amending acts name it („Закона за движението по пътищата“).
    genitive: str


@dataclass
class Hit:
    slug: str
    id_obj: int
    id_mat: int | None
    issuer: str
    title: str
    #: "title": the material is the act's own amending law; "text": it amends the act
    #: in its transitional provisions.
    how: str


@dataclass
class IssueReport:
    id_obj: int
    pub_date: str | None
    materials: int
    hits: list[Hit] = field(default_factory=list)
    #: Laws whose text was not read (over the per-issue budget, or not yet published by ДВ):
    #: may still amend an act, so they alert like a hit.
    unread: list[str] = field(default_factory=list)


def _norm(s: str) -> str:
    return normalize_inline(s).lower()


#: a law named as the object of another act's name: „… на Правилника за прилагане на Закона
#: за …“ amends the правилник, not the law
_OF_ANOTHER_ACT = re.compile(r"\bза\s+прилагане\s+на\s*$")


def title_hits(title: str, acts: list[Tracked]) -> list[Tracked]:
    """Acts a material's title names: „Закон за изменение … на Закона за движението по пътищата“.

    A name inside another act's name is not that act: „Правилник за изменение и допълнение на
    Правилника за прилагане на Закона за данък върху добавената стойност“ (ДВ of 23.12.2026, idObj=12799,
    idMat=248680) amends ППЗДДС, not ЗДДС, whether or not the правилник is tracked."""
    t = _norm(title)
    spans: list[tuple[int, int, Tracked]] = []
    for a in acts:
        g = _norm(a.genitive)
        if not g:
            continue
        for m in re.finditer(re.escape(g), t):
            spans.append((m.start(), m.end(), a))
    out: list[Tracked] = []
    for s, e, a in spans:
        if a in out:
            continue
        inside = any(
            (s2 <= s and e <= e2) and (e2 - s2) > (e - s) for s2, e2, _ in spans
        )
        if inside or _OF_ANOTHER_ACT.search(t[:s]):
            continue
        out.append(a)
    return [a for a in acts if a in out]


_LAW = re.compile(r"^(?:Закон|Кодекс)\b")
#: the issuers whose materials can change a law: the Народно събрание and the Constitutional
#: Court
_AMENDS = ("Народно събрание", "Конституционен съд")
_AMENDING_TITLE = re.compile(r"\b(?:изменени[ея]|допълнени[ея]|отмяна|отменяне)\b", re.I)
_TREATY = re.compile(r"^Закон\s+за\s+(?:ратифициране|денонсиране)")


def new_issues(items: list[dv.RssItem], known: set[int]) -> dict[int, list[dv.RssItem]]:
    """The RSS items grouped by issue (idObj), issues already in the corpus left out."""
    by: dict[int, list[dv.RssItem]] = {}
    for it in items:
        if it.id_obj is not None and it.id_obj not in known:
            by.setdefault(it.id_obj, []).append(it)
    return by


def to_scan(
    items: list[dv.RssItem], listed: list[Issue], known: set[int]
) -> list[tuple[int, str | None]]:
    """(idObj, date) of every issue to read, oldest first: the issues of the ДВ issue list
    since the window's first day and the RSS's, less those a recipe already uses. The RSS
    shows the latest issue only, so a day without a run (or two issues in one day) would
    lose one; the list does not (бр. 113/2026 of 16.12.2026 was off the RSS by 18.12.2026)."""
    out: dict[int, str | None] = {i.id_obj: i.date for i in listed if i.id_obj not in known}
    for id_obj, its in new_issues(items, known).items():
        out.setdefault(id_obj, its[0].pub_date)
    return sorted(out.items(), key=lambda x: (x[1] or "", x[0]))


def alerts(reports: list[IssueReport]) -> bool:
    """Whether a person must look: an amendment of a curated act, or a law not read (its
    text not yet published, or over the per-issue budget) that may be one."""
    return any(r.hits or r.unread for r in reports)


def scan_issue(
    fetcher: Fetcher,
    id_obj: int,
    pub_date: str | None,
    acts: list[Tracked],
    *,
    max_materials: int = 8,
) -> IssueReport:
    _, toc = dv.fetch_issue_all(fetcher, id_obj)
    rep = IssueReport(id_obj, pub_date, len(toc.materials))
    read = 0
    for m in toc.materials:
        # a law, a КС act, or an act whose title amends (a правилник's is amended by the body
        # that issued it): a decree „за приемане на Наредба … съгласно изискванията на Закона за
        # счетоводството“ (ПМС № 355/2026, ДВ бр. 115/2026) names the act and amends nothing
        amends = m.issuer.startswith(_AMENDS) or _AMENDING_TITLE.search(m.title)
        named = title_hits(m.title, acts) if amends else []
        for a in named:
            rep.hits.append(Hit(a.slug, id_obj, m.id_mat, m.issuer, m.title, "title"))
        is_law = (
            m.issuer.startswith("Народно събрание")
            and _LAW.match(m.title)
            and not _TREATY.match(m.title)
        )
        if not is_law or len(named) == len(acts):
            continue
        if read >= max_materials:
            rep.unread.append(m.title)
            continue
        read += 1
        try:
            _, mat = dv.fetch_law_text(fetcher, m.id_mat)
        except dv.TextNotPublishedError:
            # read again on the next run (fetch_law_text refetches an empty stored page)
            rep.unread.append(f"{m.title} (idMat={m.id_mat}: text not yet published)")
            continue
        body = "\n".join(mat.lines)
        for a in acts:
            if a not in named and names_act(body, a.genitive):
                rep.hits.append(Hit(a.slug, id_obj, m.id_mat, m.issuer, m.title, "text"))
    return rep


def known_issues(recipes: dict[str, Any]) -> set[int]:
    """Every idObj the consolidation recipes already use."""
    out: set[int] = set()

    def walk(x: Any) -> None:
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "idObj" and isinstance(v, int):
                    out.add(v)
                else:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(recipes)
    return out


def report_json(reports: list[IssueReport]) -> list[dict[str, Any]]:
    return [asdict(r) for r in reports]


def report_markdown(reports: list[IssueReport]) -> str:
    if not reports:
        return "No new ДВ issue since the last run."
    out: list[str] = []
    for r in reports:
        out.append(
            f"## ДВ idObj={r.id_obj} ({r.pub_date or 'date unknown'}): {r.materials} materials"
        )
        out.append(f"https://dv.parliament.bg/DVWeb/materiali.faces?idObj={r.id_obj}")
        if not r.hits:
            out.append("No material amends an act of the corpus.")
        for h in r.hits:
            how = (
                "its own amending law"
                if h.how == "title"
                else "amended in the transitional provisions"
            )
            out.append(f"- **{h.slug}**: {h.title} ({how}); idMat={h.id_mat}")
        for t in r.unread:
            out.append(f"- not read: {t}")
        out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------
# Applying hits: the watcher's amendments go into the recipes, for review in a pull request
# ---------------------------------------------------------------------------------------------


def _yaml_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def apply_hits(
    recipes_text: str, reports: list[dict[str, Any]], *, today: str
) -> tuple[str, list[str]]:
    """Append every hit of ``reports`` (the JSON of :func:`report_json`) to the amendments of
    its act in ``consolidation.yaml`` (as text, so comments and layout stay). A material
    already in the recipe, or one without an idMat, is skipped. Returns the new text and
    the slugs that changed.

    The entry is marked as added by the watcher: a person checks it (and the recipe's
    ``complete`` evidence) before the pull request is merged."""
    lines = recipes_text.split("\n")
    changed: list[str] = []
    for rep in reports:
        for h in rep.get("hits") or []:
            slug, id_mat = h["slug"], h.get("id_mat")
            start = next((i for i, x in enumerate(lines) if x == f"  {slug}:"), None)
            if id_mat is None or start is None:
                continue
            # One law can amend several acts: look for it in this act's recipe only.
            stop = next(
                (i for i in range(start + 1, len(lines)) if re.match(r"^  \S", lines[i])),
                len(lines),
            )
            if any(re.search(rf"\bidMat: {id_mat}\b", x) for x in lines[start:stop]):
                continue
            am = next(
                (i for i in range(start + 1, len(lines)) if lines[i] == "    amendments:"), None
            )
            if am is None:
                continue
            end = am + 1  # first line after the amendments list
            while end < len(lines) and (lines[end].startswith("      ") or not lines[end].strip()):
                end += 1
            while lines[end - 1].strip() == "":
                end -= 1
            when = rep.get("pub_date") or "date unknown"
            entry = [
                f"      # ДВ idObj {h['id_obj']} ({when}): added by the ДВ watcher on {today};"
                " check before merging",
                f"      - {{idMat: {id_mat}, idObj: {h['id_obj']}, parliament: null,"
                f" short: {_yaml_str(acronym(h['title']))}, act: {_yaml_str(h['title'])}}}",
            ]
            lines[end:end] = entry
            if slug not in changed:
                changed.append(slug)
    return "\n".join(lines), changed
