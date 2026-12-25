# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Подзаконови нормативни актове in Държавен вестник: their census (docs/research-regulations.md).

The law index (:mod:`murtvi.bulk.scan`) reads only the Народно събрание. Every other issuer's
materials are listed in the same issue contents (``materiali.faces``), with their issuer and
title, and the bulk crawl stores those pages. This module reads them in three steps:

1. **Titles** (:func:`classify`, no fetching). Each material of the Council of Ministers, a
   ministry or another body is a *base* (it adopts or issues an act: „Постановление № 73 от
   5 април 2016 г. за приемане на Правилник за …“, „Наредба № 5 от 12 май 2005 г. за …“), an
   *amendment* („… за изменение и допълнение на Наредба № 5 от 2005 г. за …“, „… на
   Правилника за …, приет с Постановление № 73 на Министерския съвет от 2016 г.“), a *repeal*
   („Наредба за отменяне на …“), or neither (budget transfers, individual decrees). An act is
   keyed by the decree that adopted it (``pms``), by its number and year (``num``), or by its
   subject (``subj``); an amendment names its act the same way.
2. **Texts** (:func:`read_material`). A base or repeal material is read for what the titles
   cannot say: the acts a decree adopts („Приема Правилник за …“, also under the title „за
   приемане на нормативни актове“), every act it repeals with its ДВ note („Отменя се Наредба
   № 3 от 2004 г. … (обн., ДВ, бр. 18 от 2004 г.; …)“) and its legal basis („на основание чл.
   10 от Закона за …“).
3. **Census** (:func:`census`). An act is in force when no repeal names it, by title or by
   text, and no later act of the same issuer, kind and subject replaced it.

