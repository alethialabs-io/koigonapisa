# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Read every law of the Народно събрание in Държавен вестник once, and index what it does.

For each issue (:mod:`murtvi.bulk.issues`) the contents (``materiali.faces``) list its
materials. The laws of the Народно събрание (not ratifications) and the decisions of the
Constitutional Court are read; each becomes one JSON line with:

* the material's ДВ coordinates (idMat, idObj, issue number and date) and title;
* ``kind``: what the title says it is (``base``, ``zid``, ``repealer``, ``budget``,
  ``constitution``, ``ks``);
* ``mentions``: every act it names with an ДВ history note, „В Закона за X (обн., ДВ, бр. …;
  изм., …)“, with the role the sentence gives it (``heading``: this material is X's
  amending law; ``amend``: a § amends X; ``zid``: a § amends an earlier amending law of X;
  ``repeal``: X is repealed; ``ref``: X is only cited);
* ``dispositive``: for a Constitutional Court decision, its operative lines.

ДВ itself prints the history note: it is the drafter's list of every issue that changed
the act, and it carries „отм., бр. …“ once the act is repealed. Nothing here is guessed
from a commercial consolidation.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from murtvi.bulk.issues import Issue
from murtvi.parse.normalize import normalize_inline
from murtvi.sources import dv
from murtvi.sources.fetcher import Fetcher

# --------------------------------------------------------------------------- titles

#: also „Закон изменение и допълнение на …“, the „за“ left out (ДВ бр. 24/2015, idMat 93234)
_ZID_TITLE_RE = re.compile(
    r"^(?:Закон|Кодекс)\s+(?:за\s+)?(?:изменение\s+и\s+допълнение|изменение|допълнение|изменения)"
    r"\s+(?:и\s+допълнения\s+)?на\s+(?P<target>.+)$"
)
_REPEALER_TITLE_RE = re.compile(r"^Закон\s+за\s+(?:отмяна|отменяне)\s+на\s+(?P<target>.+)$")
_RATIFY_RE = re.compile(
    r"^Закон\s+за\s+(?:ратифициране|денонсиране|присъединяване|одобряване\s+на\s+(?:споразумение|"
    r"меморандум|изменени)|потвърждаване)",
    re.I,
)
_BUDGET_RE = re.compile(
    r"^Закон\s+за\s+(?:държавния\s+бюджет|бюджета\s+на\s+(?:държавното\s+обществено|"
    r"Националната\s+здравноосигурителна)|удължаване\s+(?:на\s+)?(?:срока\s+)?(?:на\s+)?"
    r"(?:действието\s+на\s+)?(?:Закона\s+за\s+)?(?:държавния\s+)?бюджет)",
    re.I,
)
_CONST_RE = re.compile(r"Конституцията\s+на\s+Република\s+България|^Конституция\s+на", re.I)


#: „Поправка в Закона за пазарите на финансови инструменти (ДВ, бр. 15 от 2018 г.)“, „Поправка
#: на допусната при обнародването техническа грешка в Закона за …“
_CORRECTION_RE = re.compile(
    r"^Поправк[аи]\s+(?:на\s+(?:допусната|техническа|явна).*?\s+)?(?:в|на)\s+(?P<target>(?:Закона|"
    r"Кодекса|[А-Я][а-я-]+(?:ия|ня)\s).+?)(?:\s*\(\s*(?:обн\.,\s*)?ДВ.*)?$"
)


def correction_target(title: str) -> str | None:
    """The act a correction corrects; for a correction of an amending law, the act it amends."""
    m = _CORRECTION_RE.match(normalize_inline(title))
    if not m:
        return None
    t = m.group("target")
    inner = _INNER_ZID_RE.match(t)
    return inner.group("target") if inner else t


def zid_target(title: str) -> str | None:
    m = _ZID_TITLE_RE.match(normalize_inline(title))
    return m.group("target") if m else None


