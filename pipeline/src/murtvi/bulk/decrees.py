# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Правилници за прилагане promulgated before ДВ was published as HTML (2003), cut from the
issue PDFs: the decree cutter (docs/research-regulations.md, „Wave 1c“).

The law cutter (:mod:`murtvi.bulk.pre2003`) reads an issue as the acts of the Народно
събрание, each from its УКАЗ to the chair's line. A decree of the Министерски съвет is laid
out otherwise (ДВ бр. 75/1999, the ППЗВВ):

    ПОСТАНОВЛЕНИЕ № 168
    ОТ 16 АВГУСТ 1999 Г.
    за приемане на Правилник за прилагане / на Закона за ветераните от войните
    МИНИСТЕРСКИЯТ СЪВЕТ
    П О С Т А Н О В И :
    Член единствен. Приема Правилник за прилагане на Закона за ветераните от войните.
    Министър-председател: Иван Костов
    За главен секретар на Министерския съвет: / Константин Хаджипанзов
    ПРАВИЛНИК
    за прилагане на Закона за ветераните / от войните
    Г л а в а / п ъ р в а …

A material is cut from its decree's heading to the next material of the issue (the next
decree, решение, наредба, the section „МИНИСТЕРСТВА И ДРУГИ ВЕДОМСТВА“, …): an adopting
decree with the act it adopts after its signatures, as ДВ's HTML prints a material since
2003, so that the base reads as the HTML base of the правилници of waves 1 and 1b. An
amending decree is cut the same way: its title or one of its §§ amends the правилник („§ 6.
В Правилника за прилагане на Закона за ветераните от войните, приет с Постановление № 168 …
се правят следните изменения:“, ДВ бр. 112/1999, an omnibus decree).

A cut is used only when its articles run 1, 2, 3, … and its §§ do so within each zone
(:func:`murtvi.bulk.pre2003.check`), the Prime Minister's signature is in it and, for a base,
every annex its text names is in it. An issue that is a scan without a text layer is not
read by OCR here: its decree is read only from a transcription checked by hand against the
page images (data/dvpdf/hand, :func:`murtvi.bulk.pre2003.hand_texts`). An amending issue
before 2003 that cannot be read holds the правилник back.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from murtvi.bulk import pre2003 as pre
from murtvi.bulk.regs import names_entry
from murtvi.parse.dvpdf import _FURNITURE_RE, lines_between
from murtvi.parse.normalize import normalize_inline
from murtvi.store import sha256_hex


def _spaced(word: str) -> str:
    return r"\s?".join(word)