As for laws, an act promulgated before 2003 is seen only when an amendment or a repeal since
then names it: the count is a lower bound for those.
"""

from __future__ import annotations

import json
import re
import time
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from murtvi.bulk.issues import Issue
from murtvi.parse.normalize import normalize_inline
from murtvi.sources import dv
from murtvi.sources.discover import acronym
from murtvi.sources.fetcher import Fetcher

_MONTHS = "януари|февруари|март|април|май|юни|юли|август|септември|октомври|ноември|декември"
_DATE = rf"(?:\d{{1,2}}(?:\.\d{{1,2}}\.|\s+(?:{_MONTHS})\s+)(?:\S+\s+)?)?"

#: kind of act by the words that open its name (the first that matches wins)
KINDS: list[tuple[str, re.Pattern[str]]] = [
    ("правилник за прилагане", re.compile(r"Правилник(?:а|ът)?\s+за\s+прилагане", re.I)),
    (
        "устройствен правилник",
        re.compile(
            r"Устройствени?(?:я|ят)?\s+правилник|Правилник(?:а|ът)?\s+за\s+(?:устройството|"
            r"организацията|структурата|дейността)",
            re.I,
        ),
    ),
    ("правилник", re.compile(r"Правилник(?:а|ът)?\b", re.I)),
    ("тарифа", re.compile(r"Тарифа(?:та)?\b", re.I)),
    ("наредба", re.compile(r"Наредб(?:а|ата|и|ите)\b", re.I)),
    ("инструкция", re.compile(r"Инструкци(?:я|ята|и)\b", re.I)),
    (
        "правила и други",
        re.compile(
            r"(?:Правила|Методика|Условия\s+и\s+ред|Процедура|Списък|Изисквания|Норми|"
            r"Номенклатура|Класификатор)(?:та|те|а)?\b",
            re.I,
        ),
    ),
]

#: issuers whose materials are not подзаконови нормативни актове
_NOT_REGS = (
    "Народно събрание",
    "Президент",
    "Конституционен съд",
    "Върховен",
    "Централна избирателна",
)
_AMEND = (
    r"за\s+(?:изменение\s+и\s+допълнение|изменения\s+и\s+допълнения|изменение|допълнение|"
    r"изменения)\s+(?:на\s+)?"
)
_REPEAL = r"за\s+(?:отменяне|отмяна)\s+(?:на\s+)?"
_PMS_TITLE = re.compile(rf"^Постановление\s+№\s*(\d+)\s+от\s+{_DATE}(\d{{4}})\s*г\.?\s*(.*)$", re.S)
_PMS_REF = re.compile(
    rf"Постановление\s+№\s*(\d+)\s+(?:на\s+Министерския\s+съвет\s+)?от\s+{_DATE}(\d{{4}})"
)
_ADOPTED_BY = re.compile(
    rf"(?:приет[аио]?|утвърден[аио]?|издаден[аио]?|одобрен[аио]?)\s+с\s+(?:Постановление|ПМС)\s+"
    rf"№\s*(\d+)\s+(?:на\s+Министерския\s+съвет\s+)?от\s+{_DATE}(\d{{4}})"
)
_NUMBERED = re.compile(rf"№\s*([^\s,]+?)\s+(?:на\s+[^,]{{0,80}}?\s+)?от\s+{_DATE}(\d{{4}})\s*г?")
#: one-off decrees: money, budgets, transfers (not normative)
_BUDGET = re.compile(
    r"^за\s+(?:одобряване|предоставяне|осигуряване|разрешаване|извършване|възстановяване|"
    r"отпускане|увеличаване|намаляване|разходване|финансиране|одобряване\s+на\s+промени)\b.*"
    r"(?:средств|разход|бюджет|трансфер|кредит)"
    r"|бюджет\w*\s+(?:на|за)\s+\d{4}|\bза\s+\d{4}\s*г\.$",
    re.S,
)


def kind_of(name: str) -> str | None:
    for kind, rx in KINDS:
        if rx.match(name):
            return kind
    return None


def issuer_group(issuer: str) -> str:
    if issuer.startswith("Министерски съвет"):
        return "Министерски съвет"
    if issuer.startswith(("Министерств", "Министър")):
        return "министерства"
    return "други органи"


def subject(name: str) -> str:
    """The act's subject, lowercased, „Наредба № 5 от 2005 г. за
    условията и реда …, приета с …“ → „условията и реда …“ (its first 12 words)."""
    s = re.sub(r"[„“\"”]", "", name.lower())
    s = re.sub(_ADOPTED_BY.pattern.lower(), "", s)
    s = re.sub(r",?\s*(?:приет[аио]?|утвърден[аио]?|издаден[аио]?)\s+с\s+.*$", "", s, flags=re.S)
    s = re.sub(r"\s*\(.*$", "", s, flags=re.S)
    m = re.search(r"\bза\s+(.*)", s, re.S)
    s = m.group(1) if m else s
    return " ".join(s.strip(" .,").split()[:12])


def act_key(group: str, kind: str, name: str) -> tuple[str, ...]:
    """How an act is named in titles: by its adopting decree, its number and year, or its
    subject."""
    if m := _ADOPTED_BY.search(name):
        return ("pms", m.group(1), m.group(2))
    if kind != "постановление" and (m := _NUMBERED.search(name.split(" за ", maxsplit=1)[0] + " ")):
        return ("num", m.group(1).rstrip("."), m.group(2), " ".join(subject(name).split()[:3]))
    if kind == "постановление" and (m := _PMS_REF.search(name)):
        return ("pms", m.group(1), m.group(2))
    return ("subj", group, kind, subject(name))


@dataclass(frozen=True)
class RegTitle:
    op: str  # base | amend | repeal | omnibus | other | budget
    kind: str | None
    group: str
    key: tuple[str, ...] | None
    subject: str | None = None


def classify(issuer: str, title: str) -> RegTitle | None:
    """What a material of the contents is, by its issuer and title; ``None``: not a
    подзаконов акт (a law, a decree of the President, a court decision, a treaty …)."""
    t = normalize_inline(title)
    if issuer.startswith("Върховен административен съд"):
        # its final rulings on a regulation (АПК чл. 194), read for what they annul
        return RegTitle("vas", None, "ВАС", None) if re.match(r"Решение\s+№", t) else None
    if issuer.startswith(_NOT_REGS):
        return None
    g = issuer_group(issuer)
    if re.match(r"Поправк[аи]\b", t):
        # „Поправка в Постановление № 30 на Министерския съвет от 2019 г. … (ДВ, бр. 17 от
        # 2019 г.)“: read with the materials of that issue
        return RegTitle("correction", None, g, None, subject(t))
    if m := _PMS_TITLE.match(t):
        n, y, rest = m.groups()
        own = ("pms", n, y)
        if mm := re.match(r"за\s+приемане\s+на\s+(.*)", rest, re.S):
            k = kind_of(mm.group(1))
            if k:
                return RegTitle("base", k, g, own, subject(mm.group(1)))
            if re.match(r"нормативни\s+актове", mm.group(1)):
                return RegTitle("omnibus", None, g, own)
        if mm := re.match(_AMEND + r"(.*)", rest, re.S):
            tgt = mm.group(1)
            if re.match(r"(?:и\s+)?(?:отменяне\s+на\s+)?нормативни\s+актове", tgt):
                return RegTitle("omnibus", None, g, own)
            if tgt.startswith("Постановление"):
                return RegTitle("amend", "постановление", g, act_key(g, "постановление", tgt))
            k = kind_of(tgt)
            return RegTitle("amend", k, g, act_key(g, k, tgt) if k else None, subject(tgt))
        if mm := re.match(_REPEAL + r"(.*)", rest, re.S):
            tgt = mm.group(1)
            if re.match(r"нормативни\s+актове", tgt):
                return RegTitle("omnibus", None, g, own)
            k = "постановление" if tgt.startswith("Постановление") else kind_of(tgt)
            return RegTitle("repeal", k, g, act_key(g, k, tgt) if k else None, subject(tgt))
        if _BUDGET.search(rest):
            return RegTitle("budget", None, g, own)
        return RegTitle("other", "постановление", g, own, subject(rest))
    k = kind_of(t)
    if k is None:
        return None
    head = rf"^\S+(?:\s+№\s*\S+\s+от\s+{_DATE}\d{{4}}\s*г\.)?\s+"
    if mm := re.match(head + _AMEND + r"(.*)", t, re.S):
        tgt = mm.group(1)
        k2 = kind_of(tgt) or k
        return RegTitle("amend", k2, g, act_key(g, k2, tgt), subject(tgt))
    if mm := re.match(head + _REPEAL + r"(.*)", t, re.S):
        tgt = mm.group(1)
        k2 = kind_of(tgt) or k
        return RegTitle("repeal", k2, g, act_key(g, k2, tgt), subject(tgt))
    return RegTitle("base", k, g, act_key(g, k, t), subject(t))


# --------------------------------------------------------------------------- contents


def contents(
    fetcher: Fetcher, issues: Iterable[Issue], log: Any = print
) -> Iterator[dict[str, Any]]:
    """Every material of every issue's contents with its classification (only what
    :func:`classify` keeps). Cache-first: on the bulk crawl's stored bytes nothing is sent."""
    for issue in issues:
        try:
            _, toc = dv.fetch_issue_all(fetcher, issue.id_obj)
        except Exception as exc:
            log(f"issue {issue.number}/{issue.year} idObj={issue.id_obj}: {exc}")
            continue
        for m in toc.materials:
            c = classify(m.issuer, m.title)
            if c is None:
                continue
            yield {
                "id_mat": m.id_mat,
                "id_obj": issue.id_obj,
                "number": issue.number,
                "year": issue.year,
                "date": issue.date,
                "issuer": m.issuer,
                "title": normalize_inline(m.title),
                **{k: v for k, v in asdict(c).items()},
            }


# --------------------------------------------------------------------------- texts

_NAME = (
    r"(?:Устройствени?(?:я|ят)?\s+правилник|Правилник(?:а|ът)?|Наредб(?:а|ата|ите|и)|"
    r"Тарифа(?:та)?|Инструкци(?:я|ята|и)|Постановление(?:то)?|Методика(?:та)?|Правила(?:та)?)"
)
_NOTE = re.compile(
    r"\(\s*(?:обн\.?,?\s*)?ДВ,?\s*бр\.\s*(\d+)(?:\s*(?:,|и)\s*\d+)*\s+от\s+(?:\d{1,2}\.\d{1,2}\.)?(\d{4})"
)
_REPEAL_LEAD = re.compile(r"(?:Отменя(?:т)?\s+се|се\s+отменя(?:т)?|отменя\s+)", re.I)
_ADOPT = re.compile(
    rf"(?:^|\.\s+|:\s+)(?:Приема|Утвърждава|Одобрява)(?:т)?(?:\s+се)?\s+({_NAME}[^.;]*?)(?:\.|;|$)"
)
_BASIS = re.compile(
    r"(?:^На|(?:издава|издадена|издаден|приема|приет[аи]?|утвърждава)\s+(?:се\s+)?на)\s+основание\s+((?:чл\.|§)\s*\d[^;()]{0,100}?)\s+(?:от|на)\s+((?:Закона|Кодекса|[А-Я][а-я]+(?:ия|ния|ски|ен)\s+"
    r"(?:[а-я-]+\s+){0,3}?(?:закон|кодекс))(?:\s+за\s+[^,.;(]{2,150})?)"
)


