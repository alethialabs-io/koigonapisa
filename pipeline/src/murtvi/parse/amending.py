# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Amending-act (ЗИД) operation classifier — typed *stubs*, not yet a full grammar.

Each § (and its точки/букви) of an amending act is read for the main drafting
idioms (Указ № 883 on legislative technique; ЗНА):

=============================  =================================================
idiom                          op kind
=============================  =================================================
"… се изменя така:"            ``replace`` (new text = following quoted block)
"думите „X“ се заменят с „Y“"  ``replace-words`` (old=X, new=Y)
"накрая се добавя „Y“"         ``append-words``
"след думите „X“ се добавя"    ``insert-words`` (anchor=X)
"думите „X“ се заличават"      ``delete-words``
"създава се нова ал. N:"       ``insert``
"досегашната ал. N става ал. M" ``renumber`` (targets → to)
"… се отменя"                  ``repeal``
"… влиза в сила от …"          ``set-in-force`` (date or rule)
=============================  =================================================

Context is inherited down the § tree: "В чл. 121:" followed by "а) създава се
нова ал. 2:" targets чл. 121, ал. 2. "В Закона за адвокатурата (обн., …)" switches
the target act for that § (amendments of *other* acts in the ПЗР). A § in the
ПЗР that contains no op is a substantive provision of the ЗИД itself
(``provision``); a § in the main body with no recognizable op is ``unparsed``
and must quarantine the consolidation step (BLUEPRINT §3).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Literal

import regex

from murtvi.legal.paths import (
    RANK,
    ZONE_PHRASE,
    Target,
    format_path,
    parse_citation,
    parse_heading,
    path_slug,
    zone_from_match,
)
from murtvi.model import Path, Zone
from murtvi.parse.structure import ParsedAct, ParsedUnit

OpKind = Literal[
    "replace",
    "replace-words",
    "append-words",
    "insert-words",
    "prepend-words",
    "delete-words",
    "insert",
    "renumber",
    "repeal",
    "set-in-force",
    "provision",
    "unparsed",
]


@dataclass
class AmendOp:
    kind: OpKind
    unit: str  # slug of the § unit of the amending act
    raw: str
    act: str | None = None  # target act as written (genitive); None = the act in the title
    targets: list[Path] = field(default_factory=list)
    to: list[Path] = field(default_factory=list)
    old: str | None = None
    new: str | None = None
    anchor: str | None = None
    payload: list[str] = field(default_factory=list)
    everywhere: bool = False
    in_force: str | None = None  # ISO date
    in_force_rule: str | None = None  # "promulgation", "promulgation+3d", "+12m", "date"
    note: str | None = None
    #: "изречение второ" in force for this op (the last mention before it), lowercased.
    sentence: str | None = None
    #: The op edits the unit's heading ("в заглавието думата …").
    heading: bool = False

    def to_json(self) -> dict[str, Any]:
        def p(path: Path) -> dict[str, str]:
            return {"slug": path_slug(path), "label": format_path(path)}

        d: dict[str, Any] = {"kind": self.kind, "unit": self.unit}
        if self.act:
            d["act"] = self.act
        if self.targets:
            d["targets"] = [p(t) for t in self.targets]
        if self.to:
            d["to"] = [p(t) for t in self.to]
        for k in ("old", "new", "anchor", "in_force", "in_force_rule", "note", "sentence"):
            if (v := getattr(self, k)) is not None:
                d[k] = v
        if self.everywhere:
            d["everywhere"] = True
        if self.heading:
            d["heading"] = True
        if self.payload:
            d["payload"] = self.payload
        d["raw"] = self.raw
        return d


# --------------------------------------------------------------------------- patterns

_DEFINE = r"(?(DEFINE)(?P<qq>„(?:[^„“]++|(?&qq))*+“))"
_Q = r"(?&qq)"


def _rx(pattern: str) -> regex.Pattern[str]:
    return regex.compile(_DEFINE + pattern, regex.IGNORECASE | regex.V1)