_DECREE_RE = re.compile(rf"^{_spaced('ПОСТАНОВЛЕНИЕ')}\s*№\s*(\d+)\s*$")
_DATE_RE = re.compile(r"^О\s?Т\s+(\d{1,2}\s+[А-Я]+\s+\d{4})\s*Г\.?\s*$")
_NUMBERED_RE = re.compile(
    rf"^(?:{_spaced('ПОСТАНОВЛЕНИЕ')}|{_spaced('РЕШЕНИЕ')}|{_spaced('РАЗПОРЕЖДАНЕ')}|"
    rf"{_spaced('УКАЗ')}|{_spaced('ОПРЕДЕЛЕНИЕ')})\s*№\s*\d\S*\s*$"
)
#: an act's heading, its title („за …“) on the next line
_ACT_HEAD_RE = re.compile(
    rf"^(?:{_spaced('НАРЕДБА')}|{_spaced('ПРАВИЛНИК')}|{_spaced('ИНСТРУКЦИЯ')}|{_spaced('ТАРИФА')}|"
    rf"{_spaced('ПРАВИЛА')}|{_spaced('МЕТОДИКА')}|{_spaced('УСТАВ')}|{_spaced('НАРЕДБА')}\s*№\s*\S+)\s*$"
)
#: a section of the issue („М ИНИСТЕРСТВА“ / „И ДРУГИ ВЕДОМСТВА“, ДВ бр. 75/1999)
_SECTION_RE = re.compile(
    rf"^(?:{_spaced('МИНИСТЕРСТВА')}(?:\s+И\s+ДРУГИ\s+ВЕДОМСТВА)?|{_spaced('МИНИСТЕРСКИ')}\s+"
    rf"{_spaced('СЪВЕТ')}|{_spaced('НАРОДНО')}\s+{_spaced('СЪБРАНИЕ')}|{_spaced('ОБЯВЛЕНИЯ')}|"
    r"КОНСТИТУЦИОНЕН\s+СЪД|ВЪРХОВЕН\s+(?:АДМИНИСТРАТИВЕН|КАСАЦИОНЕН)\s+СЪД|"
    r"ПРЕЗИДЕНТ|ПРЕЗИДЕНТ\s+НА\s+РЕПУБЛИКАТА|ДЕКЛАРАЦИИ|ОБРЪЩЕНИЯ)\s*$"
)
#: „МИНИСТЕРСТВО“ / „НА ТРАНСПОРТА“: a ministry's section, when an act's heading follows
_MINISTRY_RE = re.compile(rf"^{_spaced('МИНИСТЕРСТВО')}(?:\s+НА\s.*)?$")
_PM_RE = re.compile(r"^(?:За\s+)?[Мм]инистър-председател\s*:")
#: what ends a material's text: the material's number, an ornament
_TRAILER_RE = re.compile(r"^(?:\d{3,6}|[^\w\s]{1,8}|\$[%\"#$&]+)$")
_TITLE_END_RE = re.compile(r"^М\s?И\s?Н\s?И\s?С\s?Т\s?Е\s?Р\s?С\s?К\s?И\s?Я\s?Т")
_ADOPTS_RE = re.compile(r"^за\s+(?:приемане|утвърждаване|одобряване)\s+на\b")
_PPZ_RE = re.compile(
    r"[Пп]равилник(?:а|ът)?\s+за\s+прилагане\s+на\s+(?:Закона|Кодекса)\s+за\s+[^(),;:]+"
)
_AMEND_RE = re.compile(
    r"\bсе\s+(?:правят|изменя|изменят|създава|създават|отменя|отменят|заменя|заменят|заличава|"
    r"заличават|добавя|добавят|допълва|допълват)\b|\b(?:[Оо]тменя|[Оо]тменят)\s+се\b"
)
_ANNEX_REF_RE = re.compile(r"\bприложени[ея]\s+№\s*(\d+)")
_ANNEX_HEAD_RE = re.compile(r"^Приложение\s*№\s*(\d+)\b")


@dataclass
class Material:
    """One decree of an issue, with the act it adopts: physical lines ``i0`` to ``i1``."""

    number: int
    date: str
    title: str
    i0: int
    i1: int
    signed: bool
    #: from a transcription checked by hand (data/dvpdf/hand)
    hand: bool = False
    lines: list[str] = field(default_factory=list)
    #: „ks“: a ruling of the Върховен административен съд that annuls provisions (its whole
    #: title in :attr:`title`), from a transcription checked by hand
    kind: str = ""

    @property
    def act(self) -> str:
        """As ДВ's contents name it since 2003: „Постановление № 168 от 16 август 1999 г. за
        приемане на Правилник за прилагане на Закона за ветераните от войните“; a ruling by its
        own title („Решение № 6288 от 31 юли 2001 г. по административно дело № 1062 от 2001
        г.“)."""
        if self.kind == "ks":
            return self.title
        return f"Постановление № {self.number} от {self.date.lower()} г. {self.title}"


def _next_text(raw: list[str], k: int, hi: int) -> int | None:
    for j in range(k + 1, min(hi, k + 8)):
        if raw[j].strip() and not _FURNITURE_RE.match(raw[j].strip()):
            return j
    return None


def starts(raw: list[str]) -> list[int]:
    """The lines that open a material of the issue or a section of it."""
    out: list[int] = []
    for k, x in enumerate(raw):
        s = x.strip()
        if not s:
            continue
        if _NUMBERED_RE.match(s) or _SECTION_RE.match(s) or s.startswith("Поправка."):
            out.append(k)
        elif _ACT_HEAD_RE.match(s):
            j = _next_text(raw, k, len(raw))
            if j is not None and re.match(r"^за\s", raw[j].strip()):
                out.append(k)
        elif _MINISTRY_RE.match(s):
            # a ministry's section: an act's heading within the next few lines
            near = [j for j in range(k + 1, min(len(raw), k + 10)) if raw[j].strip()][:5]
            if any(_ACT_HEAD_RE.match(raw[j].strip()) or _NUMBERED_RE.match(raw[j].strip())
                   for j in near):  # fmt: skip
                out.append(k)
    return out