@dataclass
class Read:
    """What one material's text says about other acts."""

    adopted: list[str] = field(default_factory=list)
    #: (the repealed act's name as written, its base issue number, year) from its ДВ note
    repealed: list[tuple[str, int | None, int | None]] = field(default_factory=list)
    #: (provision, law) the act is issued on
    basis: list[tuple[str, str]] = field(default_factory=list)
    #: every подзаконов акт named with a history note (:func:`reg_mentions`)
    mentions: list[dict[str, Any]] = field(default_factory=list)
    #: a ВАС ruling's annulling sentences (:func:`ruling_ops`)
    ruling: list[str] = field(default_factory=list)


def read_material(lines: list[str]) -> Read:
    out = Read(mentions=reg_mentions(lines), ruling=ruling_ops(lines))
    repeal_list = False
    for ln in lines:
        for m in _ADOPT.finditer(ln):
            name = normalize_inline(m.group(1))
            if kind_of(name) and name not in out.adopted:
                out.adopted.append(name)
        for m in _BASIS.finditer(ln):
            b = (normalize_inline(m.group(1)), normalize_inline(m.group(2)))
            if b not in out.basis:
                out.basis.append(b)
        is_point = bool(re.match(r"^\s*\d+\.\s", ln))
        lead = _REPEAL_LEAD.search(ln)
        if lead or (repeal_list and is_point):
            text = ln[lead.end() :] if lead else ln
            for nm in re.finditer(rf"({_NAME}.*?)\s*(\([^()]*(?:\([^()]*\)[^()]*)*\))", text):
                name = normalize_inline(nm.group(1))
                note = _NOTE.match(nm.group(2))
                out.repealed.append(
                    (
                        name,
                        int(note.group(1)) if note else None,
                        int(note.group(2)) if note else None,
                    )
                )
            if not re.search(_NAME, text) and lead and not text.strip(" :"):
                repeal_list = True
                continue
        if lead and ln.rstrip().endswith(":"):
            repeal_list = True
        elif not is_point and not lead:
            repeal_list = False
    return out


#: what :func:`scan` reads the text of (the census needs the first four; the regs index,
#: wave 0b, every amendment, budget decree, correction and ВАС ruling too)
READ_OPS = ("base", "repeal", "omnibus", "other")
INDEX_OPS = (*READ_OPS, "amend", "budget", "correction", "vas")
#: the reader's version: a text read by an older one is read again from the stored bytes
READER_VERSION = 3


def read_priority(r: dict[str, Any]) -> tuple[int, str]:
    """The order the regs index reads in: the Council of Ministers' materials first (they
    amend its правилници, also in other decrees' closing provisions), then the ВАС rulings,
    then the rest; newest first within each."""
    rank = 0 if r["group"] == "Министерски съвет" else (1 if r["op"] == "vas" else 2)
    return rank, "".join(chr(0x10FFFF - ord(c)) for c in r["date"])


# --------------------------------------------------------------------------- mentions

#: the words a подзаконов акт's name starts with, in any form
_REG_STARTER = re.compile(
    r"(?<![\w-])(?:Устройствени?(?:я|ят)?\s+правилник|Правилник(?:а|ът)?|Наредб(?:а|ата)|"
    r"Тарифа(?:та)?|Инструкци(?:я|ята)|Постановление(?:то)?|Методика(?:та)?|Правила(?:та)?)"
    r"(?![\w-])"
)
_REG_NOTE = re.compile(r"\(\s*(?:обн|ДВ)[^()]*(?:\([^()]*\)[^()]*)*\)")
#: a sentence, not a name (a full stop not after „г“ or „№“, a verb)
_REG_BAD = re.compile(
    r"[;:()\n]|(?<![гГ№])\.\s|\s—\s|(?<![\w-])(?:се|е|са|отменя|отменят|влиза|влизат|изменя|"
    r"допълва|прилага|прилагат)(?![\w-])"
)
_INNER_AMEND = re.compile(
    r"^\S+(?:\s+№\s*\S+\s+от\s+[^„“]*?\d{4}\s*г\.)?\s+"
    + _AMEND
    + r"("
    + _REG_STARTER.pattern
    + r".*)$",
    re.S,
)
_REG_GLUED = re.compile(r"(?<=[\s.])В(?=(?:Правилника|Наредба|Тарифата|Инструкция|Постановление))")
_AMEND_LEAD = re.compile(
    r"^\s*(?:§\s*\d+[а-я]*\.|Параграф\s+единствен\.|Член\s+единствен\.|Чл\.\s*\d+[а-я]*\.|"
    r"\d+\.\s|В\s|Във\s)"
)


#: „§ 3. В Правилника …“, „§ 3. (1) В чл. 5, ал. 2 от Правилника …“, „2. В приложение № 1 към
#: Правилника …“: the line opens on the act (or a unit of it) it amends; not „… при условията на
#: чл. 71 от Правилника …“, a citation
_AMEND_PREFIX = re.compile(
    r"^\s*(?:(?:§\s*\d+[а-я]*\.|Параграф\s+единствен\.|Член\s+(?:\d+[а-я]*|единствен)\.|"
    r"Чл\.\s*\d+[а-я]*\.|\d+\.)\s*)?(?:\(\d+\)\s*)?(?:В|Във)\s+"
    r"(?:(?:чл\.|ал\.|т\.|§|приложени|раздел|глава|наименованието|заглавието|преходните|"
    r"заключителните|допълнителната)[^„“;]{0,160}?\s(?:от|на|към)\s)?$"
)
#: „Правилникът за … (обн., …) се изменя …“, „… (обн., …), чл. 5 се отменя“
_AMEND_AFTER = re.compile(
    r"^\s*(?:,?\s*се\s+(?:изменя|допълва|правят|отменя)|,?\s*(?:в\s+)?(?:чл\.|§|ал\.|т\.)"
    r"[^.;]{0,120}?\s+се\s+(?:изменя|допълва|отменя|заменя|заличава|създава))"
)