def title_kind(issuer: str, title: str) -> str | None:
    """What a material of the contents is, by its issuer and title; ``None``: not read."""
    t = normalize_inline(title)
    if issuer.startswith("Конституционен съд"):
        return "ks" if t.startswith("Решение") else None
    if not issuer.startswith("Народно събрание"):
        return None
    if _CORRECTION_RE.match(t):
        return "correction"
    if not (
        t.startswith("Закон") or re.search(r"\bкодекс\b", t, re.I) or t.startswith("Конституция")
    ):
        return None
    if _RATIFY_RE.match(t):
        return None
    if _CONST_RE.search(t):
        return "constitution"
    if _REPEALER_TITLE_RE.match(t):
        return "repealer"
    if _ZID_TITLE_RE.match(t):
        return "zid"
    if _BUDGET_RE.match(t):
        return "budget"
    return "base"


# --------------------------------------------------------------------------- names


#: Where the name of a law or code starts: „Закона за …“, „Кодекса на …“, „Конституцията“, or
#: an adjective led title „Търговския закон“, „Гражданския процесуален кодекс“,
#: „Данъчно-осигурителния процесуален кодекс“.
_STARTER_RE = re.compile(
    r"(?<![\w-])(?:Закон(?:а|ът)?|Кодекс(?:а|ът)?|Конституцията"
    r"|(?!(?:Настоящ|Същ|Посочен|Отменен|Нов|Стар|Горн|Предходн|Специалн|Съответн|Действащ)"
    r"[а-я]*\s)[А-Я][а-я]+(?:-[а-я]+)?(?:ия|ият|ня|ски|ен)\s+(?:[а-я-]+\s+){0,3}?"
    r"(?:закон|кодекс)(?:а|ът)?)"
    r"(?![\w-])"
)
_NOTE_RE = re.compile(r"\(\s*(?:обн|ДВ)[^()]*(?:\([^()]*\)[^()]*)*\)")
_BAD_IN_NAME = re.compile(r"[.;:()\n]|\s—\s")
#: (not the date of a numbered act: „Закона за медиацията и Наредба № 10 от 30 октомври 2023 г.
#: …“ names two acts)
_DATE_IN_NAME = re.compile(
    r"(?<!\d )\bот\s+\d{1,2}\s+(?:януари|февруари|март|април|май|юни|юли|август|септември|октомври|"
    r"ноември|декември)\s+\d{4}\s*г\.(?=,|\s|$)"
)


def dated_title(name: str) -> bool:
    """A law's title with a date in words in it (``_DATE_IN_NAME``)."""
    return name.startswith(("Закон", "Кодекс")) and _DATE_IN_NAME.search(name) is not None


#: a sentence, not a title: „Този закон отменя Закона за хазарта (…)“, „Законът влиза в сила …“
_VERB_IN_NAME = re.compile(
    r"(?<![\w-])(?:се|е|са|отменя|отменят|влиза|влизат|изменя|допълва|прилага|прилагат|"
    r"предвидени|създадени|приети|приет|обнародван)(?![\w-])"
)
_NOMINATIVE_RE = re.compile(r"^(?:Законът|Кодексът|[А-Я][\w-]*ият\s)")


def name_key(name: str) -> str:
    """A title in any case form → its nominative, lowercased: „Закона за X“ → „закон за x“,
    „Гражданския процесуален кодекс“ → „граждански процесуален кодекс“."""
    words = normalize_inline(name).replace("„", "").replace("“", "").split()
    out: list[str] = []
    head_done = False
    for w in words:
        lw = w.lower()
        if not head_done:
            if lw in ("закона", "законът", "закон"):
                out.append("закон")
                head_done = True
                continue
            if lw in ("кодекса", "кодексът", "кодекс"):
                out.append("кодекс")
                head_done = True
                continue
            if lw in ("конституцията", "конституция"):
                out.append("конституция")
                head_done = True
                continue
            lw = _adjective_stem(lw)
        out.append(lw)
    return " ".join(out)


def _adjective_stem(w: str) -> str:
    """The stem of an adjective that leads a title, the same in every case form:
    „търговския“/„търговският“/„търговски“ → „търговски“; „наказателния“/„наказателен“ →
    „наказател“; „семейния“/„семеен“ → „семе“."""
    for suf in ("ският", "ския"):
        if w.endswith(suf):
            return w[: -len(suf)] + "ски"
    if w.startswith("семе") and w.endswith(("ен", "йния", "йният")):
        return "семе"
    for suf in ("ният", "ния"):
        if w.endswith(suf):
            return w[: -len(suf)]
    if w.endswith("ен"):
        return w[:-2]
    return w