def materials(raw: list[str]) -> list[Material]:
    """Every decree of the Министерски съвет in an issue's lines (:func:`pre2003.Reader`)."""
    st = starts(raw)
    out: list[Material] = []
    for k in st:
        m = _DECREE_RE.match(raw[k].strip())
        if m is None:
            continue
        j = _next_text(raw, k, len(raw))
        d = _DATE_RE.match(raw[j].strip()) if j is not None else None
        if j is None or d is None:
            continue
        t0 = _next_text(raw, j, len(raw))
        if t0 is None:
            continue
        t1 = t0
        while t1 < min(len(raw), t0 + 12) and not _TITLE_END_RE.match(raw[t1].strip()):
            t1 += 1
        title = normalize_inline(pre._joined(raw, t0, t1 - t0)).strip()
        if not title.startswith("за "):
            continue
        later = [s for s in st if s > k]
        nxt_decree = next((s for s in later if _DECREE_RE.match(raw[s].strip())), len(raw))
        sig = next((i for i in range(k, nxt_decree) if _PM_RE.match(raw[i].strip())), None)
        end = len(raw)
        after = [s for s in later if sig is None or s > sig]
        if after:
            s0 = after[0]
            if (
                sig is not None
                and _ADOPTS_RE.match(title)
                and _ACT_HEAD_RE.match(raw[s0].strip())
                and s0 - sig <= 12
            ):
                # the act the decree adopts, set after its signatures
                after = after[1:]
            end = after[0] if after else len(raw)
        i1 = end - 1
        while i1 > k and (not raw[i1].strip() or _TRAILER_RE.match(raw[i1].strip())
                          or _FURNITURE_RE.match(raw[i1].strip())):  # fmt: skip
            i1 -= 1
        out.append(Material(int(m[1]), d[1], title, k, i1, sig is not None))
    return out


def hand_materials(hand: list[pre.HandText]) -> list[Material]:
    """Decrees transcribed from a scan and checked by hand against its page images."""
    out: list[Material] = []
    for h in hand:
        lines = [x.strip() for x in h.text.splitlines() if x.strip()]
        r = re.match(r"^Решение\s+№\s*(\d+)\s+от\s+(.+?)\s+г\.", h.title)
        if h.kind == "ks" and r is not None:
            # a ВАС ruling: its title, „РЕШИ:“, the operative part, the chair's signature
            out.append(Material(int(r[1]), r[2], h.title, 0, len(lines) - 1,
                                any(re.match(r"^Председател\s*:", x) for x in lines),
                                hand=True, lines=lines, kind="ks"))  # fmt: skip
            continue
        m = _DECREE_RE.match(lines[0]) if lines else None
        d = _DATE_RE.match(lines[1]) if len(lines) > 1 else None
        t = re.match(r"^Постановление\s+№\s*\d+\s+от\s+.+?\s+г\.\s+(за\s.+)$", h.title)
        if m is None or d is None or t is None:
            continue
        mat = Material(int(m[1]), d[1], t[1], 0, len(lines) - 1,
                       any(_PM_RE.match(x) for x in lines), hand=True, lines=lines)  # fmt: skip
        out.append(mat)
    return out


#: the decree's closing lines, which a paragraph read runs on into its last provision
_SIGN_SPLIT_RE = re.compile(
    r"(?<!\bЗа)\s+(?=(?:(?:За\s+)?[Мм]инистър-председател|(?:За\s+)?[Гг]лавен\s+секретар\s+на\s+"
    r"Министерския|Министър\s+на\s+[а-я ]+:)\s*)"
)
_DECREED_RE = re.compile(
    r"^(МИНИСТЕРСКИЯТ\s+СЪВЕТ)\s+П\s?О\s?С\s?Т\s?А\s?Н\s?О\s?В\s?И\s*:\s*(.*)$"
)


_SIGNED_LINE_RE = re.compile(r"^(?:За\s+)?(?:[Гг]лавен\s+секретар|[Мм]инистър)[^:]*:")
_ORNAMENT_TAIL_RE = re.compile(r"(?:\s+[!%$#&\"„“”'*]+)+$")
_CITED_SEC_RE = re.compile(r"^§\s*\d+[а-я]?\s+(?:от|на|и|към|във|в)\s")