def _reg_name_before(text: str, end: int) -> tuple[int, str] | None:
    lo = max(0, end - 500)
    window = text[lo:end]
    for m in _REG_STARTER.finditer(window):
        span = window[m.start() :].rstrip(" ,")
        if span and not _REG_BAD.search(span):
            return lo + m.start(), span
    return None


def reg_mentions(lines: list[str]) -> list[dict[str, Any]]:
    """Every подзаконов акт named with a history note in a material's lines, with its role:
    ``amend`` („§ 3. В Правилника за прилагане на Закона за X, приет с …, (обн., ДВ, …) чл. 5
    се изменя“), ``repeal``, ``heading`` (the act's own amending title) or ``ref``."""
    from murtvi.bulk.scan import Note, _join_notes  # noqa: PLC0415

    # a note broken over lines („(обн., ДВ, бр. 98 от 2000 г.; изм. …,“ / „бр. 13 … г.)“): one line
    joined: list[str] = []
    for x in _join_notes(lines):
        if joined and joined[-1].count("(") > joined[-1].count(")") and len(joined[-1]) < 4000:
            joined[-1] = f"{joined[-1]} {x}"
        else:
            joined.append(x)
    out: list[dict[str, Any]] = []
    for i, ln in enumerate(_REG_GLUED.sub("В ", x) for x in joined):
        for nm in _REG_NOTE.finditer(ln):
            got = _reg_name_before(ln, nm.start())
            if got is None:
                continue
            start, name = got
            prefix, after = ln[:start], ln[nm.end() : nm.end() + 80]
            role = "ref"
            # „Правилник за изменение и допълнение на Правилника за прилагане на …“: a
            # ministry's amending act, its title naming the act it amends
            if inner := _INNER_AMEND.match(name):
                name, role = inner.group(1), "heading"
            elif re.match(r"^\s*за\s+(?:изменение|допълнение|изменения|отмяна|отменяне)\b", prefix):
                role = "repeal" if "отм" in prefix else "heading"
            elif re.search(r"[Оо]тменя", prefix) or re.match(r"^\s*се\s+отменя", after):
                role = "repeal"
            elif _AMEND_PREFIX.match(prefix) or _AMEND_AFTER.match(after):
                role = "amend"
            note = Note(nm.group(0))
            out.append({"name": normalize_inline(name), "role": role, "note": nm.group(0)[:600],
                        "issues": note.issues(), "line": i,
                        "text": ln[max(0, start - 40) : nm.end() + 120]})  # fmt: skip
    return out


_RULING_RE = re.compile(r"\bР\s?Е\s?Ш\s?И\s*:")


def ruling_ops(lines: list[str]) -> list[str]:
    """The operative sentences of a ВАС ruling that annul something („Отменя чл. 5 от
    Правилника …“, „Обявява нищожността …“); none for a ruling that rejects."""
    text = " ".join(lines)
    m = _RULING_RE.search(text)
    if not m:
        return []
    body = text[m.end() : m.end() + 6000]
    return [
        normalize_inline(x.group(0))[:1200]
        for x in re.finditer(
            r"(?:Отменя|ОТМЕНЯ|Обявява\s+(?:за\s+)?нищож)\w*\s.*?(?=(?:Отменя|ОТМЕНЯ|Отхвърля|"
            r"ОТХВЪРЛЯ|Оставя|ОСТАВЯ|Прекратява|ПРЕКРАТЯВА|Решението|РЕШЕНИЕТО|Председател)|$)",
            body,
            re.S,
        )
    ]


def scan(
    fetcher: Fetcher,
    rows: Iterable[dict[str, Any]],
    out: Path,
    *,
    also: set[int] | None = None,
    ops: tuple[str, ...] = READ_OPS,
    budget_s: float | None = None,
    log: Any = print,
) -> dict[str, int]:
    """Append each material's :class:`Read` to ``out`` (JSON Lines), skipping those already
    there; ``also``: more idMats to read (the amendments of wave 1); ``ops``: the kinds of
    material read (:data:`INDEX_OPS` for the regs index)."""
    t0 = time.monotonic()
    done: set[int] = set()
    if out.exists():
        recs = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines() if x]
        # the regs index needs each text's mentions: one read before without them is read
        # again (from the stored bytes; the later line wins)
        done = {
            d["id_mat"] for d in recs if set(ops) <= set(READ_OPS) or d.get("v") == READER_VERSION
        }
    stats = {"read": 0, "skipped": 0, "errors": 0}
    with out.open("a", encoding="utf-8") as fh:
        for r in rows:
            if r["op"] not in ops and r["id_mat"] not in (also or set()):
                continue
            if r["id_mat"] in done:
                stats["skipped"] += 1
                continue
            if budget_s is not None and time.monotonic() - t0 > budget_s:
                stats["stopped"] = 1
                break
            try:
                f, mat = dv.fetch_material(fetcher, r["id_mat"])
            except Exception as exc:
                log(f"idMat={r['id_mat']}: {exc}")
                stats["errors"] += 1
                continue
            rd = read_material(mat.lines)
            rec = {
                "id_mat": r["id_mat"],
                "v": READER_VERSION,
                "sha256": f.sha256,
                "lines": len(mat.lines),
                "heading": mat.lines[:6],
                **asdict(rd),
            }
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            done.add(r["id_mat"])
            stats["read"] += 1
            if stats["read"] % 100 == 0:
                log(f"{stats}, {time.monotonic() - t0:.0f}s")
    return stats


# --------------------------------------------------------------------------- census


@dataclass
class RegAct:
    key: tuple[str, ...]
    kind: str
    group: str
    issuer: str
    title: str | None = None
    subject: str | None = None
    #: its own base material (since 2003), or None: seen only through later materials
    base: dict[str, Any] | None = None
    amendments: list[dict[str, Any]] = field(default_factory=list)
    repealed_by: dict[str, Any] | None = None
    superseded_by: dict[str, Any] | None = None
    basis: list[tuple[str, str]] = field(default_factory=list)

    @property
    def in_force(self) -> bool:
        return self.repealed_by is None and self.superseded_by is None

    @property
    def era(self) -> str:
        return "2003+" if self.base else "до 2003"