_WORDS = r"(?:думите|думата|числото|числата|цифрата|цифрите|съюзът|съюза|текстът|текста|изразът|абревиатурата|наименованието|буквите|буквата|знакът|годината)"  # noqa: E501
_PUNCT = r"(?:се\s+поставя\s+(?:запетая|точка\s+и\s+запетая|тире|двоеточие)\s+и\s+)?"
#: "след думите „X“ съюзът „и“ се заменя със запетая" = replace "X и" with "X,".
RE_CONJ_COMMA = _rx(
    r"след\s+думите\s+(?P<anchor>" + _Q + r")\s+(?:съюзът|съюза|думата)\s+(?P<old>" + _Q
    + r")\s+се\s+заменя\s+(?:със|с)\s+запетая"
)  # fmt: skip
#: "след думите „X“ се поставя запетая" (with nothing added after it).
RE_COMMA_ONLY = _rx(
    r"след\s+думите\s+(?P<anchor>" + _Q + r")\s+се\s+поставя\s+запетая(?!\s+и\s+се\s+добав)"
)
RE_REPLACE_WORDS = _rx(
    _WORDS
    + r"\s+(?P<old>"
    + _Q
    + r")\s+(?:се\s+)?(?:заменя(?:т)?|замениха)\s+(?:съответно\s+)?(?:с|със)\s*(?P<new>"
    + _Q
    + ")"
)
#: Fallback for unbalanced nested quotes: ДВ often closes an inner and the outer
#: quote with a single “ ("думите „… буква „б“ се заменят с „…“").
RE_REPLACE_WORDS_LOOSE = _rx(
    _WORDS + r"\s+„(?P<old>.+?)“\s+(?:се\s+)?заменя(?:т)?\s+(?:съответно\s+)?(?:с|със)\s*"
    r"„(?P<new>.+)“"
)
RE_DELETE_WORDS = _rx(
    _WORDS + r"\s+(?P<old>" + _Q + r")(?:\s+и\s+[^„“]{0,40}?)?\s+се\s+заличава(?:т)?"
)
RE_INSERT_WORDS = _rx(
    r"(?P<pos>след|пред)\s+"
    + _WORDS
    + r"\s+(?P<anchor>"
    + _Q
    + r")\s+"
    + _PUNCT
    + r"се\s+добавя(?:т)?\s+(?P<new>"
    + _Q
    + ")"
)
#: Fallback for collapsed nested quotes ("след думите „управление „Банково“ се …").
RE_INSERT_WORDS_LOOSE = _rx(
    r"(?P<pos>след|пред)\s+"
    + _WORDS
    + r"\s+„(?P<anchor>.+?)“\s+"
    + _PUNCT
    + r"се\s+добавя(?:т)?\s+„(?P<new>.+)“"
)
_END = r"(?:накрая|в\s+края(?:\s+на\s+(?:изречението|текста))?)"
RE_APPEND_WORDS = _rx(_END + r"\s+" + _PUNCT + r"се\s+добавя(?:т)?\s+(?P<new>" + _Q + ")")
RE_PREPEND_WORDS = _rx(
    r"в\s+началото(?:\s+на\s+(?:изречението|текста))?\s+се\s+добавя(?:т)?\s+(?P<new>" + _Q + ")"
)
RE_REPLACE = _rx(r"се\s+изменя(?:т)?(?:\s+и\s+допълва(?:т)?)?\s+така\s*:")
RE_INSERT = _rx(
    r"(?:се\s+)?създава(?:т)?(?:\s+се)?\s+(?:(?:нов|нова|ново|нови)\s+)?(?P<what>.*?)(?::|$|\.\s*$)"
)
RE_RENUMBER = _rx(
    r"досегашн(?:ата|ият|ото|ите|ия)\s+(?P<from>.+?)\s+(?:става|стават)\s+(?:съответно\s+)?"
)
RE_REPEAL = _rx(r"(?P<subject>.*?)\s*се\s+отменя(?:т)?\b")
RE_EVERYWHERE = _rx(r"^навсякъде\b")
_MONTHS = {
    "януари": 1, "февруари": 2, "март": 3, "април": 4, "май": 5, "юни": 6, "юли": 7,
    "август": 8, "септември": 9, "октомври": 10, "ноември": 11, "декември": 12,
}  # fmt: skip
RE_IN_FORCE = _rx(
    r"влиза(?:т)?\s+в\s+сила\s+"
    r"(?:"
    r"от\s+(?P<d>\d{1,2})\s+(?P<mon>" + "|".join(_MONTHS) + r")\s+(?P<y>\d{4})\s*г\."
    r"|от\s+(?P<dd>\d{1,2})\.(?P<mm>\d{1,2})\.(?P<yy>\d{4})"
    r"|от\s+(?:деня|датата)\s+на\s+обнародването"
    r"|(?P<n>\d+|един|два|две|три|четири|пет|шест|седем|осем|девет|десет|дванадесет)\s+"
    r"(?P<unit>дни|ден|месеца|месец|години|година)\s+след\s+обнародването"
    r")"
)
_NUM_WORDS = {"един": 1, "два": 2, "две": 2, "три": 3, "четири": 4, "пет": 5, "шест": 6,
              "седем": 7, "осем": 8, "девет": 9, "десет": 10, "дванадесет": 12}  # fmt: skip