def tidy(lines: list[str]) -> list[str]:
    """The decree's lines as ДВ's HTML sets them: „МИНИСТЕРСКИЯТ СЪВЕТ“ / „ПОСТАНОВИ:“, and
    each signature on a line of its own („Член единствен. Приема … Министър-председател:
    Иван Костов“ → two lines). A line that opens on a § cited, not a § of the act („§ 12 от
    преходните и заключителните разпоредби на Закона за пътищата.“, ДВ бр. 98/2000, at a line
    break after „Правилникът се приема на основание“), goes on the line before."""
    out: list[str] = []
    for x in lines:
        if out and _CITED_SEC_RE.match(x) and not re.search(r"[.:;]$", out[-1]):
            out[-1] = f"{out[-1]} {x}"
            continue
        if m := _DECREED_RE.match(x):
            out += [m[1], "ПОСТАНОВИ:", *([m[2]] if m[2] else [])]
            continue
        if re.match(r"^П\s?О\s?С\s?Т\s?А\s?Н\s?О\s?В\s?И\s*:$", x):
            out.append("ПОСТАНОВИ:")
            continue
        out += [y for y in _SIGN_SPLIT_RE.split(x) if y]
    # the ornament that closes a material, read onto its last signature („… Валентин Коркинов
    # ! „%“, ДВ бр. 86/1996)
    if out and _SIGNED_LINE_RE.match(out[-1]):
        out[-1] = _ORNAMENT_TAIL_RE.sub("", out[-1])
    return out


def text_of(mat: Material, raw: list[str], vocab: set[str]) -> list[str]:
    if mat.hand:
        return list(mat.lines)
    return tidy([pre._GLUED_AND_RE.sub(r"\1 и \2", x)
                 for x in lines_between(raw, mat.i0, mat.i1, vocab)])  # fmt: skip


#: every law name of the census (:func:`murtvi.bulk.regs.names_entry`, ``laws``)
LAWS: frozenset[str] | None = None


def _names(text: str, e: dict[str, Any]) -> list[re.Match[str]]:
    return [m for m in _PPZ_RE.finditer(text) if names_entry(m.group(0), e, laws=LAWS)]


def adopts(mat: Material, e: dict[str, Any]) -> bool:
    """Whether the decree adopts the правилник of entry ``e`` (its decree number too)."""
    if not _ADOPTS_RE.match(mat.title) or not _names(mat.title, e):
        return False
    by = e.get("adoptedBy") or ""
    return not by or by == f"ПМС № {mat.number}/{mat.date[-4:]}"


def amends(mat: Material, lines: list[str], e: dict[str, Any]) -> bool:
    """Whether the decree amends the правилник: by its title, or by a § that names it and
    amends („§ 6. В Правилника за прилагане на Закона за ветераните от войните, приет … се
    правят следните изменения:“, ДВ бр. 112/1999; „§ 4. Думите „…“ се заменят … навсякъде в
    следните актове: … 5. Правилника за прилагане на Закона за опазване на земеделските
    земи …“, ДВ бр. 14/2000)."""
    if mat.kind == "ks":
        k = next((i for i, x in enumerate(lines) if re.match(r"^Р\s?Е\s?Ш\s?И\s*:", x)), None)
        ops = normalize_inline(" ".join(lines[k + 1 :])) if k is not None else ""
        return bool(re.match(r"^Отменя", ops) and _names(ops, e))
    if re.search(r"\b(?:изменение|допълнение|отменяне|отмяна)\b", mat.title) and _names(
        mat.title, e
    ):
        return True
    return any(_names(u, e) and _AMEND_RE.search(u) for u in pre._units(lines))