def _coord(r: dict[str, Any]) -> dict[str, Any]:
    return {k: r[k] for k in ("id_mat", "id_obj", "number", "year", "date", "title")}


def _tuple(k: Any) -> tuple[str, ...] | None:
    return tuple(k) if k else None


def census(rows: list[dict[str, Any]], reads: dict[int, dict[str, Any]]) -> list[RegAct]:
    """The подзаконови актове of the contents, with what repealed or replaced them."""
    acts: dict[tuple[str, ...], RegAct] = {}
    by_issue: dict[tuple[int, int], list[RegAct]] = defaultdict(list)

    def add_base(r: dict[str, Any], key: tuple[str, ...], kind: str, name: str) -> None:
        if key in acts and acts[key].base:
            return
        a = acts.get(key) or RegAct(key, kind, r["group"], r["issuer"])
        a.title, a.subject, a.base = name, subject(name), _coord(r)
        a.basis = [tuple(b) for b in reads.get(r["id_mat"], {}).get("basis", [])]
        acts[key] = a
        by_issue[(r["number"], r["year"])].append(a)

    for r in sorted(rows, key=lambda r: r["date"]):
        rd = reads.get(r["id_mat"], {})
        if r["op"] == "base":
            # a decree's base: the act it adopts, named after „за приемане на“
            name = re.sub(r"^Постановление\s.*?\bза\s+приемане\s+на\s+", "", r["title"], flags=re.S)
            add_base(r, _tuple(r["key"]) or ("mat", str(r["id_mat"])), r["kind"], name)
        elif r["op"] in ("omnibus", "other") and rd.get("adopted"):
            for i, name in enumerate(rd["adopted"]):
                k = kind_of(name) or "постановление"
                add_base(
                    r, (*r["key"], str(i)) if len(rd["adopted"]) > 1 else tuple(r["key"]), k, name
                )
        elif r["op"] == "other":
            add_base(r, tuple(r["key"]), "постановление", r["title"])

    def find(key: tuple[str, ...] | None, kind: str | None, subj: str | None) -> RegAct | None:
        if key is None:
            return None
        if key in acts:
            return acts[key]
        if key[0] == "pms":  # one decree that adopted several acts: the one of that kind
            same = [a for k, a in acts.items() if k[:3] == key and (kind is None or a.kind == kind)]
            if len(same) == 1:
                return same[0]
        if key[0] == "num":  # a ministry renamed since: number, year, subject
            same = [a for k, a in acts.items() if k[0] == "num" and k[1:] == key[1:]]
            if len(same) == 1:
                return same[0]
        if key[0] == "subj":
            same = [a for a in acts.values() if a.subject == key[3] and a.kind == key[2]]
            if len(same) == 1:
                return same[0]
        return None

    for r in sorted(rows, key=lambda r: r["date"]):
        if r["op"] not in ("amend", "repeal"):
            continue
        key = _tuple(r["key"])
        a = find(key, r["kind"], r.get("subject"))
        if a is None and key is not None:
            a = acts[key] = RegAct(key, r["kind"] or "постановление", r["group"], r["issuer"],
                                   subject=r.get("subject"))  # fmt: skip
        if a is None:
            continue
        if r["op"] == "amend":
            a.amendments.append(_coord(r))
        else:
            a.repealed_by = {**_coord(r), "how": "title"}

    # repeals written in a text: matched by the repealed act's base issue, then its kind and
    # subject or number
    for r in rows:
        if r["op"] in ("vas", "correction"):  # a court annuls provisions; a correction none
            continue
        for name, n, y in reads.get(r["id_mat"], {}).get("repealed", []):
            rk = kind_of(name)
            cands: list[RegAct] = []
            if n and y:
                cands = [a for a in by_issue.get((n, y), []) if rk is None or a.kind == rk]
                if len(cands) > 1:
                    s = subject(name)
                    cands = [a for a in cands if a.subject == s] or cands[:0]
            if not cands and rk:
                cands = [x for x in [find(act_key(r["group"], rk, name), rk, subject(name))] if x]
                # a repealed act whose note names another base issue is another act: the new
                # act of the same title repeals the old one (ППЗДДС of 2006 repeals that of 1999)
                cands = [
                    a
                    for a in cands
                    if not (a.base and n and y and (a.base["number"], a.base["year"]) != (n, y))
                ]
            cands = [a for a in cands if not (a.base and a.base["id_mat"] == r["id_mat"])]
            if len(cands) == 1 and cands[0].repealed_by is None:
                cands[0].repealed_by = {**_coord(r), "how": "text"}

    # replaced: a later base act of the same issuer group, kind and subject
    same: dict[tuple[str, str, str], list[RegAct]] = defaultdict(list)
    for a in acts.values():
        if a.base and a.subject and a.kind != "постановление":
            same[(a.group, a.kind, a.subject)].append(a)
    for xs in same.values():
        xs.sort(key=lambda a: a.base["date"] if a.base else "")
        for old in xs[:-1]:
            if old.repealed_by is None:
                old.superseded_by = dict(xs[-1].base or {})
    return list(acts.values())


def counts(acts: list[RegAct]) -> Counter[tuple[str, str, str, str]]:
    c: Counter[tuple[str, str, str, str]] = Counter()
    for a in acts:
        st = "в сила" if a.in_force else ("отменен" if a.repealed_by else "заменен")
        c[(a.kind, a.group, a.era, st)] += 1
    return c


# --------------------------------------------------------------------------- wave 1

_PPZ_OF = re.compile(
    r"[Пп]равилник(?:а|ът)?\s+за\s+прилагане(?:то)?\s+(?:на|за)\s+(.*?)"
    r"(?:,\s*(?:при[ен]т|утвърден|издаден)|\s*\(|$)",
    re.S,
)
_LAW_HEAD = re.compile(r"^(Закона|Кодекса)\b")


