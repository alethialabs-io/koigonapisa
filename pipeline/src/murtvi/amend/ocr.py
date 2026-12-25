# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""OCR damage in the instructions of an amending act read from a scan, repaired from context.

ДВ бр. 26/2001 (ЗИД на ЗВСВГЗГФ), as OCR reads it: „Вчл. 3 се правят …“, „В чл. Шал. 4 се
изменя така:“, „Създават се нови ал. Ши 12:“ over „(11) …“ and „(12) …“, „Създава се чл. За:“
over „Чл. 1За. …“. Each repair is made only where the text around it settles it:

* a preposition glued to a designator („Вчл. 3“, „Вал. 7“, „вт. 1“) is set apart; no Bulgarian
  word is spelled so;
* in a designator's number, „Ш“ is „11“ and „|“ is „1“, and a „З“ among digits is „3“ („1За“ is
  „13а“); a lone „За“ is left alone (it is also a word);
* an instruction that creates units whose designators OCR garbled takes them from the new
  text it quotes, when that text numbers as many units as the instruction names.

Anything else is left as read: the step fails and says so, as the rules want.
"""

from __future__ import annotations

import re

#: „Вчл. 3“, „Вал. 7“, „вт. 1“, „В§ 3“: „В“/„в“ glued to a designator
_GLUED_RE = re.compile(r"(?<![А-Яа-яA-Za-z])([Вв])(чл\.|ал\.|т\.|§)(?=\s*[\dШЗ|])")
#: a designator's number as OCR spells it, after its keyword: digits with „Ш“ (11), „|“ (1)
#: or „З“ (3) among them, a letter suffix
_NUM_RE = re.compile(
    r"((?:[Чч]л|ал|т)\.\s|§\s)((?=[\dШ|З]*[\d|Ш])[\dШ|З]+)(?=[а-я]?(?:[\s,.;:]|$))"
)
#: „ал. Ши 12“: „11 и 12“
_SHI_RE = re.compile(r"((?:чл|ал|т)\.\s)Ши(?=\s+\d)")
#: „чл. Шал. 4“: „Ш“ glued to the next designator
_GLUED_NEXT_RE = re.compile(r"(?<=чл\.\s)Ш(?=ал\.)")
_CREATE_RE = re.compile(
    r"(?P<head>[Сс]ъздава(?:т)?\s+се\s+(?:нов[аи]?\s+)?(?P<kw>ал\.|чл\.|т\.)\s*)"
    r"(?P<list>[^:„]+?)(?P<tail>\s*:\s*)$"
)
_PAYLOAD_NUM = {
    "ал.": re.compile(r"^„?\((\d+[а-я]?)\)"),
    "т.": re.compile(r"^„?(\d+[а-я]?)\."),
    "чл.": re.compile(r"^„?Чл\.\s*([\dЗ]+[а-я]?)\."),
}


def _digits(tok: str) -> str:
    """„Ш“ → „11“, „|“ → „1“, „З“ → „3“ in a number that has a digit or „Ш“ in it."""
    return tok.replace("Ш", "11").replace("|", "1").replace("З", "3")


def _clean(tok: str) -> bool:
    return re.fullmatch(r"\d+[а-я]?", tok) is not None


#: the issue's price, printed on its first page, run into a provision by the text layer: „…
#: или чрез Цена 10 лв. злоупотреба с власт“ (ДВ бр. 40/1995, § 2 on ЗВСВОНИ), „… в
#: „Държавен вестник“. Цена 10 лв.“ (бр. 20/1995, § 3)
_PRICE_IN_RE = re.compile(r"(?<=[а-я,])\s+Цена\s+\d+(?:,\d\d)?\s+лв\.\s+(?=[а-я])")
_PRICE_END_RE = re.compile(r"(?<=[.“”])\s+Цена\s+\d+(?:,\d\d)?\s+лв\.\s*$")
#: "§ 5. Член 9 се изменя така: Цена 10 лв. „Чл. 9. (1) …" (ДВ бр. 65/1995, ЗМСМА): the price
#: between an instruction and its new text
_PRICE_COLON_RE = re.compile(r"(?<=:)\s+Цена\s+\d+(?:,\d\d)?\s+лв\.\s+(?=„)")


def repair_line(line: str) -> str:
    out = _PRICE_END_RE.sub("", _PRICE_IN_RE.sub(" ", _PRICE_COLON_RE.sub(" ", line)))
    out = _GLUED_RE.sub(r"\1 \2", out)
    out = _GLUED_NEXT_RE.sub("11, ", out)
    out = _SHI_RE.sub(r"\g<1>11 и", out)
    return _NUM_RE.sub(lambda m: m.group(1) + _digits(m.group(2)), out)


#: a § sign OCR read as „5“, „6“ or „8“: „5 6. Член 16 се изменя така:“, „58. В
#: преходните …“, „810. Поземлените комисии …“ (ДВ бр. 26/2001); taken as § N only when N is
#: the number the act's own §§ have reached
_SEC_SIGN_RE = re.compile(r"(?:(?<=^)|(?<=[.;:“”]\s))[568]\s?(\d{1,3})\.\s*(?=[А-Я„])")
_SEC_RE = re.compile(r"^§\s*(\d+)\.")
_DESIGNATOR_BEFORE_RE = re.compile(r"(?:\b[Чч]л|\bал|\bт|§)\.\s*$")


def _sections(lines: list[str]) -> list[str]:
    """§ signs OCR lost, put back where the numbering of the act's §§ calls for them."""
    out: list[str] = []
    last = 0
    for ln in lines:
        rest = ln
        while True:
            if (m := _SEC_RE.match(rest)) is not None:
                last = int(m.group(1))
            hit = next(
                (h for h in _SEC_SIGN_RE.finditer(rest)
                 if int(h.group(1)) == last + 1
                 # an article's number, not a § sign: „Чл. 58. Дейностите …“ after „§ 7.
                 # Създава се глава шеста:“ (ДВ бр. 42/2001, ПМС № 101/2001 on the ППЗП)
                 and not _DESIGNATOR_BEFORE_RE.search(rest[: h.start()])),
                None,
            )  # fmt: skip
            if hit is None or last == 0:
                out.append(rest)
                break
            head = rest[: hit.start()].rstrip()
            if head:
                out.append(head)
            rest = f"§ {hit.group(1)}. " + rest[hit.end() :]
            last = int(hit.group(1))
    return out


