# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Constitutional Court rulings as published in ДВ: which units of an act they void.

A ruling's operative part follows "РЕШИ:" and ends before the signatures or a
dissenting opinion. Only its "Обявява за противоконституцион…" sentences change the
law. One sentence can name several acts, each list of provisions followed by the
act it belongs to::

    Обявява за противоконституционни разпоредбите на чл. 19, чл. 20 … от Закона за
    медиацията (обн., …) и на чл. 78а, чл. 140а … от Гражданския процесуален кодекс
    (обн., …).

The provisions listed before *our* act's name are voided (Конституция чл. 151,
ал. 2: from three days after the ruling's promulgation, the ЗНА default the engine
already applies). A provision voided only in part ("в частта …", "думите …",
"изречение второ") is not a whole unit. When the ruling quotes the voided words of a
single provision ("чл. 189з … в частта „28 и“"), they are struck (``delete-words``,
note ``ks-voided-words``) and the rest of the provision stays in force; anything else
(a sentence, a part described in prose, several provisions sharing one quote) is
reported as ``unparsed`` and never applied silently. The qualifier may come before the
act's name or after it ("чл. 240а, ал. 7 от Наказателния кодекс (обн. …) в частта …").
Rulings that reject a petition ("Отхвърля искането …") change nothing.