_CTX_ACT_RE = regex.compile(
    r"^(?:Във|В)\s+(?P<act>(?:Закона|Кодекса|Конституцията|Правилника|Наредбата|Наредба|"
    r"[А-Я][а-я-]+(?:ия|ния|ския|ния)\s+[^()]*?)[^()]*?)\s*\((?:обн|обнародван|ДВ)"
)
_ZONE_RX = re.compile(ZONE_PHRASE, re.IGNORECASE)
_ZONE_OF_ACT_RE = regex.compile(
    r"^(?:Във|В)\s+" + ZONE_PHRASE + r"\s+(?:на|към)\s+(?P<act>(?:Закона|Кодекса|Правилника|"
    r"Наредбата)[^()]*?)\s*\((?:обн|ДВ)",
    regex.IGNORECASE,
)
_SENT_MENTION_RE = regex.compile(
    r"изречени[ея]\s+(?P<w>първо|второ|трето|четвърто|пето|шесто|последно)", regex.IGNORECASE
)
_KW_START = regex.compile(
    r"(?<![\w.])(?:чл\.|член|ал\.|алинея|алинеи|т\.|точка|точки|б\.|буква|букви|§|параграф)",
    regex.IGNORECASE,
)


# --------------------------------------------------------------------------- helpers


def _unquote(q: str) -> str:
    return q[1:-1] if q.startswith("„") and q.endswith("“") else q


def _skip_parens(text: str, start: int) -> int:
    """Index just past the parenthesized group that opens at ``text[start] == '('``."""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return i + 1
    return len(text)


#: Quoted letter designators ("буква „а“", "букви „а“ и „б“") are citations, not wording.
_LETTER_DESIG_RE = regex.compile(
    r"(?:буква|букви|б\.)\s*„[а-я]“(?:\s*(?:,|и|или|–|-)\s*„[а-я]“)*", regex.IGNORECASE
)


def mask_quotes(text: str) -> str:
    """Blank out „quoted“ spans (keeping offsets), so citations inside new or old
    wording ("думите „т. 1 – 3“ се заменят …") are not mistaken for targets.
    Quoted letter designators ("буква „а“") stay visible."""
    keep = [m.span() for m in _LETTER_DESIG_RE.finditer(text)]
    out: list[str] = []
    depth = 0
    for i, ch in enumerate(text):
        if any(a <= i < b for a, b in keep):
            out.append(ch)
            continue
        if ch == "„":
            depth += 1
        masked = depth > 0
        if ch == "“" and depth > 0:
            depth -= 1
        out.append(" " if masked else ch)
    return "".join(out)