#: „Досегашните ал. 10 и 11 стават съответно ал. Зи 14.“ (ДВ бр. 26/2001): a renumbering of
#: two consecutive units whose first new number OCR garbled
_PAIR_RE = re.compile(
    r"(?P<kw>ал\.|т\.|чл\.)\s*(?P<a>\d+)\s+и\s+(?P<b>\d+)\s+стават\s+съответно\s+"
    r"(?P<kw2>ал\.|т\.|чл\.)\s*(?P<x>[\dШЗ|]+)\s*и\s+(?P<d>\d+)"
)


def _pair(m: re.Match[str]) -> str:
    """The new numbers keep the old ones' order and step: 10 and 11 become 13 and 14. The
    garbled one is taken only when what OCR kept of it ends that number („З“ for 13)."""
    a, b, d = int(m.group("a")), int(m.group("b")), int(m.group("d"))
    x = _digits(m.group("x").replace("и", ""))
    want = str(d - (b - a))
    if not x or not want.endswith(x) or x == want:
        return m.group(0)
    # „Зи 14“, or „3 и 14“ once the glue is undone: a pair whose step is not the old pair's
    # lost the leading digit of its first number
    return m.group(0)[: m.start("x") - m.start()] + f"{want} и {d}"


#: „В допълнителната разпоредба се правят …: … 2. В 1 се правят …“: a zone in the singular has
#: one §, § 1; OCR lost its sign
_SOLE_ZONE_RE = re.compile(
    r"\b[Вв]\s+(?:допълнителната|преходната|заключителната)\s+разпоредба\s+се\s+правят"
)
_BARE_ONE_RE = re.compile(r"^(\d+\.\s+)В\s+1\s+(?=се\s+(?:правят|изменя|създава))")
#: „а) … ; 0) създава се т. 9“: the буква after „а)“ OCR read as „0)“
_LETTER_B_RE = re.compile(r"(?<=[;.]\s)0\)(?=\s)")


def repair(lines: list[str]) -> list[str]:
    """The lines of an amending act read by OCR, with the damage above repaired."""
    out = [_PAIR_RE.sub(_pair, repair_line(x)) for x in _sections(lines)]
    sole = False
    for i, ln in enumerate(out):
        if ln.startswith("§"):
            sole = _SOLE_ZONE_RE.search(ln) is not None
        elif sole:
            out[i] = _BARE_ONE_RE.sub(r"\1В § 1 ", ln)
        if re.search(r"(?:^|\s)а\)\s", out[i]):
            out[i] = _LETTER_B_RE.sub("б)", out[i])
    for i, ln in enumerate(out):
        m = _CREATE_RE.search(ln)
        if m is None:
            continue
        names = [t for t in re.split(r"\s*(?:,|\bи\b|–|-)\s*", m.group("list").strip()) if t]
        if all(_clean(t) for t in names):
            continue
        pat = _PAYLOAD_NUM[m.group("kw")]
        found: list[str] = []
        for nxt in out[i + 1 : i + 1 + 40]:
            if (mm := pat.match(nxt)) is None:
                if found and not nxt.startswith(("„", "(")) and re.match(r"^\d+\.|^§", nxt):
                    break
                continue
            found.append(_digits(mm.group(1)))
        kept = [_digits(t) for t in names]
        if (
            len(found) == len(names)
            and all(_clean(t) for t in found)
            # what OCR kept of each number ends the number the new text gives it
            and all(f.endswith(k) for f, k in zip(found, kept, strict=True))
        ):
            new = " и ".join([", ".join(found[:-1]), found[-1]]) if len(found) > 1 else found[0]
            out[i] = ln[: m.start("list")] + new + ln[m.end("list") :]
    return out


__all__ = ["repair", "repair_line"]