A ruling of the Supreme Administrative Court that annuls provisions of a regulation
("Отменя разпоредбата на чл. 87а … от Правилника …") is read the same way. It takes
effect when the ruling becomes final (АПК чл. 194), before ДВ publishes it; the export dates
it on the day of publication, the latest such day ДВ gives.
"""

from __future__ import annotations

import re
from typing import Any

from murtvi.amend.engine import is_prefix
from murtvi.legal.alphabet import BG_ALPHABET
from murtvi.parse.amending import AmendOp, _citations, _expand
from murtvi.parse.normalize import normalize_inline

_OPERATIVE_RE = re.compile(
    # „Р Е Ш И :“ as ДВ sets it letter-spaced (бр. 8/1999)
    r"\bР\s?Е\s?Ш\s?И\s*:(?P<body>.*?)(?=Решението\s+е\s+подписано|Председател\s*:|ОСОБЕНО\s+МНЕНИЕ|$)",
    re.S,
)
_VOIDS_RE = re.compile(
    # „Установява противоконституционност на чл. 75, т. 5 и 6 от Закона за българските
    # лични документи …“ (КС Решение № 2/2011, ДВ бр. 32/2011): the older formula
    r"(?:Обявява\s+за\s+противоконституцион\w*|Установява\s+противоконституционност\w*\s+на|"
    r"Отменя(?=\s+(?:разпоредб|чл\.|§)))\s+"
    r"(?P<what>.*?)(?=Обявява|Установява|Отхвърля|Отменя|Прекратява|Оставя|"
    r"Решението\s+(?:може|подлежи|е\s+подписано)|$)",
    re.S,
)
#: A ruling of the Supreme Administrative Court on a regulation ("Решение № 10037 от 1
#: юли 2019 г. по административно дело № 10108 от 2017 г.", ДВ бр. 57/2020): "Отменя
#: разпоредбата на чл. 87а … от Правилника …" annuls the provision (АПК чл. 193, ал. 1).
_VAS_RE = re.compile(r"по\s+административно\s+дело\s+№")


def is_vas_ruling(lines: list[str]) -> bool:
    """A ВАС ruling, by its title line (a КС ruling is "по конституционно дело")."""
    return any(_VAS_RE.search(x) for x in lines[:3])


#: "… от Закона за медиацията и на чл. 78а …": where the previous act's list ends.
_OTHER_ACT_RE = re.compile(r"\s+(?:от|на)\s+(?:Закона|Кодекса|[А-Я][а-я]+ия\s)[^,;]*?\s+и\s+на\s+")
_PART_RE = re.compile(r"в\s+частта|думите|думата|изречение|текста\s+„", re.I)


#: "/обн. ДВ бр. 53 от 2014 г., посл. доп. …/": the court's older rulings put the
#: promulgation between slashes, not parentheses.
_SLASH_NOTE_RE = re.compile(r"/\s*(?:обн|ДВ|посл|изм)[^/]*/")


def _strip_parens(text: str) -> str:
    text = _SLASH_NOTE_RE.sub("", text)
    out, depth = [], 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")" and depth:
            depth -= 1
        elif depth == 0:
            out.append(ch)
    return "".join(out)


#: A designator voided only in part: "ал. 3 в частта „…“", "чл. 280, ал. 1 в частта
#: относно думата „съществен“", "чл. 5, изречение второ".
_PARTIAL_RE = re.compile(
    # "чл. 251г1, ал. 1, изречение второ" (КС Решение № 15/2020, ДВ бр. 101/2020, ЗЕС): an
    # article suffixed by a letter and a figure (precision round 12)
    r"(?:,\s*)?(?P<d>(?:чл\.|ал\.|т\.|§)\s*\d+(?:[а-я]\d*)?(?:\s+и\s+\d+[а-я]?)?)"
    r"(?P<p>(?:,?\s+(?:изр\.|изречение)\s+\w+)?\s+(?:в\s+частта\s*(?:относно\s+\S+\s*)?"
    r"|относно\s+(?:думата|думите)\s*)„[^“]*“"
    r"|,?\s+(?:изр\.|изречение)\s+\w+)"
)
_ART_RE = re.compile(r"(?:чл\.|§)\s*\d+(?:[а-я]\d*)?")


def _rank(designator: str) -> int:
    """чл./§ 0, ал. 1, т. 2: the level of a designator ("ал. 3")."""
    m = re.match(r"\s*(чл\.|§|ал\.|т\.)", designator)
    return {"чл.": 0, "§": 0, "ал.": 1, "т.": 2}[m.group(1)] if m else 9


#: The designators right before a partial one ("чл. 178, ал. 3, " before "т. 5").
_LEAD_RE = re.compile(
    r"(?P<chain>(?:чл\.|§)\s*\d+(?:[а-я]\d*)?(?:\s*,\s*(?:ал\.|т\.)\s*\d+[а-я]?)*?)\s*,\s*$"
)
#: The qualifier after the act's name: "… от Наказателния кодекс в частта „и когато …“",
#: "… относно думите „…“"; group ``q`` is the quoted phrase, if quoted.
_TRAILING_PART_RE = re.compile(
    r"\s*,?\s*(?:в\s+частта(?:\s+(?:ѝ|му|им))?(?:\s*,?\s*относно\s+(?:думата|думите))?"
    r"|относно\s+(?:думата|думите))\s*(?:„(?P<q>[^“”]*)[“”])?"
)
#: "в частта „X“" (optionally "относно думата") with nothing else: the words X.
_QUOTED_PART_RE = re.compile(
    r"(?:,?\s+(?:изр\.|изречение)\s+(?P<s>\w+))?"
    r"\s+(?:в\s+частта(?:\s+(?:ѝ|му|им))?\s*(?:относно\s+(?:думата|думите)\s*)?"
    r"|относно\s+(?:думата|думите)\s*)„(?P<q>[^“”]*)[“”]\s*$"
)


#: "… от Закона за държавната собственост, и чл. 27 …": the end of another act's list
#: inside a chunk; our provisions follow it.
_ACT_MENTION_RE = re.compile(
    r"\s(?:от|на)\s+(?:Закона|Закон|Кодекса|Правилника|Наредбата|Наредба|Конституцията"
    r"|[А-Я][а-я-]+(?:ия|ния|ския|ата)\s+(?:процесуален\s+)?кодекс)\b"
)
#: "… изменен с § 3 от Закона за изменение и допълнение на <our act>": a description of
#: how our provision came about, not a voiding of the amending act.
_HOW_MADE_RE = re.compile(
    r"(?:създаден|изменен|отменен)\w*\s+с\s+§\s*\d+[а-я]?(?:,\s*т\.\s*\d+)?"
    r"(?:,\s*б\.\s*„?[а-я]“?)?\s+от\s+(?:преходните\s+и\s+заключителните\s+разпоредби\s+на\s+)?"
    r"Закона\s+за\s+(?:изменение|допълнение)(?:\s+и\s+(?:изменение|допълнение))?$",
    re.I,
)
#: "… с които е изменена разпоредбата на чл. 169, ал. 4 …": the ruling voids provisions
#: of another (amending) act; ours are only named as what they changed.
_WHICH_RE = re.compile(r"\bс\s+(?:които|който|която|което)\b")
#: "изразът „…“ от разпоредбата на чл. 3, ал. 2": the quoted words come first.
_PHRASE_FIRST_RE = re.compile(
    r"^\s*(?:изразът|израза|думите|думата|текстът|текста)\s*„(?P<q>[^“”]*)[“”]\s+"
    r"(?:от|в)\s+(?:разпоредбата\s+на\s+)?"
)
#: Partial voiding of several provisions at once, or by several quotes: never guessed.
_MANY_PARTS_RE = re.compile(r"в\s+частите|във\s+всяка\s+от|[“”]\s*(?:,|и)\s*„")
#: "ал. 3 на чл. 55": written the other way round.
_INVERTED_RE = re.compile(r"\b((?:ал\.|т\.)\s*\d+[а-я]?)\s+на\s+(чл\.\s*\d+[а-я]?)")


def _letter_ranges(text: str) -> tuple[str, bool]:
    """ "чл. 250а – чл. 250е" → "чл. 250а, чл. 250б, … чл. 250е" (the units between share
    the number and take the letters in order). A range across й, ъ or ь, or across
    numbers, cannot be read without the act: the second value says so."""
    ambiguous = False

    def one(m: re.Match[str]) -> str:
        nonlocal ambiguous
        n, a, b = m.group("n"), m.group("a"), m.group("b")
        i, j = BG_ALPHABET.find(a), BG_ALPHABET.find(b)
        letters = BG_ALPHABET[i : j + 1]
        if i < 0 or j <= i or set(letters) & set("йъь"):
            ambiguous = True
            return m.group(0)
        return ", ".join(f"чл. {n}{x}" for x in letters)

    out = re.sub(
        r"чл\.\s*(?P<n>\d+)(?P<a>[а-я])\s*[-–—]\s*(?:чл\.\s*)?(?P=n)(?P<b>[а-я])(?![а-я])",
        one,
        text,
    )
    if re.search(r"чл\.\s*\d+[а-я]?\s*[-–—]\s*(?:чл\.\s*)?\d+[а-я]", out):
        ambiguous = True
    return out, ambiguous


def _partial_op(
    k: int, raw: str, targets: list[Any], phrase: str | None, sentence: str | None = None
) -> list[AmendOp]:
    """Words quoted by the ruling are struck from each provision it names with them
    ("чл. 164, ал. 3 и 6 в частта „съдия или прокурор, който“", КС Решение № 10/2011),
    within the sentence it names ("чл. 28, ал. 1, изречение първо относно думите „…“",
    КС Решение № 6/2021); the engine checks the words are there. Any other partial
    voiding is logged, not guessed."""
    if phrase or sentence:
        # a sentence with no words quoted is voided whole (КС Решение № 13/2021: "чл. 64,
        # ал. 2, изречение второ" of НПК)
        return [AmendOp(kind="delete-words", unit=f"т. {k}", raw=raw, targets=[t], old=phrase,
                        note="ks-voided-words", sentence=sentence)
                for t in targets]  # fmt: skip
    return [AmendOp(kind="unparsed", unit=f"т. {k}", raw=raw, targets=targets,
                    note="partial unconstitutionality")]  # fmt: skip


def _split_partial(chunk: str) -> tuple[str, list[tuple[str, str | None, str | None]]]:
    """The chunk without its partially voided designators, and those designators as
    stand-alone citations ("чл. 217, ал. 3") with the quoted words, if that is all the
    qualifier says. When the partial designator is the only
    one under its article ("чл. 280, ал. 1 в частта …"), the article goes with it."""
    parts: list[tuple[str, str | None, str | None]] = []
    cuts: list[tuple[int, int]] = []
    for m in _PARTIAL_RE.finditer(chunk):
        d, start = m.group("d"), m.start()
        if not d.startswith(("чл.", "§")):
            # "чл. 178, ал. 3, т. 5 в частта …": the designator directly before carries
            # the path down to it (article and paragraph), and goes with it
            if lead := _LEAD_RE.search(chunk, 0, m.start("d")):
                # only the levels above it: in "чл. 217, ал. 2, ал. 3 в частта …" the
                # sibling ал. 2 stays voided whole
                segs = [x.strip() for x in lead.group("chain").split(",")]
                keep: list[str] = []
                for x in segs:
                    if _rank(x) >= _rank(d):
                        break
                    keep.append(x)
                d = ", ".join([*keep, d])
                if len(keep) == len(segs):
                    start = lead.start()
            elif arts := list(_ART_RE.finditer(chunk, 0, m.start("d"))):
                d = f"{arts[-1].group(0)}, {d}"
        q = _QUOTED_PART_RE.match(m.group("p"))
        sent = q.group("s").lower() if q and q.group("s") else None
        if q is None and (ms := re.fullmatch(r",?\s+(?:изр\.|изречение)\s+(\w+)", m.group("p"))):
            sent = ms.group(1).lower()  # "чл. 64, ал. 2, изречение второ": the sentence
        parts.append((d, q.group("q") if q else None, sent))
        cuts.append((start, m.end()))
    whole = chunk
    for a, b in reversed(cuts):
        whole = whole[:a] + whole[b:]
    whole = re.sub(r",\s*(?=и\s)", " ", whole)
    return whole, parts


#: "Обявява за противоконституционни следните разпоредби от Закона за администрацията (ДВ,
#: бр. 130 от 1998 г.): – чл. 20, ал. 6 в частта ѝ относно думите „…“; – чл. 29, ал. 5, и –
#: § 1 от преходните и заключителните разпоредби." (КС, Решение № 2/1999, ДВ бр. 8/1999):
#: the act first, then its provisions in a dashed list
_LISTED_RE = re.compile(
    r"Обявява\s+за\s+противоконституцион\w*\s+следните\s+разпоредби\s+(?:от|на)\s+"
    r"(?P<act>[^():]+?)\s*(?:\([^()]*\))?\s*:\s*(?P<items>[–—-].*?)"
    r"(?=\s+(?:Обявява|Отхвърля|Отменя|Прекратява|Оставя)\b|$)",
    re.S,
)


def _one_by_one(text: str) -> str:
    """A dashed list of an act's provisions (:data:`_LISTED_RE`) as one voiding each, the
    act named after each provision and its qualifier after the act, as rulings write it."""

    def each(m: re.Match[str]) -> str:
        out = []
        for part in re.split(r"\s*[–—-]\s*(?=чл\.|§|ал\.)", m["items"]):
            item = re.sub(r"[;.,]?\s*(?:,\s*)?(?:и)?\s*$", "", part.strip(" –—-")).strip()
            if not item:
                continue
            q = re.search(r"\s+(?:в\s+частта|относно\s+думат?[аи])", item)
            what, qual = (item[: q.start()], item[q.start() :]) if q else (item, "")
            out.append(f"Обявява за противоконституционни {what} от {m['act']}{qual}.")
        return " ".join(out)

    return _LISTED_RE.sub(each, text)


#: "3. Параграф 1, т. 1, буква „а“ от преходните и заключителните разпоредби в частта, с
#: която към чл. 2, ал. 1 от Закона за възстановяване собствеността … се добавя „по Закона за
#: конфискуване … бр. 62 от 1988 г.)." (КС Решение № 4/1998, ДВ бр. 30/1998, on the ЗОСОИ):
#: the words another act added to a unit of ours; the quote may close only with the point
_ADDED_RE = re.compile(
    r"в\s+частта,?\s+с\s+която\s+към\s+(?P<unit>(?:чл\.|§)[^„]*?)\s+от\s+(?P<act>[^„]+?)\s+"
    r"се\s+(?:добавя|добавят|създава)\s+(?:думите\s+|текстът\s+)?„(?P<q>.*?)(?:“|(?=\.?\s+\d+\.\s)"
    r"|(?=\.?\s*$))",
    re.S,
)


def _added_to_ours(what: str, names: list[str], k: int) -> list[AmendOp]:
    """The words a ruling voids where another act, in the part voided, added them to a unit
    of ours (:data:`_ADDED_RE`): struck from it (``delete-words``, note
    ``ks-voided-words``). Empty when the ruling's provisions are ours or no such part is
    named."""
    out: list[AmendOp] = []
    for m in _ADDED_RE.finditer(what):
        act = " ".join(m["act"].split())
        if not any(act.startswith(n) for n in names):
            continue
        targets = _expand(_citations(m["unit"]))
        words = m["q"].strip()
        if words.endswith(".") and words.count("(") == words.count(")"):
            words = words[:-1].rstrip()
        if len(targets) != 1 or not words:
            continue
        out.append(AmendOp(kind="delete-words", unit=f"т. {k}", raw=f"Обявява за "
                           f"противоконституционна частта, с която към {m['unit'].strip()} от "
                           f"{act} се добавя „{words}“", targets=targets, old=words,
                           note="ks-voided-words"))  # fmt: skip
    return out


def ks_ops(lines: list[str], names: list[str]) -> list[AmendOp]:
    """Ops (``repeal`` with note ``ks-voided``, or ``unparsed``) that the ruling in
    ``lines`` imposes on the act called by any of ``names`` (genitive forms)."""
    text = _one_by_one(normalize_inline(" ".join(lines)))
    m = _OPERATIVE_RE.search(text)
    if m is None:
        return []
    ops: list[AmendOp] = []
    for k, v in enumerate(_VOIDS_RE.finditer(m.group("body")), start=1):
        if added := _added_to_ours(v.group("what"), names, k):
            # provisions of another act, one of which put words into ours: those words go
            ops += added
            continue
        what = _strip_parens(v.group("what"))
        if mw := re.search(r"\bв\s+(?:редакцията|редакция)\s+(?:след|преди|с|по)\b", what):
            # "чл. 84а, ал. 1, т. 1 … в редакция след промените, осъществени с § 14 …" (КС
            # Решение № 3/2019, ДВ бр. 23/2019, ЗДСл): one wording of the units voided, the
            # earlier one stays; the units are not voided whole (logged, not applied)
            names_hit = next((n for n in names if n in what), None)
            if names_hit is not None:
                targets = _expand(_citations(what[: mw.start()]))
                ops.append(AmendOp(kind="unparsed", unit=f"т. {k}",
                                   raw=f"Обявява за противоконституционни {what.strip()}",
                                   targets=targets, note="voids a wording"))  # fmt: skip
            continue
        # one list of provisions per act: "… от <act>" ends it
        for am in re.finditer(r"\s+(?:от|на)\s+(?=[А-Я])", what):
            tail = what[am.end() :]
            name = next((n for n in names if tail.startswith(n)), None)
            if name is None:
                continue
            before = what[: am.start()]
            if _HOW_MADE_RE.search(before):
                continue  # "изменен с § 3 от Закона за изменение … на <our act>"
            if re.search(
                r"разпоредби\s+(?:на|от)\s+Закона\s+за\s+(?:изменение|допълнение)", before[-90:]
            ):
                continue  # a transitional provision of the amending act, not of ours
            if re.fullmatch(
                r"\s*Закона\s+за\s+(?:изменение|допълнение)(?:\s+и\s+(?:изменение|допълнение))?",
                before,
            ):
                # "Обявява за противоконституционен Закона за изменение на Закона за
                # Националния архивен фонд (обн., ДВ, бр. 103 от 2009 г. …)" (КС, ДВ бр.
                # 43/2010): the whole amending law
                ops.append(AmendOp(kind="unparsed", unit=f"т. {k}",
                                   raw=f"Обявява за противоконституционен {what.strip()}",
                                   note="voids an amending law"))  # fmt: skip
                continue
            if re.search(r"(?:изменение|допълнение)$", before):
                # "§ 1 от Закона за изменение … на <our act>": voiding an amendment revives
                # the text it changed; the engine cannot replay that, so it is logged
                ops.append(AmendOp(kind="unparsed", unit=f"т. {k}",
                                   raw=f"Обявява за противоконституционна {what.strip()}",
                                   note="voids an amending provision"))  # fmt: skip
                continue
            # the qualifier may follow the act's name directly or after a clause about how
            # the provision was made ("…, създадена с § 3, т. 4 от …, относно думите „…“"),
            # but never past the next provision
            seg_end = re.search(
                r"(?:;|\s(?:и\s+)?(?:на\s+)?(?:чл\.|Член|член|§)\s*\d)",
                what[am.end() + len(name) :],
            )
            seg = what[
                am.end() + len(name) : am.end()
                + len(name)
                + (seg_end.start() if seg_end else len(what))
            ]
            after = _TRAILING_PART_RE.match(seg) or (
                _TRAILING_PART_RE.search(seg)
                if re.match(r"\s*,\s*(?:създаден|изменен)", seg)
                else None
            )
            chunk = what[: am.start()]
            # the provisions of our act follow the previous act's name ("… и на чл. 78а")
            chunk = _OTHER_ACT_RE.split(chunk)[-1]
            # quoted words may name acts too („… чл. 15 от Закона за защита на конкуренцията“)
            masked = re.sub(r"„[^“”]*[“”]", lambda q: "_" * len(q.group(0)), chunk)
            if mentions := list(_ACT_MENTION_RE.finditer(masked)):
                # "… от Закона за държавната собственост, и чл. 27, ал. 1": ours start at
                # the first designator after the other act's name
                rest = chunk[mentions[-1].end() :]
                if _WHICH_RE.search(rest):
                    ops.append(AmendOp(kind="unparsed", unit=f"т. {k}",
                                       raw=f"Обявява за противоконституционна {what.strip()}",
                                       targets=_expand(_citations(rest)),
                                       note="voids an amending provision"))  # fmt: skip
                    continue
                lead = re.search(r"(?:,\s*|\s+и\s+)(?:на\s+)?(?=(?:чл\.|член|§))", rest)
                chunk = rest[lead.end() :] if lead else ""
            chunk = _INVERTED_RE.sub(r"\2, \1", chunk)
            chunk = re.sub(r",?\s*(?:създаден|изменен)\w*\s+с\s+§.*$", "", chunk)
            chunk, ranged = _letter_ranges(chunk)
            phrase_first = _PHRASE_FIRST_RE.match(chunk)
            if phrase_first:
                chunk = chunk[phrase_first.end() :]
            raw = f"Обявява за противоконституционни {chunk.strip()} от {name}"
            if (
                ranged
                or _MANY_PARTS_RE.search(chunk)
                or (after is not None and _MANY_PARTS_RE.search(after.group(0)))
            ):
                if targets := _expand(_citations(chunk)):
                    ops.append(AmendOp(kind="unparsed", unit=f"т. {k}", raw=raw, targets=targets,
                                       note="partial unconstitutionality"))  # fmt: skip
                continue
            if phrase_first:
                if targets := _expand(_citations(chunk)):
                    ops += _partial_op(k, raw, targets, phrase_first.group("q"))
                continue
            whole, partial = _split_partial(chunk)
            parts = [(t, q, sent) for d, q, sent in partial for t in [_expand(_citations(d))] if t]
            wt = _expand(_citations(whole))
            if any(is_prefix(w, t) for w in wt for pt, _, _ in parts for t in pt):
                # a unit voided whole and in part at once ("чл. 251 в, ал. 2, изречение
                # второ" leaves "чл. 251" behind): the chunk was not split right
                for t in [wt, *(pt for pt, _, _ in parts)]:
                    ops.append(AmendOp(kind="unparsed", unit=f"т. {k}", raw=raw, targets=t,
                                       note="partial unconstitutionality"))  # fmt: skip
                continue
            if targets := wt:
                if after is not None:
                    # the qualifier follows the act's name: it covers the whole list
                    q = after.group("q")
                    if _PART_RE.search(whole) or re.search(r"изр\.|изречение", whole):
                        q = None
                    ops += _partial_op(k, raw + after.group(0), targets, q)
                elif _PART_RE.search(whole):
                    ops.append(AmendOp(kind="unparsed", unit=f"т. {k}", raw=raw, targets=targets,
                                       note="partial unconstitutionality"))  # fmt: skip
                else:
                    ops.append(AmendOp(kind="repeal", unit=f"т. {k}", raw=raw, targets=targets,
                                       note="ks-voided"))  # fmt: skip
            for ptargets, q, sent in parts:
                ops += _partial_op(k, raw, ptargets, q, sent)
    return ops


__all__ = ["ks_ops"]