#: Stacked suffixes ("чл. 143я1", printed as 143я¹) have no slot in Segment yet.
_STACKED_RE = regex.compile(r"(?:чл\.|ал\.|т\.|§)\s*\d+[а-я]\d")


def _citations(text: str) -> list[Target]:
    """All citation targets in ``text`` outside quotes, in order."""
    text = mask_quotes(text)
    out: list[Target] = []
    pos = 0
    while (m := _KW_START.search(text, pos)) is not None:
        cm = parse_citation(text, m.start())
        if cm is None:
            pos = m.end()
            continue
        out.extend(cm.targets)
        pos = cm.end
    return out


def _merge(ctx: Path, local: Path) -> Path:
    """Attach a relative path under a context path ("В чл. 121" + "ал. 2")."""
    if not local:
        return ctx
    r = RANK[local[0].t]
    if r >= 0:  # noqa: SIM108 - articles and § are numbered act-wide: drop heading context
        keep = [s for s in ctx if 0 <= RANK[s.t] < r]
    else:
        keep = [s for s in ctx if RANK[s.t] < r]
    return (*keep, *local)


def _apply_zone(path: Path, zone: Zone | None) -> Path:
    if zone is None:
        return path
    return tuple(s.model_copy(update={"zone": zone}) if s.t == "sec" and not s.zone else s
                 for s in path)  # fmt: skip


def _expand(targets: list[Target]) -> list[Path]:
    out: list[Path] = []
    for t in targets:
        out.extend(t.expand())
    return out


@dataclass
class _Ctx:
    act: str | None = None
    path: Path = ()
    zone: Zone | None = None
    #: The context names a unit with a stacked suffix ("чл. 143п1") we cannot encode.
    stacked: bool = False
    #: All units an enumerated context names ("В т. 4 и 9 думата …"); ``path`` is the last.
    many: tuple[Path, ...] = ()


def _read_context(text: str, inherited: _Ctx) -> tuple[_Ctx, str]:
    """Strip a leading "В <act> (обн. …)" / "В чл. X, ал. Y" / "В <zone>" context."""
    ctx = _Ctx(inherited.act, inherited.path, inherited.zone, inherited.stacked, inherited.many)
    rest = text
    if m := _CTX_ACT_RE.match(rest):
        ctx = _Ctx(act=" ".join(m.group("act").split()), path=(), zone=None, stacked=False)
        paren = rest.find("(", m.start("act"))
        rest = rest[_skip_parens(rest, paren) :].strip()
        rest = regex.sub(r"^в\s+", "В ", rest)
        if not rest.startswith("В "):
            return ctx, rest
    if (zo := _ZONE_OF_ACT_RE.match(rest)) is not None:
        # "В преходните и заключителните разпоредби на Закона за изменение … (обн., …)"
        # amends *that* act's provisions, not ours.
        ctx = _Ctx(act=" ".join(zo.group("act").split()), path=(), zone=None)
        paren = rest.find("(", zo.start("act"))
        return ctx, rest[_skip_parens(rest, paren) :].strip()
    mv = regex.match(r"^(?:Във|В)\s+", rest)
    if mv is None:
        return ctx, rest
    body = rest[mv.end() :]
    if _STACKED_RE.match(body):
        ctx.stacked = True
    km = _KW_START.match(body)
    if km is not None and (cm := parse_citation(body, 0)) is not None and cm.targets:
        zone = cm.zone or ctx.zone
        many = tuple(_merge(ctx.path, _apply_zone(p, zone)) for p in _expand(list(cm.targets)))
        path = _merge(ctx.path, _apply_zone(cm.targets[-1].start, zone))
        ctx = _Ctx(ctx.act, path, zone, ctx.stacked, many if len(many) > 1 else ())
        rest = body[cm.end :].strip(" ,")
        return ctx, rest
    if (zm := _ZONE_RX.match(body)) is not None:
        ctx = _Ctx(ctx.act, (), zone_from_match(zm), ctx.stacked)
        rest = body[zm.end() :].strip(" ,")
        return ctx, rest
    if (h := parse_heading(body)) is not None:
        seg, tail = h
        ctx = _Ctx(ctx.act, (seg,), ctx.zone, ctx.stacked)
        return ctx, tail
    return ctx, rest