def _law_key(name: str) -> str:
    s = re.sub(r"[„“\"”]", "", normalize_inline(name).lower()).strip(" .,")
    return re.sub(r"^(закона|кодекса)\b", lambda m: m.group(1)[:-1], s)


def ppz_law(name: str) -> str | None:
    """The law a правилник за прилагане applies, as named in its title, in the nominative
    and lowercased: „Правилника за прилагане на Закона за горите, приет с …“ → „закон за
    горите“."""
    m = _PPZ_OF.search(name)
    return _law_key(m.group(1)) if m else None


def _note_base(lines: list[str]) -> tuple[int, int] | None:
    m = _NOTE.search(" ".join(lines))
    return (int(m.group(1)), int(m.group(2))) if m else None


def wave1(
    acts: list[RegAct],
    laws: list[dict[str, Any]],
    reads: dict[int, dict[str, Any]],
    curated: dict[str, str],
) -> list[dict[str, Any]]:
    """The census entries of wave 1: each правилник за прилагане in force of a law in the
    census (``laws``: data/bulk/in-force.jsonl), with its ДВ base and its amendments.
    ``curated``: the curated правилници by title key (slug)."""
    by_name: dict[str, dict[str, Any]] = {}
    for law in laws:
        names = [law["title"], *law.get("names", [])]
        names += [f["title"] if isinstance(f, dict) else f for f in law.get("former", [])]
        for n in names:
            by_name.setdefault(_law_key(n), law)
    out: list[dict[str, Any]] = []
    for a in acts:
        if a.kind != "правилник за прилагане" or not a.in_force:
            continue
        name = a.title or ""
        if not name and a.amendments:
            name = a.amendments[-1]["title"]
        lk = ppz_law(name)
        found = by_name.get(lk or "")
        if found is None:
            continue
        law = found
        written = _PPZ_OF.search(name)
        title = "Правилник за прилагане на " + normalize_inline(
            written.group(1) if written else law["title"]
        ).strip(" ,.")
        # (an amendment older than the base amended the act of the same title before it)
        since = a.base["date"] if a.base else ""
        ams = sorted((x for x in a.amendments if x["date"] >= since), key=lambda x: x["date"])
        if a.base:
            b = a.base
            base = {"year": b["year"], "number": b["number"], "idMat": b["id_mat"],
                    "idObj": b["id_obj"], "date": b["date"], "html": True}  # fmt: skip
        else:
            heads = [reads.get(x["id_mat"], {}).get("heading", []) for x in reversed(ams)]
            nb = next((nb for h in heads if (nb := _note_base(h))), None)
            base = {"year": nb[1] if nb else (int(a.key[2]) if a.key[0] == "pms" else None),
                    "number": nb[0] if nb else None, "idMat": None, "idObj": None,
                    "date": None, "html": False}  # fmt: skip
        adopted_by = f"ПМС № {a.key[1]}/{a.key[2]}" if a.key[0] == "pms" else None
        key = f"{base['year']}-{base['number']}:{title.lower()}"
        out.append(
            {
                "id": key,
                "title": title,
                "short": "ПП" + (law.get("short") or acronym(law["title"])),
                "kind": "pravilnik",
                "basis": law["id"],
                "basisShort": law.get("short"),
                "curated": curated.get(_law_key(title)),
                "issuer": a.issuer,
                "adoptedBy": adopted_by,
                "base": base,
                "amendments": [
                    {
                        "idMat": x["id_mat"],
                        "idObj": x["id_obj"],
                        "number": x["number"],
                        "year": x["year"],
                        "date": x["date"],
                        "title": x["title"],
                    }
                    for x in ams
                ],
                "basisProvision": [list(b) for b in a.basis],
                "evidence": (
                    "ДВ issue contents (materiali.faces): its base material"
                    if a.base
                    else "promulgated before 2003: seen through its amendments in ДВ since 2003"
                )
                + f"; {len(ams)} amending materials by title; no repeal found by title or text",
            }
        )
    # one правилник a law: an act seen only through an amendment title that names no decree
    # („… на Правилника за прилагане на Закона за X“) is the law's правилник with a base;
    # a правилник older than its law applied the law that law replaced
    law_year = {law["id"]: (law.get("base") or {}).get("year") or 0 for law in laws}
    merged: dict[str, dict[str, Any]] = {}

    def rank(e: dict[str, Any]) -> tuple[int, bool]:
        return (e["base"]["year"] or 0, e["adoptedBy"] is not None or e["base"]["html"])

    for e in sorted(out, key=rank, reverse=True):
        if (e["base"]["year"] or 9999) < law_year.get(e["basis"], 0):
            continue
        keep = merged.get(e["basis"])
        if keep is None:
            merged[e["basis"]] = e
        elif e["base"]["number"] is None or (e["adoptedBy"] is None and not e["base"]["html"]):
            seen = {a["idMat"] for a in keep["amendments"]}
            since = keep["base"]["date"] or ""
            keep["amendments"] += [
                a for a in e["amendments"] if a["idMat"] not in seen and a["date"] >= since
            ]
            keep["amendments"].sort(key=lambda a: a["date"])
        # else: two правилници of one law with their own bases, the older kept out
    return sorted(merged.values(), key=lambda e: e["title"])


# --------------------------------------------------------------------------- wave 0b


def material_short(title: str) -> str:
    """How a recipe names an amending material: „ПМС 251/2017“, „Решение № 10037 на ВАС“."""
    t = normalize_inline(title)
    if m := _PMS_TITLE.match(t):
        return f"ПМС {m.group(1)}/{m.group(2)}"
    if m := re.match(r"^Решение\s+№\s*(\d+)", t):
        return f"Решение № {m.group(1)} на ВАС"
    if t.startswith("Поправка"):
        return "Поправка"
    return acronym(t)[:24]


_ADOPTED_IN = re.compile(rf"(?:приет|утвърден|издаден)\w*\s+с\s+(?:Постановление|ПМС)\s+№\s*(\d+)"
                         rf"\s+(?:на\s+Министерския\s+съвет\s+)?от\s+{_DATE}(\d{{4}})")  # fmt: skip
_CORRECTED_ISSUE = re.compile(r"\(\s*ДВ,?\s*бр\.\s*(\d+)\s+от\s+(?:\d{1,2}\.\d{1,2}\.)?(\d{4})")