def check(lines: list[str], *, amending: bool, signed: bool, kind: str = "") -> list[str]:
    """What is wrong with a cut decree (:func:`pre2003.check`, without the chair's line); a
    ruling has its „РЕШИ:“ and its chair's signature."""
    if kind == "ks":
        ok = any(re.match(r"^Р\s?Е\s?Ш\s?И\s*:", x) for x in lines)
        return ([] if ok else ["no „РЕШИ:“"]) + ([] if signed else ["no chair's signature"])
    if not amending:
        # the decree's own provisions, then the act it adopts, each numbered from 1
        k = next((i for i, x in enumerate(lines) if _ACT_HEAD_RE.match(x.strip())), None)
        if k is None:
            return ["the adopted act's heading not found"]
        problems = [p for p in pre.check(lines[:k], amending=True)
                    if "chair" not in p and "no § and no article" not in p]  # fmt: skip
        problems += [p for p in pre.check(lines[k:], amending=False) if "chair" not in p]
    else:
        problems = [p for p in pre.check(lines, amending=True) if "chair" not in p]
    if not signed:
        problems.insert(0, "the Prime Minister's signature not found")
    if not amending:
        named = {int(n) for n in _ANNEX_REF_RE.findall(" ".join(lines))}
        heads = {int(m[1]) for x in lines if (m := _ANNEX_HEAD_RE.match(x))}
        if missing := sorted(named - heads):
            problems.append("annexes named but not in the cut: " + ", ".join(map(str, missing)))
    return problems


def text_path(issue: tuple[int, int], number: int) -> str:
    n, y = issue
    return f"dvpdf/regs/{y}-{n:03d}-pms{number}.txt"


@dataclass
class Result:
    id: str
    short: str
    status: str  # "ok" or "held"
    reason: str | None = None
    base: dict[str, Any] | None = None
    amendments: list[dict[str, Any]] = field(default_factory=list)
    unresolved: list[tuple[int, int]] = field(default_factory=list)
    problems: dict[str, list[str]] = field(default_factory=dict)
    #: issues of its notes explained and not applied (data/bulk/regs-pre2003-explained.yaml)
    explained: list[dict[str, Any]] = field(default_factory=list)