def _resolve(ctx: _Ctx, targets: list[Target]) -> list[Path]:
    """Context-complete target paths. Ranges with lettered ends ("чл. 388с – 388ч")
    cannot be enumerated without the target act and yield their two endpoints."""
    return [_merge(ctx.path, _apply_zone(p, ctx.zone)) for p in _expand(targets)]


def extract_in_force(act: ParsedAct) -> list[AmendOp]:
    """ "… влиза в сила …" clauses of any act (base or amending), from its § units."""
    out: list[AmendOp] = []
    for u in act.units:
        if not u.path or u.path[0].t != "sec":
            continue
        text = " ".join(u.text_lines)
        if "в сила" not in text:
            continue
        ops, _ = classify_text(text, _Ctx(), unit=u.slug, in_supplementary=True)
        out.extend(o for o in ops if o.kind == "set-in-force")
    return out


# --------------------------------------------------------------------------- classify


def classify_text(text: str, ctx: _Ctx, *, unit: str = "", payload: list[str] | None = None,
                  in_supplementary: bool = False) -> tuple[list[AmendOp], _Ctx]:  # fmt: skip
    """Classify one § / точка / буква of an amending act."""
    payload = payload or []
    ctx, rest = _read_context(text, ctx)
    ops: list[AmendOp] = []
    everywhere = bool(RE_EVERYWHERE.search(rest))
    here = list(ctx.many) if ctx.many else ([ctx.path] if ctx.path else [])

    def op(kind: OpKind, **kw: Any) -> AmendOp:
        o = AmendOp(kind=kind, unit=unit, raw=text, act=ctx.act, everywhere=everywhere, **kw)
        ops.append(o)
        return o

    consumed: list[tuple[int, int]] = []

    def free(m: regex.Match[str]) -> bool:
        return all(m.end() <= a or m.start() >= b for a, b in consumed)

    # Matches first, in any order; then, in document order, each op takes the citations
    # written since the previous op ("В ал. 1 думите … се заменят с …, а в ал. 2 …"), or
    # inherits the previous op's units ("… и в нея думите …" after "става ал. 6").
    found: list[tuple[int, int, OpKind, dict[str, Any]]] = []
    for m in RE_CONJ_COMMA.finditer(rest):
        consumed.append(m.span())
        a = _unquote(m.group("anchor"))
        found.append((m.start(), m.end(), "replace-words",
                      {"old": f"{a} {_unquote(m.group('old'))}", "new": f"{a},"}))  # fmt: skip
    for m in RE_COMMA_ONLY.finditer(rest):
        consumed.append(m.span())
        kw_comma: dict[str, Any] = {
            "anchor": _unquote(m.group("anchor")),
            "new": ",",
            "note": "след",
        }
        found.append((m.start(), m.end(), "insert-words", kw_comma))
    for m in RE_REPLACE_WORDS.finditer(rest):
        if not free(m):
            continue
        consumed.append(m.span())
        kw_rw: dict[str, Any] = {"old": _unquote(m.group("old")), "new": _unquote(m.group("new"))}
        found.append((m.start(), m.end(), "replace-words", kw_rw))
    if not consumed and (ml := RE_REPLACE_WORDS_LOOSE.search(rest)):
        consumed.append(ml.span())
        found.append((ml.start(), ml.end(), "replace-words",
                      {"old": ml.group("old"), "new": ml.group("new"),
                       "note": "unbalanced quotes"}))  # fmt: skip
    for m in RE_INSERT_WORDS.finditer(rest):
        if not free(m):
            continue
        consumed.append(m.span())
        found.append((m.start(), m.end(), "insert-words",
                      {"anchor": _unquote(m.group("anchor")), "new": _unquote(m.group("new")),
                       "note": m.group("pos").lower()}))  # fmt: skip
    if not consumed and (mx := RE_INSERT_WORDS_LOOSE.search(rest)):
        consumed.append(mx.span())
        found.append((mx.start(), mx.end(), "insert-words",
                      {"anchor": mx.group("anchor"), "new": mx.group("new"),
                       "note": mx.group("pos").lower() + "; unbalanced quotes"}))  # fmt: skip
    for m in RE_APPEND_WORDS.finditer(rest):
        if not free(m):
            continue
        consumed.append(m.span())
        found.append((m.start(), m.end(), "append-words", {"new": _unquote(m.group("new"))}))
    for m in RE_PREPEND_WORDS.finditer(rest):
        if not free(m):
            continue
        consumed.append(m.span())
        found.append((m.start(), m.end(), "prepend-words", {"new": _unquote(m.group("new"))}))
    for m in RE_DELETE_WORDS.finditer(rest):
        if not free(m):
            continue
        consumed.append(m.span())
        found.append((m.start(), m.end(), "delete-words", {"old": _unquote(m.group("old"))}))
    for m in RE_RENUMBER.finditer(rest):
        if not free(m):
            continue
        consumed.append(m.span())
        if regex.search(r"изречени", m.group("from"), regex.I):
            continue  # "досегашното изречение трето става изречение четвърто": implied
        src = _citations(m.group("from"))
        cm = parse_citation(rest, m.end())
        dst = list(cm.targets) if cm else []
        found.append((m.start(), cm.end if cm else m.end(), "renumber",
                      {"targets": _resolve(ctx, src), "to": _resolve(ctx, dst)}))  # fmt: skip
    if (mr := RE_REPLACE.search(rest)) and free(mr):
        consumed.append(mr.span())
        found.append((mr.start(), mr.end(), "replace", {"payload": payload}))
    if (mi := RE_INSERT.search(rest)) and free(mi):
        what = mi.group("what")
        if what and not regex.match(r"^(?:следн|така)", what):
            consumed.append(mi.span())
            tgts = _citations(what)
            heading = parse_heading(what)
            paths = _resolve(ctx, tgts)
            if heading is not None:
                paths = [(heading[0],), *paths]
            kw: dict[str, Any] = {"payload": payload, "note": None if paths else what.strip()}
            if paths:
                kw["targets"] = paths
            elif (sm := _SENT_MENTION_RE.match(what.strip())) is not None:
                kw["sentence"] = sm.group("w").lower()  # "създава се изречение второ"
            found.append((mi.start(), mi.end(), "insert", kw))
    for m in RE_REPEAL.finditer(rest):
        if not free(m):
            continue
        consumed.append(m.span())
        local = _citations(m.group("subject"))
        kw = {"targets": _resolve(ctx, local)} if local else {}
        found.append((m.start("subject"), m.end(), "repeal", kw))

    prev_end = 0
    prev_targets: list[Path] | None = None
    prev_sentence: str | None = None
    for start, end, kind, kw in sorted(found, key=lambda f: f[0]):
        seg = mask_quotes(rest[prev_end:start]) if start >= prev_end else ""
        cits = _citations(rest[prev_end:start]) if start >= prev_end else []
        sm = None
        for sm in _SENT_MENTION_RE.finditer(seg):  # noqa: B007 — the last mention wins
            pass
        if "targets" not in kw and not (kind == "insert" and "sentence" not in kw):
            kw["targets"] = _resolve(ctx, cits) if cits else (prev_targets or here)
        elif kind == "insert" and "targets" not in kw:
            kw["targets"] = []
        if kind != "insert" and "sentence" not in kw:
            if sm is not None:
                kw["sentence"] = sm.group("w").lower()
            elif not cits and prev_targets is not None:
                kw["sentence"] = prev_sentence
        if kind == "insert" and kw.get("sentence"):
            kw["targets"] = _resolve(ctx, cits) if cits else (prev_targets or here)
        if regex.search(r"(?:в|във)\s+заглавието", seg, regex.I):
            kw["heading"] = True
        o = op(kind, **kw)
        prev_targets = list(o.to) if kind == "renumber" else list(o.targets)
        prev_sentence = o.sentence
        prev_end = max(prev_end, end)
    # A words instruction no pattern took (unbalanced quotes in ДВ: „и „Процедури …“) is
    # logged, never dropped: "думите „…“" outside every match becomes an unparsed op.
    masked = mask_quotes(rest)
    for mw in regex.finditer(r"(?<!\w)думите?\s", masked):
        if all(not (a <= mw.start() < b) for a, b, _, _ in found):
            op("unparsed", targets=here, note="words instruction not understood")
            break
    for m in RE_IN_FORCE.finditer(rest):
        subject = rest[: m.start()]
        # Only the clause right before "влиза в сила" names its subject.
        cut = max(subject.rfind(". "), subject.rfind("с изключение на"), subject.rfind(", а "))
        clause = subject[cut + 1 :] if cut >= 0 else subject
        tg = _citations(clause)
        iso = rule = None
        if m.group("mon"):
            iso = f"{m.group('y')}-{_MONTHS[m.group('mon').lower()]:02d}-{int(m.group('d')):02d}"
            rule = "date"
        elif m.group("dd"):
            iso = f"{m.group('yy')}-{int(m.group('mm')):02d}-{int(m.group('dd')):02d}"
            rule = "date"
        elif m.group("unit"):
            k = m.group("n").lower()
            num = int(k) if k.isdigit() else _NUM_WORDS[k]
            u = m.group("unit").lower()
            rule = f"promulgation+{num}" + ("d" if u.startswith("д") else
                                            "m" if u.startswith("м") else "y")  # fmt: skip
        else:
            rule = "promulgation"
        heads: list[Path] = []
        for hm in regex.finditer(r"(?<!\w)(?:глава|раздел|част|дял)\s", clause, regex.I):
            if (h := parse_heading(clause[hm.start() :])) is not None:
                heads.append((h[0],))
        o = AmendOp(kind="set-in-force", unit=unit, raw=text, act=None,
                    targets=heads + _expand(tg), in_force=iso, in_force_rule=rule)  # fmt: skip
        ops.append(o)

    # "в текста преди т. 1" = the lead-in of the unit, not т. 1 itself.
    if regex.search(r"в\s+текста\s+преди\s+(?:т\.|точка|ал\.|алинея|б\.|буква)", text, regex.I):
        for o in ops:
            if o.kind in ("replace-words", "delete-words", "insert-words", "append-words"):
                o.note = "; ".join(x for x in (o.note, "lead text") if x)
    if not ops:
        is_context_only = text.rstrip().endswith(":") and (
            rest != text or regex.search(r"се\s+правят\s+следните", text) is not None
        )
        if is_context_only or regex.search(r"се\s+правят\s+следните", rest):
            pass
        elif in_supplementary and ctx.act is None:
            op("provision")
        else:
            op("unparsed", targets=here)
    return ops, ctx


def classify_act(act: ParsedAct) -> list[AmendOp]:
    """All ops of an amending act, in document order."""
    by_slug: dict[str, ParsedUnit] = {u.slug: u for u in act.units}
    ctxs: dict[str, _Ctx] = {}
    ops: list[AmendOp] = []
    for u in act.units:
        if u.is_heading:
            continue
        parent_ctx = ctxs.get(u.parent or "", _Ctx())
        if u.parent and u.parent not in by_slug:
            parent_ctx = _Ctx()
        top = u.path[0]
        supplementary = top.t == "sec" and top.zone is not None
        text = " ".join(u.text_lines)
        if not text:
            ctxs[u.slug] = parent_ctx
            continue
        unit_ops, ctx = classify_text(
            text, parent_ctx, unit=u.slug, payload=u.quoted, in_supplementary=supplementary
        )
        ctxs[u.slug] = ctx
        ops.extend(unit_ops)
    return ops


__all__ = ["AmendOp", "OpKind", "classify_act", "classify_text", "extract_in_force"]