def _like(got: str, want: str, laws: frozenset[str] | None) -> bool:
    """A law's name as ДВ misspells it („Закона за семейните помощи за деца“ for the Закон
    за семейни помощи за деца, ВАС Решение № 12921/2014; „… за социалното подпомагане“, ПМС
    № 98/2000): like the law's (ratio ≥ 0.93) and no law of the census by that name."""
    from difflib import SequenceMatcher  # noqa: PLC0415

    return (
        laws is not None
        and got not in laws
        and abs(len(got) - len(want)) <= 6
        and SequenceMatcher(None, got, want, autojunk=False).ratio() >= 0.93
    )


def names_entry(
    name: str, e: dict[str, Any], *, note: str = "", laws: frozenset[str] | None = None
) -> bool:
    """Does an act's name, as a text writes it, name wave-1 entry ``e``: its law, and its
    adopting decree when the name gives one (an older правилник of the same law was adopted
    by another)? A decree of another number in the same year still names it when the name's
    history ``note`` opens on the entry's own promulgation: ПМС № 207/2014 (ДВ бр. 60/2014,
    § 4) writes „приет с Постановление № 198 … от 2006 г. (обн., ДВ, бр. 65 от 2006 г.; …)“
    of the ППЗДФИ, adopted by ПМС № 197/2006 and promulgated in бр. 65/2006."""
    # a name ends with its sentence („… на Закона за семейните помощи за деца. Осъжда …“, a
    # ВАС ruling's operative part)
    got = re.split(r"\.\s", ppz_law(name) or "")[0].rstrip(".")
    # the law's names (``lawNames``, its census names and former titles): a правилник keeps
    # the name its law had when it was amended („… на Закона за тютюна и тютюневите изделия“,
    # ДВ бр. 47/2012, of the ППЗТТСТИ, its law renamed by ДВ бр. 28/2016)
    mine = [ppz_law(e["title"]) or "", *(_law_key(n) for n in e.get("lawNames") or [])]
    wants = [w for w in dict.fromkeys(mine) if w]
    # „… на Закона за X – приложението към чл. 1а …“, „… на Закона за X в частта …“: the name
    # ends where the text goes on
    # (a law's name followed by the text: „… на дивеча, изменен с Постановление № 29 …“, „…
    # на дивеча в редакцията, изменена с …“, ВАС Решение № 11553/2023)
    tail = re.compile(
        r"\s*[–—;]|\s+(?:в\s+частта|в\s+редакцията|от\s+него|на\s+министерств\w*)\b|,\s*изменен"
    )
    if not any(
        got == want
        or (tail.match(got[len(want) :]) and got.startswith(want))
        or _like(got, want, laws)
        for want in wants
    ):
        return False
    m = _ADOPTED_IN.search(name)
    if m and e.get("adoptedBy"):
        if f"ПМС № {m.group(1)}/{m.group(2)}" == e["adoptedBy"]:
            return True
        base = e.get("base") or {}
        first = _NOTE.search(note) if note.lstrip("( ").startswith("обн") else None
        own = first is not None and (int(first.group(1)), int(first.group(2))) == (
            base.get("number"), base.get("year"))  # fmt: skip
        # the note opens on the act's own promulgation: a decree misnumbered in the same
        # year, or the same decree with a misprinted year („приет с Постановление № 240 на
        # Министерския съвет от 2006 г. (обн., ДВ, бр. 84 от 1996 г.; …)“, ПМС № 260/2008, ДВ
        # бр. 95/2008, of the ППЗОЗЗ, adopted by ПМС № 240/1996)
        return bool(
            own
            and (
                e["adoptedBy"].endswith(f"/{m.group(2)}")
                or e["adoptedBy"].startswith(f"ПМС № {m.group(1)}/")
            )
        )
    return True


_PPZ_NAME = re.compile(
    r"(Правилника\s+за\s+прилагане\s+на\s+.+?)\s*(?=,\s*(?:приет|утвърден|издаден)|\(|$)"
)


def ppz_name(text: str) -> str | None:
    """The name of a правилник за прилагане as a title or a § writes it, without its decree
    and note: „… на Правилника за прилагане на Закона за защита от домашно насилие, приет с
    Постановление № 113 …“ → „Правилника за прилагане на Закона за защита от домашно
    насилие“."""
    m = _PPZ_NAME.search(" ".join(text.split()))
    return m.group(1).rstrip(" ,") if m else None


def _name_used(x: dict[str, Any], name: str) -> None:
    """Keep the name a material gives the act (its §§ are read as the act's by it)."""
    n = ppz_name(name)
    if n and n not in x.setdefault("names", []):
        x["names"].append(n)