class Cutter:
    """The decrees of the issues a правилник's history notes name, read once each."""

    def __init__(
        self, rd: pre.Reader, explained: dict[str, list[dict[str, Any]]] | None = None
    ) -> None:
        self.rd = rd
        self.texts: dict[str, str] = {}
        #: by short name: issues of a правилник's notes read against ДВ and explained without
        #: being applied, each with the evidence (data/bulk/regs-pre2003-explained.yaml)
        self.explained = explained or {}

    def _hand(self, ip: pre.IssuePdf) -> list[pre.HandText]:
        """The issue's materials transcribed by hand; annexes read by hand to go with the
        text layer's cut (:meth:`annexes`) are not among them."""
        return [h for h in self.rd.hand.get(ip.sha256 or "", []) if h.kind != "annexes"]

    def annexes(self, ip: pre.IssuePdf, mat: Material, lines: list[str]) -> list[str]:
        """The cut with the annexes the issue prints as images (forms) put in, each before
        the first annex of a higher number the text layer gives, or at its end: read by hand
        from the page images (data/dvpdf/hand, kind „annexes“, the decree named in its
        title; ДВ бр. 115/2002, ПМС № 276, приложения № 14, 15, 17 – 20 on pp. 89 – 92)."""
        for h in self.rd.hand.get(ip.sha256 or "", []):
            t = re.match(r"^Постановление\s+№\s*(\d+)\s", h.title)
            if h.kind != "annexes" or t is None or int(t[1]) != mat.number:
                continue
            blocks: list[tuple[int, list[str]]] = []
            for x in (y.strip() for y in h.text.splitlines()):
                if not x:
                    continue
                if (m := _ANNEX_HEAD_RE.match(x)) is not None:
                    blocks.append((int(m[1]), [x]))
                elif blocks:
                    blocks[-1][1].append(x)
            for n, block in blocks:
                heads = [
                    (i, int(m[1])) for i, x in enumerate(lines) if (m := _ANNEX_HEAD_RE.match(x))
                ]
                if (own := next((i for i, k in heads if k == n), None)) is not None:
                    # an annex the layer gives with its body read before its heading (ДВ бр.
                    # 115/2002, приложение № 21 on p. 93: its heading at the page's top right):
                    # the block replaces the layer's heading line, and the body the block
                    # quotes verbatim goes from where the layer put it
                    end = next((i for i, _ in heads if i > own), len(lines))
                    # the longest run of the block's lines the layer has elsewhere, verbatim
                    best = (0, 0, 0)  # length, start in the block, start in the cut
                    for j in range(1, len(block)):
                        for i in (i for i, x in enumerate(lines) if x == block[j]):
                            k = 0
                            while (
                                j + k < len(block)
                                and i + k < len(lines)
                                and not own <= i + k < end
                                and lines[i + k] == block[j + k]
                            ):
                                k += 1  # fmt: skip
                            best = max(best, (k, j, i))
                    if best[0] < 3:
                        continue  # another reading of the layer (the column order is tried)
                    body, run = block[best[1] : best[1] + best[0]], best[2]
                    lines = [*lines[:own], *block, *lines[end:]]
                    if run > own:
                        run += len(block) - (end - own)
                    lines = [*lines[:run], *lines[run + len(body) :]]
                    continue
                at = next((i for i, k in heads if k > n), len(lines))
                lines = [*lines[:at], *block, *lines[at:]]
        return lines

    def decrees(self, ip: pre.IssuePdf, v: int = 0) -> tuple[list[str], set[str], list[Material]]:
        if ip.sha256 and (hand := self._hand(ip)):
            return [], set(), hand_materials(hand)
        raw, vocab, _ = self.rd._get(ip, v)
        return raw, vocab, materials(raw)

    def variants(self, ip: pre.IssuePdf) -> int:
        """pdftotext's reading order, then the column order (:meth:`pre2003.Reader.variants`),
        read only when the first gives a cut that fails its checks."""
        if ip.sha256 and self._hand(ip):
            return 1
        return self.rd.variants(ip)

    def readable(self, ip: pre.IssuePdf) -> bool:
        return ip.error is None and (ip.text_layer or bool(ip.sha256 and self._hand(ip)))

    def keep(
        self, ip: pre.IssuePdf, mat: Material, lines: list[str], *, columns: bool = False
    ) -> dict[str, Any]:
        text = "\n".join(lines) + "\n"
        path = text_path((ip.number, ip.year), mat.number)
        self.texts[path] = text
        spec: dict[str, Any] = {
            "idFileAtt": ip.id_file_att, "sha256": ip.sha256, "year": ip.year,
            "number": ip.number, "date": ip.date, "idObj": ip.id_obj, "text": path,
            "textSha256": sha256_hex(text.encode("utf-8")),
        }  # fmt: skip
        if ip.date < pre.DENOMINATION:
            spec["denominate"] = True
        if mat.hand:
            spec["checked"] = pre.HAND_NOTE
        if columns:
            spec["order"] = "columns"
        return spec

    def build(self, e: dict[str, Any]) -> Result:
        """The base and the amending decrees before 2003 of one правилник за прилагане (an
        entry of data/bulk/regs-wave1.jsonl), or the reason it is held back."""
        res = Result(e["id"], e["short"], "held")
        b = e["base"]
        n, y = b.get("number"), b.get("year")
        if not n or not y:
            res.reason = "promulgation not found in ДВ"
            return res
        ip = self.rd.issue(n, y)
        if not self.readable(ip):
            res.reason = f"base issue бр. {n}/{y}: " + (ip.error or "a scan without a text layer")
            return res
        base = None
        for v in range(self.variants(ip)):
            raw, vocab, mats = self.decrees(ip, v)
            found = [m for m in mats if adopts(m, e)]
            if len(found) != 1:
                res.problems[f"{y}-{n}" + ("c" if v else "")] = [
                    f"{len(found)} decrees adopt it among {len(mats)}",
                    *(m.act[:120] for m in mats)][:12]  # fmt: skip
                continue
            lines = text_of(found[0], raw, vocab)
            if not found[0].hand:
                lines = self.annexes(ip, found[0], lines)
            if probs := check(lines, amending=False, signed=found[0].signed):
                res.problems[f"{y}-{n}" + ("c" if v else "")] = probs
                continue
            base = (found[0], lines, v == 1)
            break
        if base is None:
            res.reason = f"base issue бр. {n}/{y}: no reliable cut (" + "; ".join(
                f"{k}: {v[0]}" for k, v in res.problems.items()) + ")"  # fmt: skip
            return res
        res.problems.clear()
        res.base = {"pdf": self.keep(ip, base[0], base[1], columns=base[2])}
        todo = sorted((tuple(i) for i in e.get("noteIssues") or []), key=lambda i: (i[1], i[0]))
        known = {str(x["issue"]): x for x in self.explained.get(e["short"], [])}
        for an, ay in [i for i in todo if i[1] <= 2002 and (i[1], i[0]) > (y, n)]:
            if (x := known.get(f"{an}/{ay}")) is not None:
                res.explained.append(x)
                continue
            aip = self.rd.issue(an, ay)
            if not self.readable(aip):
                res.unresolved.append((an, ay))
                res.problems[f"{ay}-{an}"] = [aip.error or "a scan without a text layer"]
                continue
            got: list[dict[str, Any]] = []
            for v in range(self.variants(aip)):
                araw, avocab, amats = self.decrees(aip, v)
                bad = False
                for m in amats:
                    if adopts(m, e):
                        continue
                    ls = text_of(m, araw, avocab)
                    if not amends(m, ls, e):
                        continue
                    if probs := check(ls, amending=True, signed=m.signed, kind=m.kind):
                        res.problems[f"{ay}-{an}/{m.number}" + ("c" if v else "")] = probs
                        bad = True
                        continue
                    # the names it gives the act, so that its §§ are read as the act's
                    whole = normalize_inline(" ".join([m.title, *ls]))
                    named = list(dict.fromkeys(
                        re.sub(r"^[Пп]равилник(?:а|ът)?", "Правилника", x.group(0).strip(" ,."))
                        for x in _names(whole, e)))  # fmt: skip
                    short = (f"Решение № {m.number} на ВАС" if m.kind == "ks"
                             else f"ПМС {m.number}/{m.date[-4:]}")  # fmt: skip
                    got.append({"short": short, "act": m.act, "names": named,
                                **({"ks": True} if m.kind == "ks" else {}),
                                "pdf": self.keep(aip, m, ls, columns=v == 1)})  # fmt: skip
                if got and not bad:
                    break
                if v + 1 < self.variants(aip):
                    got = []  # the column order, read anew
            if not got:
                res.unresolved.append((an, ay))
                res.problems.setdefault(f"{ay}-{an}", ["no decree amends it"])
                continue
            res.amendments += got
        if res.unresolved:
            res.reason = "amending issues before 2003 not read: " + ", ".join(
                f"бр. {a}/{b}" for a, b in res.unresolved
            )
            return res
        res.status = "ok"
        return res


