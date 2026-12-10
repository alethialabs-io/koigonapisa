# SPDX-FileCopyrightText: 2026 Alethia Labs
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
"изречение второ") is not a whole unit: it is reported as ``unparsed`` and never
applied silently. Rulings that reject a petition ("Отхвърля искането …") change
nothing.
"""

from __future__ import annotations

import re

from murtvi.parse.amending import AmendOp, _citations, _expand
from murtvi.parse.normalize import normalize_inline

_OPERATIVE_RE = re.compile(
    r"\bРЕШИ\s*:(?P<body>.*?)(?=Решението\s+е\s+подписано|Председател\s*:|ОСОБЕНО\s+МНЕНИЕ|$)",
    re.S,
)
_VOIDS_RE = re.compile(
    r"Обявява\s+за\s+противоконституцион\w*\s+(?P<what>.*?)(?=Обявява|Отхвърля|Прекратява|$)",
    re.S,
)
#: "… от Закона за медиацията и на чл. 78а …": where the previous act's list ends.
_OTHER_ACT_RE = re.compile(r"\s+(?:от|на)\s+(?:Закона|Кодекса|[А-Я][а-я]+ия\s)[^,;]*?\s+и\s+на\s+")
_PART_RE = re.compile(r"в\s+частта|думите|думата|изречение|текста\s+„", re.I)


def _strip_parens(text: str) -> str:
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
    r"(?:,\s*)?(?P<d>(?:чл\.|ал\.|т\.|§)\s*\d+[а-я]?)"
    r"(?P<p>(?:,?\s+(?:изр\.|изречение)\s+\w+)?\s+в\s+частта\s*(?:относно\s+\S+\s*)?„[^“]*“"
    r"|,?\s+(?:изр\.|изречение)\s+\w+)"
)
_ART_RE = re.compile(r"(?:чл\.|§)\s*\d+[а-я]?")


def _split_partial(chunk: str) -> tuple[str, list[str]]:
    """The chunk without its partially voided designators, and those designators as
    stand-alone citations ("чл. 217, ал. 3"). When the partial designator is the only
    one under its article ("чл. 280, ал. 1 в частта …"), the article goes with it."""
    parts: list[str] = []
    cuts: list[tuple[int, int]] = []
    for m in _PARTIAL_RE.finditer(chunk):
        d, start = m.group("d"), m.start()
        if not d.startswith(("чл.", "§")):
            arts = list(_ART_RE.finditer(chunk, 0, m.start("d")))
            if arts:
                art = arts[-1]
                d = f"{art.group(0)}, {d}"
                if re.fullmatch(r"\s*,\s*", chunk[art.end() : m.start("d")]):
                    start = art.start()
        parts.append(d)
        cuts.append((start, m.end()))
    whole = chunk
    for a, b in reversed(cuts):
        whole = whole[:a] + whole[b:]
    whole = re.sub(r",\s*(?=и\s)", " ", whole)
    return whole, parts


def ks_ops(lines: list[str], names: list[str]) -> list[AmendOp]:
    """Ops (``repeal`` with note ``ks-voided``, or ``unparsed``) that the ruling in
    ``lines`` imposes on the act called by any of ``names`` (genitive forms)."""
    text = normalize_inline(" ".join(lines))
    m = _OPERATIVE_RE.search(text)
    if m is None:
        return []
    ops: list[AmendOp] = []
    for k, v in enumerate(_VOIDS_RE.finditer(m.group("body")), start=1):
        what = _strip_parens(v.group("what"))
        # one list of provisions per act: "… от <act>" ends it
        for am in re.finditer(r"\s+(?:от|на)\s+(?=[А-Я])", what):
            tail = what[am.end() :]
            name = next((n for n in names if tail.startswith(n)), None)
            if name is None:
                continue
            before = what[: am.start()]
            if re.search(r"разпоредби\s+на\s+Закона\s+за\s+(?:изменение|допълнение)", before[-90:]):
                continue  # a transitional provision of the amending act, not of ours
            if re.search(r"(?:изменение|допълнение)$", before):
                # "§ 1 от Закона за изменение … на <our act>": voiding an amendment revives
                # the text it changed; the engine cannot replay that, so it is logged
                ops.append(AmendOp(kind="unparsed", unit=f"т. {k}",
                                   raw=f"Обявява за противоконституционна {what.strip()}",
                                   note="voids an amending provision"))  # fmt: skip
                continue
            chunk = what[: am.start()]
            # the provisions of our act follow the previous act's name ("… и на чл. 78а")
            chunk = _OTHER_ACT_RE.split(chunk)[-1]
            raw = f"Обявява за противоконституционни {chunk.strip()} от {name}"
            whole, partial = _split_partial(chunk)
            if targets := _expand(_citations(whole)):
                if _PART_RE.search(whole):
                    ops.append(AmendOp(kind="unparsed", unit=f"т. {k}", raw=raw, targets=targets,
                                       note="partial unconstitutionality"))  # fmt: skip
                else:
                    ops.append(AmendOp(kind="repeal", unit=f"т. {k}", raw=raw, targets=targets,
                                       note="ks-voided"))  # fmt: skip
            for d in partial:
                if ptargets := _expand(_citations(d)):
                    ops.append(AmendOp(kind="unparsed", unit=f"т. {k}", raw=raw, targets=ptargets,
                                       note="partial unconstitutionality"))  # fmt: skip
    return ops


__all__ = ["ks_ops"]