def index_entry(
    e: dict[str, Any],
    rows: list[dict[str, Any]],
    reads: dict[int, dict[str, Any]],
    *,
    by_issue: dict[tuple[int, int], list[dict[str, Any]]] | None = None,
    misprints: dict[tuple[int, int, int], str] | None = None,
    laws: frozenset[str] | None = None,
    blanket: dict[tuple[int, int], list[dict[str, Any]]] | None = None,
    abbrevs: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Wave 0b for one правилник за прилагане: every ДВ material since its base that amends
    it (its own amending materials by title; a § of another decree that opens „В Правилника
    … (обн., ДВ, …)“; a correction of either; a ВАС ruling that annuls a provision), the
    issues of its history notes no material explains (``unresolved``) and any repeal.
    ``misprints``: (idMat, number, year) of an issue one material's note misprints, read
    against ДВ (data/bulk/regs-note-errors.yaml), with the evidence; not an issue of the act.
    ``laws``: every law name of the census (lowercased, nominative), for a name ДВ misspells
    (:func:`_like`). ``blanket``: by issue, the materials of the Министерски съвет that
    change words in every act of the Council („В нормативните актове на Министерския съвет:
    1. Думите „министърът на земеделието и горите“ … се заменят …“, ПМС № 168/2007 § 6),
    read against ДВ (data/bulk/regs-blanket.yaml): such an issue of a decree-adopted act's
    note is explained (``blanket``), not applied. ``abbrevs``: materials that amend the act
    by an abbreviation they give it („§ 11. … на Правилника за прилагане на Закона за опазване
    на земеделските земи (ППЗОЗЗ), приет с …“ / „§ 12. В чл. 53 ал. 4 от ППЗОЗЗ се изменя
    така:“, ПМС № 254/2006, ДВ бр. 78/2006), read against ДВ (data/bulk/regs-abbrevs.yaml):
    the material amends it, the abbreviation one of its names."""
    base = e["base"]
    base_issue = (base["number"], base["year"])
    since = base.get("date") or ""
    if by_issue is None:
        by_issue = defaultdict(list)
        for r in rows:
            by_issue[(r["number"], r["year"])].append(r)
    found: dict[int, dict[str, Any]] = {}

    def add(r: dict[str, Any], via: str) -> None:
        if r["id_mat"] == base.get("idMat") or r["date"] < since:
            return
        x = found.setdefault(r["id_mat"], {
            "idMat": r["id_mat"], "idObj": r["id_obj"], "number": r["number"],
            "year": r["year"], "date": r["date"], "title": r["title"],
            "short": material_short(r["title"]), "via": [],
        })  # fmt: skip
        if via not in x["via"]:
            x["via"].append(via)

    by_id = {r["id_mat"]: r for r in rows}
    for a in e["amendments"]:  # by title (the census); on an indexed entry, those so found
        if a["idMat"] in by_id and "title" in a.get("via", ["title"]):
            add(by_id[a["idMat"]], "title")
    notes: set[tuple[int, int]] = set()
    repeals: list[dict[str, Any]] = []
    for r in rows:
        rd = reads.get(r["id_mat"])
        if not rd or r["date"] < since:
            continue
        if r["op"] == "vas":
            ops = [
                o
                for o in rd.get("ruling") or []
                if _PPZ_OF.search(o) and names_entry(o, e, laws=laws)
            ]
            if ops:
                add(r, "vas")
                found[r["id_mat"]]["ks"] = True
                found[r["id_mat"]]["ruling"] = ops
            continue
        for m in rd.get("mentions") or []:
            if not names_entry(m["name"], e, note=m.get("note") or "", laws=laws):
                continue
            iss = [tuple(i) for i in m.get("issues") or []]
            # a note of another act of the same name: its promulgation is another issue
            if iss and m["note"].lstrip("( ").startswith("обн") and iss[0] != base_issue:
                continue
            for i in iss:
                why = (misprints or {}).get((r["id_mat"], *i))
                if why is None:
                    notes.add(i)
                elif why not in (mp := e.setdefault("noteMisprints", [])):
                    mp.append(why)
            if m["role"] in ("amend", "heading"):
                add(r, "text" if m["role"] == "amend" else "title")
                if r["id_mat"] in found:
                    _name_used(found[r["id_mat"]], m["name"])
            elif m["role"] == "repeal" and r["id_mat"] != base.get("idMat"):
                repeals.append({"idMat": r["id_mat"], "date": r["date"], "title": r["title"],
                                "text": m["text"]})  # fmt: skip
    # corrections of the act or of a material that amends it, read by the issue they correct
    for r in rows:
        if r["op"] != "correction" or r["date"] < since:
            continue
        t = r["title"]
        m = _CORRECTED_ISSUE.search(t)
        if _PPZ_OF.search(t) and names_entry(t, e, laws=laws):
            add(r, "correction")
        elif (
            m
            # a correction of a decree (one that amends the act); not of another act
            and re.match(r"Поправк[аи]\s+(?:\S+\s+){0,6}?(?:към|в|на)\s+Постановление", t)
            and (fixed := (int(m.group(1)), int(m.group(2))))
            and (
                fixed == base_issue
                or any((x["number"], x["year"]) == fixed for x in found.values())
            )
        ):
            corrected = [x for x in found.values() if (x["number"], x["year"]) == fixed]
            pm = re.search(r"Постановление\s+№\s*(\d+)", t)
            if (
                fixed == base_issue
                and e.get("adoptedBy")
                and pm
                and (f"ПМС № {pm.group(1)}/" in e["adoptedBy"])
            ) or (pm and any(x["short"].startswith(f"ПМС {pm.group(1)}/") for x in corrected)):
                add(r, "correction")
    for ab in abbrevs or []:
        if (am := by_id.get(int(ab["idMat"]))) is None:
            continue
        add(am, "abbreviation")
        if am["id_mat"] in found:
            ns = found[am["id_mat"]].setdefault("names", [])
            if ab["abbr"] not in ns:
                ns.append(ab["abbr"])
    have = {(x["number"], x["year"]) for x in found.values()} | {base_issue}
    unresolved = sorted(
        i for i in notes - have if i[1] >= 2003 and (not since or i[1] >= base["year"])
    )
    # an issue of the history note that no material above explains: a material of that issue
    # that names the act at all (without a note: „В чл. 5 от Правилника за прилагане …“)
    for i in list(unresolved):
        for r in by_issue.get(i, []):
            rd = reads.get(r["id_mat"]) or {}
            text = " ".join(h for h in rd.get("heading") or [])
            if any(names_entry(m["name"], e, laws=laws) for m in rd.get("mentions") or []) or (
                _PPZ_OF.search(text) and names_entry(text, e, laws=laws)
            ):
                add(r, "issue")
                unresolved.remove(i)
                break
    blank: list[dict[str, Any]] = []
    for i in list(unresolved):
        hits = (blanket or {}).get(i) or []
        if hits and str(e.get("adoptedBy") or "").startswith("ПМС"):
            blank += [{"issue": f"{i[0]}/{i[1]}", **h} for h in hits]
            unresolved.remove(i)
    if blank:
        e = {**e, "blanket": blank}
    ams = sorted(found.values(), key=lambda x: (x["date"], x["idMat"]))
    return {**e, "amendments": ams, "noteIssues": sorted(notes, key=lambda i: (i[1], i[0])),
            "unresolved": [f"{n}/{y}" for n, y in sorted(unresolved, key=lambda i: (i[1], i[0]))],
            "repeals": repeals}  # fmt: skip


__all__ = [
    "KINDS",
    "READ_OPS",
    "Read",
    "RegAct",
    "RegTitle",
    "act_key",
    "census",
    "classify",
    "contents",
    "counts",
    "index_entry",
    "issuer_group",
    "kind_of",
    "material_short",
    "names_entry",
    "ppz_law",
    "ppz_name",
    "read_material",
    "scan",
    "subject",
    "wave1",
]