def write(results: list[Result], cutter: Cutter, root: Path, manifest: Path) -> None:
    """The cut texts under ``root`` (data/dvpdf/regs) and the manifest."""
    used = {s["text"] for r in results if r.status == "ok"
            for s in [r.base["pdf"] if r.base else None, *(a["pdf"] for a in r.amendments)]
            if s}  # fmt: skip
    d = root / "dvpdf" / "regs"
    d.mkdir(parents=True, exist_ok=True)
    for old in d.glob("*.txt"):
        if f"dvpdf/regs/{old.name}" not in used:
            old.unlink()
    for p in sorted(used):
        (root / p).write_text(cutter.texts[p], encoding="utf-8")
    rows = {}
    for r in results:
        x = asdict(r)
        x["unresolved"] = [list(i) for i in r.unresolved]
        if r.status != "ok":
            x.pop("base")
            x.pop("amendments")
        rows[r.id] = x
    issues = {f"{p.year}-{p.number}": asdict(p) for p in cutter.rd.pdfs.values()}
    for v in issues.values():
        v.pop("blocks", None)
    doc = {
        "about": (
            "Правилници за прилагане promulgated before 2003, cut from the ДВ issue PDFs by "
            "murtvi.bulk regs-pre2003 (the decree cutter, docs/research-regulations.md „Wave 1c“). "
            "Not checked by a person, except the texts marked checked."
        ),
        "acts": rows,
        "issues": issues,
    }
    manifest.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def load(manifest: Path) -> dict[str, dict[str, Any]]:
    if not manifest.exists():
        return {}
    return dict(json.loads(manifest.read_text(encoding="utf-8")).get("acts") or {})


__all__ = ["Cutter", "Material", "Result", "adopts", "amends", "check", "hand_materials",
           "load", "materials", "starts", "write"]  # fmt: skip