@dataclass(frozen=True)
class Note:
    """An ДВ history note „(обн., ДВ, бр. 59 от 2006 г.; изм., …; отм., бр. 16 от 2026 г.)“."""

    text: str

    @property
    def base(self) -> tuple[int, int] | None:
        m = re.match(
            r"\(\s*обн\.?,?\s*(?:ДВ|Изв)\.?,?\s*бр\.\s*(\d+)(?:\s*(?:,|и)\s*\d+)*\s+от\s+(?:\d{1,2}\.\d{1,2}\.)?(\d{4})",
            self.text,
        )
        if m:
            return int(m.group(1)), int(m.group(2))
        # a bare „(ДВ, бр. 39 от 2011 г.)“ names one issue, not always the promulgation (an
        # amending law's, or the issue a citation means): no promulgation is read from it
        # „(обн., ДВ, бр. 63; изм., бр. 120 от 2002 г. …)“: the year left out because the
        # next issue is of the same year (ЗБИЯЕ, ДВ бр. 63/2002)
        m = re.match(
            r"\(\s*обн\.?,?\s*(?:ДВ|Изв)\.?,?\s*бр\.\s*(\d+)\s*;[^;]*?от\s+(\d{4})", self.text
        )
        return (int(m.group(1)), int(m.group(2))) if m else None

    @property
    def repealed(self) -> tuple[int, int] | None:
        m = re.search(
            r"отм\.,?\s*(?:(?:ДВ|Изв)\.?,?\s*)?бр\.\s*(\d+)\s+от\s+(?:\d{1,2}\.\d{1,2}\.)?(\d{4})",
            self.text,
        )
        if m:
            return int(m.group(1)), int(m.group(2))
        # „(обн., Изв., бр. 12 от 8.02.1952 г., отм.)“: repealed, the issue not given
        return (0, 0) if re.search(r"[,;]\s*отм\.\s*\)$", self.text) else None

    def issues(self) -> list[tuple[int, int]]:
        """Every (number, year) in the note, in order, the promulgation first."""
        out: list[tuple[int, int]] = []
        for m in re.finditer(
            r"бр\.\s*((?:\d+\s*(?:,|и)\s*)*\d+)\s+от\s+(?:\d{1,2}\.\d{1,2}\.)?(\d{4})", self.text
        ):
            for n in re.split(r"\s*(?:,|и)\s*", m.group(1)):
                out.append((int(n), int(m.group(2))))
        return out


@dataclass
class Mention:
    name: str
    key: str
    role: str
    note: str
    line: int
    #: for ``zid``: the amending law named, „Закона за изменение и допълнение на …“
    via: str | None = None


def _join_notes(lines: list[str]) -> list[str]:
    """A note printed on its own line under a heading belongs to the line above."""
    out: list[str] = []
    title = False  # inside a title broken over lines: „ЗАКОН“ / „за изменение на …,“ / „свързани …“
    for ln in lines:
        if out and re.match(r"^\(\s*(?:обн|ДВ)", ln):
            out[-1] = out[-1] + " " + ln
            title = False
        elif title and re.match(r"^[а-я„]", ln):
            out[-1] = out[-1] + " " + ln
        else:
            out.append(ln)
            title = (
                bool(re.match(r"^\s*за\s+(?:изменение|допълнение|отмяна)", ln)) and len(out) < 16
            )
    return out


def _name_before(text: str, end: int) -> tuple[int, str] | None:
    """The name of an act that ends at ``end`` (just before its note), and where it starts."""
    lo = max(0, end - 400)
    window = text[lo:end]
    for m in _STARTER_RE.finditer(window):
        span = window[m.start() :].rstrip()
        # „Закона за мерките и действията по време на извънредното положение, обявено с
        # решение на Народното събрание от 13 март 2020 г., и за преодоляване на последиците
        # (обн., ДВ, бр. 28 от 2020 г.; …)“: a date in words is part of the title, its „г.“
        # no end of a sentence
        bare = _DATE_IN_NAME.sub("DATE", span) if span.startswith(("Закон", "Кодекс")) else span
        if not span or _BAD_IN_NAME.search(bare) or _VERB_IN_NAME.search(span):
            continue
        if (
            span.startswith("Конституцията")
            and span != "Конституцията"
            and not re.match(r"^Конституцията\s+на\s+Република\s+България$", span)
        ):
            continue
        return lo + m.start(), span
    return None


_GLUED_RE = re.compile(r"(?<=[\s.])В(?=(?:Закона|Кодекса|[А-Я][а-я-]+(?:ия|ня)\s))")
_INNER_ZID_RE = re.compile(
    r"^(?:Закона|Закон|Законът)\s+за\s+(?:изменение\s+и\s+допълнение|изменение|допълнение)"
    r"\s+на\s+(?P<target>.+)$"
)


def mentions(lines: list[str]) -> list[Mention]:
    """Every act named with a history note in a material's lines, with its role."""
    # „§ 4. ВЗакона за …“ (ДВ бр. 61/2015, ЗНСО): a space lost in ДВ's own HTML
    joined = [_GLUED_RE.sub("В ", ln) for ln in _join_notes(lines)]
    out: list[Mention] = []
    repeal_list = False
    for i, ln in enumerate(joined):
        if re.match(r"^\s*(?:§|Параграф|Член|Чл\.)", ln):
            repeal_list = False
        for nm in _NOTE_RE.finditer(ln):
            got = _name_before(ln, nm.start())
            if got is None:
                continue
            start, name = got
            prefix = ln[:start]
            role = "ref"
            via = None
            inner = _INNER_ZID_RE.match(name)
            if inner:
                via, name = name, inner.group("target")
            if re.match(r"^\s*за\s+(?:изменение|допълнение|изменения|отмяна)\b", prefix):
                role = "repeal" if "отмяна" in prefix else "heading"
            elif re.search(r"(?:[Зз]акон|[Кк]одекс)\s+отменя(?:\s*:\s*\d+\.)?\s+$", prefix):
                role = "repeal"  # „§ 5. Този закон отменя Закона за хазарта (…)“
            elif _NOMINATIVE_RE.match(name):
                # „§ 5. Законът за X (обн., …) се отменя.“, „Отменя се Законът за X (…)“, or
                # an item of „Отменят се: 1. Законът за X (…);“
                if repeal_list or re.search(r"[Оо]тменя", ln):
                    role = "repeal"
            elif repeal_list and re.match(r"^\s*\d+\.\s*$", prefix):
                # „§ 3. Този закон отменя: 1. Закона за отнемане … (обн., ДВ, бр. 38 от 2012
                # г.; …);“ (ЗПКОНПИ, ДВ бр. 7/2018; ЗОВСРБ, ДВ бр. 35/2009, § 2, т. 3): an item
                # of the list, its act in the accusative
                role = "repeal"
            elif re.search(
                # „§ 12. В § 21 от преходните и заключителните разпоредби на Закона за …“
                # (ДВ бр. 82/2006): a zone's § of the act, „на“ before its name
                r"(?:^|[\s.])(?:В|Във|в|във)\s+(?:[^„“]*?\s(?:от|на)\s)?$",
                prefix,
            ) and re.match(
                r"^\s*(?:§\s*\d+[а-я]*\.|Параграф\s+единствен\.|Член\s+единствен\.|Чл\.\s*\d+[а-я]*\.|\d+\.\s|В\s|Във\s)",
                ln,
            ):
                role = "zid" if via else "amend"
            elif via and re.search(r"(?:^|\s)(?:В|Във|в|във)\s+$", prefix):
                role = "zid"
            out.append(Mention(name, name_key(name), role, nm.group(0), i, via))
        if re.search(
            r"(?:[Оо]тменят\s+се|се\s+отменят|(?:[Зз]акон|[Кк]одекс)\s+отменя)\s*:\s*$", ln
        ):
            repeal_list = True
    return out


def dispositive(lines: list[str]) -> list[str]:
    """The operative lines of a Constitutional Court decision („Обявява за
    противоконституционни …“, „Отхвърля искането …“)."""
    out: list[str] = []
    on = False
    for ln in lines:
        if re.match(r"^\s*(?:Р\s*Е\s*Ш\s*И|РЕШИ)\s*:?\s*$", ln):
            on = True
            continue
        if on or re.match(r"^\s*(?:Обявява|ОБЯВЯВА)\s+", ln):
            out.append(ln)
            if len(out) > 40:
                break
    return out


# --------------------------------------------------------------------------- index


@dataclass
class Record:
    id_mat: int
    id_obj: int
    number: int | None
    year: int | None
    date: str | None
    issuer: str
    title: str
    kind: str
    mentions: list[dict[str, Any]] = field(default_factory=list)
    dispositive: list[str] = field(default_factory=list)
    lines: int = 0
    sha256: str | None = None


def read_material(fetcher: Fetcher, issue: Issue, toc: dv.TocMaterial, kind: str) -> Record:
    """One material's record. A law whose text ДВ has not published yet raises
    :class:`murtvi.sources.dv.TextNotPublishedError`: the issue is not marked done, and the next
    crawl reads the page again."""
    issuer, title, id_mat = toc.issuer, toc.title, toc.id_mat
    if kind == "ks":
        f, mat = dv.fetch_material(fetcher, id_mat)
    else:
        f, mat = dv.fetch_law_text(fetcher, id_mat)
    rec = Record(
        id_mat=id_mat,
        id_obj=issue.id_obj,
        number=mat.issue_number,
        year=int(mat.issue_date[:4]) if mat.issue_date else None,
        date=mat.issue_date,
        issuer=issuer,
        title=normalize_inline(mat.title or title),
        kind=kind,
        lines=len(mat.lines),
        sha256=f.sha256,
    )
    if kind == "ks":
        rec.dispositive = dispositive(mat.lines)
    rec.mentions = [asdict(m) for m in mentions(mat.lines)]
    return rec


def scan(
    fetcher: Fetcher,
    issues: Iterable[Issue],
    out: Path,
    *,
    budget_s: float | None = None,
    log: Any = print,
) -> dict[str, int]:
    """Append a :class:`Record` per law and КС decision of each issue to ``out`` (JSON
    Lines), skipping materials already there. Stops cleanly when ``budget_s`` runs out."""
    t0 = time.monotonic()
    done: set[int] = set()
    seen_issues: set[int] = set()
    if out.exists():
        for ln in out.read_text(encoding="utf-8").splitlines():
            if ln:
                d = json.loads(ln)
                done.add(d["id_mat"])
                if d.get("kind") == "issue-done":
                    seen_issues.add(d["id_obj"])
    stats = {"issues": 0, "materials": 0, "skipped": 0, "errors": 0}
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as fh:
        for issue in issues:
            if issue.id_obj in seen_issues:
                continue
            if budget_s is not None and time.monotonic() - t0 > budget_s:
                stats["stopped"] = 1
                break
            try:
                _, toc = dv.fetch_issue_all(fetcher, issue.id_obj)
            except Exception as exc:
                log(f"issue {issue.number}/{issue.year} idObj={issue.id_obj}: {exc}")
                stats["errors"] += 1
                continue
            ok = True
            for m in toc.materials:
                kind = title_kind(m.issuer, m.title)
                if kind is None:
                    continue
                if m.id_mat in done:
                    stats["skipped"] += 1
                    continue
                try:
                    rec = read_material(fetcher, issue, m, kind)
                except Exception as exc:
                    log(f"idMat={m.id_mat}: {exc}")
                    stats["errors"] += 1
                    ok = False
                    continue
                fh.write(json.dumps(asdict(rec), ensure_ascii=False) + "\n")
                done.add(m.id_mat)
                stats["materials"] += 1
            if ok:
                done_rec = {
                    "kind": "issue-done",
                    "id_obj": issue.id_obj,
                    "id_mat": -issue.id_obj,
                    "number": issue.number,
                    "year": issue.year,
                    "toc": len(toc.materials),
                }
                fh.write(json.dumps(done_rec) + "\n")
            fh.flush()
            stats["issues"] += 1
            if stats["issues"] % 25 == 0:
                log(f"{stats} at {issue.number}/{issue.year}, {time.monotonic() - t0:.0f}s, "
                    f"{fetcher.client.requests_sent} requests")  # fmt: skip
    return stats


def load(path: Path) -> Iterator[dict[str, Any]]:
    for ln in path.read_text(encoding="utf-8").splitlines():
        if ln:
            d = json.loads(ln)
            if d.get("kind") != "issue-done":
                yield d


__all__ = [
    "Mention",
    "Note",
    "Record",
    "dated_title",
    "dispositive",
    "load",
    "mentions",
    "name_key",
    "scan",
    "title_kind",
]
