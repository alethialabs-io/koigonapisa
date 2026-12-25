# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""The laws in force, read off the law index (:mod:`murtvi.bulk.scan`).

An act is identified by its promulgation (ДВ issue number and year) and its title. Every
mention with a history note names both. An act is **in force** on the data date when:

1. it is a law or code: promulgated by the Народно събрание in ДВ (a ``base`` material),
   or amended by one (a ``heading`` or ``amend`` mention); being only cited is not enough;
2. no law of the index repeals it: no ``repeal`` mention, no „Закон за отмяна на …“, and
   no later history note of it that ends in „отм., бр. …“;
3. it is not a budget law for one year (in force for that year only; listed apart).

How we know: (1) and (2) are read from ДВ's own text; the index covers every issue whose
contents ДВ publishes as HTML. A law promulgated before that and neither amended, repealed
nor cited with a note since cannot be seen; the count is a lower bound for those.
"""

from __future__ import annotations

import difflib
import json
import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import yaml

from murtvi.bulk.scan import Note, correction_target, name_key, title_kind, zid_target
from murtvi.parse.normalize import normalize_inline
from murtvi.sources.discover import acronym

#: „Закон изменение и допълнение на Закона за отбраната …“ (ДВ бр. 24/2015, idMat 93234): ДВ
#: left out the „за“; still an amending law, not a law in force of its own
_ZID_KEY_RE = re.compile(r"^закон (?:за )?(?:изменение|допълнение|отмяна|отменяне)")
#: laws that do one thing once and have no provisions to cite in force: ratifications,
#: declarations, amnesties, censuses, closures, budget bridges
_ONE_OFF_RE = re.compile(
    r"^(?:закон за (?:ратифициране|денонсиране|присъединяване|приемане на декларация|оттегляне|"
    r"прекратяване действието|амнистия|преброяване|закриване|събирането на приходи|"
    r"прилагане на разпоредби на закона за държавния бюджет|удължаване на срока|потвърждаване|"
    r"одобряване на)|решение )"
)
_BUDGET_KEY_RE = re.compile(
    r"^закон за (?:държавния бюджет|бюджета на (?:държавното обществено|националната "
    r"здравноосигурителна))"
)


@dataclass
class Act:
    key: str
    base: tuple[int, int] | None
    title: str | None = None
    names: set[str] = field(default_factory=set)
    kind: str = "zakon"
    base_mat: int | None = None
    base_obj: int | None = None
    base_date: str | None = None
    #: (date, idMat, role) of every material that names it with a note, or amends it
    seen: list[tuple[str, int, str]] = field(default_factory=list)
    repealed: list[str] = field(default_factory=list)
    note_issues: set[tuple[int, int]] = field(default_factory=set)
    last_note: tuple[str, str] | None = None
    renamed_to: str | None = None
    superseded_by: str | None = None
    misprint_of: str | None = None
    #: the name of the act in its latest note (it may have been renamed since promulgation)
    last_name: tuple[str, str] | None = None
    #: the titles it had before a rename (_renames): forms of its name, never its title
    former: set[str] = field(default_factory=set)
    #: its title today, from the census facts (``census-facts.yaml``): it overrides the
    #: titles the index gives
    current: str | None = None
    #: each former title with the ДВ act that renamed it (census facts), oldest first
    renames: list[dict[str, Any]] = field(default_factory=list)
    #: what the act is when it is not a law (census facts: Указ № 904, a decree)
    not_law: str | None = None
    #: the latest issue (number, year) any full history note of it names, citations
    #: included: a law last amended before the index is seen only so (ЗЛС, бр. 120/2002)
    noted_last: tuple[int, int] | None = None

    @property
    def id(self) -> str:
        b = f"{self.base[1]}-{self.base[0]}" if self.base else "unknown"
        return f"{b}:{self.key}"

    def first_seen(self) -> str:
        return min((d for d, _, _ in self.seen), default=self.base_date or "")

    def last_seen(self) -> str:
        return max((d for d, _, _ in self.seen), default=self.base_date or "")

    def amended(self) -> bool:
        return any(r in ("heading", "amend") for _, _, r in self.seen)


def _kind(key: str) -> str:
    if key.startswith("конституция"):
        return "konstitutsiya"
    if "кодекс" in key.split()[:4]:
        return "kodeks"
    return "zakon"


def build(records: Iterable[dict[str, Any]], facts: dict[str, Any] | None = None) -> list[Act]:
    """Every act the index sees, merged by (title key, promulgation). ``facts``: the census
    facts read in ДВ (:func:`load_facts`; default: ``data/bulk/census-facts.yaml``)."""
    recs = sorted(records, key=lambda r: (r.get("date") or "", r["id_mat"]))
    acts: dict[tuple[str, tuple[int, int] | None], Act] = {}
    by_key: dict[str, list[Act]] = defaultdict(list)

    def get(key: str, base: tuple[int, int] | None, date: str) -> Act:
        if base is None:
            # the act of that title promulgated most recently before this day
            cands = [a for a in by_key.get(key, []) if a.base and (a.base_date or "") <= date]
            if not cands:
                cands = by_key.get(key, [])
            if cands:
                return max(cands, key=lambda a: a.base_date or str(a.base[1] if a.base else ""))
        k = (key, base)
        if k not in acts:
            acts[k] = Act(key=key, base=base, kind=_kind(key))
            by_key[key].append(acts[k])
        return acts[k]

    for raw in recs:
        date = raw.get("date") or ""
        # the reading of titles improves after a crawl; the title is in the index
        r = {**raw, "kind": title_kind(raw.get("issuer") or "", raw["title"]) or raw["kind"]}
        if r["kind"] in ("base", "budget") and r.get("number") and r.get("year"):
            a = get(name_key(r["title"]), (r["number"], r["year"]), date)
            a.title = r["title"]
            a.base_mat, a.base_obj, a.base_date = r["id_mat"], r["id_obj"], date
            if r["kind"] == "budget":
                a.kind = "budget"
        if r["kind"] == "repealer":
            m = re.match(
                r"^Закон\s+за\s+(?:отмяна|отменяне)\s+на\s+(.+)$", normalize_inline(r["title"])
            )
            if m:
                get(name_key(m.group(1)), None, date).repealed.append(f"{date} idMat={r['id_mat']}")
        mentions = list(r.get("mentions") or [])
        # an amending law whose heading prints no note, and a correction („Поправка в Закона за
        # …“): the title names the act
        target = None
        if r["kind"] == "zid" and not any(m["role"] == "heading" for m in mentions):
            target = zid_target(r["title"])
        elif r["kind"] == "correction":
            target = correction_target(r["title"])
        if target:
            mentions.append({"name": target, "key": name_key(target), "role": "heading",
                             "note": "", "via": None})  # fmt: skip
        for m in mentions:
            key = m["key"]
            if _ZID_KEY_RE.match(key) or not re.match(
                r"^(?:закон|кодекс|конституция|\S+ (?:\S+ )*(?:закон|кодекс))", key
            ):
                continue
            note = Note(m["note"])
            # „В Закона за изменение … на X (ДВ, бр. 39 от 2011 г.)“: the note is the amending
            # law's, not X's; X is the act of that title in force on the day
            a = get(key, None if m.get("via") else note.base, date)
            a.names.add(m["name"])
            if m.get("note") and (a.last_name is None or date >= a.last_name[0]):
                a.last_name = (date, m["name"])
            if a.base_date is None and a.base:
                a.base_date = str(a.base[1])
            role = m["role"]
            if r["kind"] == "ks":
                role = "ref"  # a decision cites; what it voids is read from its dispositive
            elif r["kind"] == "correction" and role in ("zid", "ref"):
                role = "heading"  # a correction of X or of an amending law of X corrects X's text
            a.seen.append((date, r["id_mat"], role))
            if note.base and not m.get("via") and (iss := note.issues()):
                last = max(iss, key=lambda i: (i[1], i[0]))
                if a.noted_last is None or (last[1], last[0]) > (a.noted_last[1], a.noted_last[0]):
                    a.noted_last = last
            if role == "repeal":
                a.repealed.append(f"{date} idMat={r['id_mat']}")
            elif (rp := note.repealed) is not None:
                a.repealed.append(f"note of {date} idMat={r['id_mat']}: отм., бр. {rp[0]}/{rp[1]}")
            if role in ("heading", "amend") and note.base and not m.get("via"):
                a.note_issues.update(note.issues()[1:])
                if a.last_note is None or date >= a.last_note[0]:
                    a.last_note = (date, m["note"])
    # a note without a readable promulgation, seen before the act's other notes: merge it
    # into the one act of that title, when there is exactly one
    for (key, base), a in list(acts.items()):
        if base is not None:
            continue
        others = [b for b in by_key[key] if b.base is not None]
        if len(others) == 1:
            o = others[0]
            o.names |= a.names
            o.seen += a.seen
            o.repealed += a.repealed
            o.note_issues |= a.note_issues
            del acts[(key, base)]
    # one promulgation, two spellings of its title („Кодекса за социално осигуряване“ /
    # „… за социалното осигуряване“): one act
    by_base: dict[tuple[int, int], list[tuple[str, tuple[int, int] | None]]] = defaultdict(list)
    for k in acts:
        if k[1] is not None:
            by_base[k[1]].append(k)
    for ks in by_base.values():
        ks.sort(key=lambda k: -len(acts[k].seen) - (1000 if acts[k].base_mat else 0))
        for k in ks[1:]:
            main = next((m for m in ks if m in acts and m != k and _close(m[0], k[0])), None)
            if main is None or k not in acts:
                continue
            o, a = acts[main], acts.pop(k)
            _merge(o, a)
    out = apply_facts(list(acts.values()), load_facts() if facts is None else facts)
    _renames(out)
    return out


def _merge(o: Act, a: Act) -> None:
    """``a`` is ``o``: its names and mentions are ``o``'s, and its promulgated material, when
    ``o`` has none (ДВ бр. 27/2005 promulgated the „Закон за защита срещу домашното
    насилие“, cited since by its later title: the act of the later title keeps the base)."""
    o.names |= a.names
    o.seen += a.seen
    o.repealed += a.repealed
    o.note_issues |= a.note_issues
    o.former |= a.former
    if a.base_mat and not o.base_mat:
        o.title, o.base_mat, o.base_obj, o.base_date = a.title, a.base_mat, a.base_obj, a.base_date
        if a.kind == "budget":
            o.kind = a.kind


# --------------------------------------------------------------------------- census facts

FACTS_FILE = "bulk/census-facts.yaml"


def load_facts(path: Path | None = None) -> dict[str, Any]:
    """The census facts read in ДВ (``data/bulk/census-facts.yaml``): renames, misprinted
    promulgations, repeals the index cannot see, promulgations, acts that are not laws."""
    if path is None:
        from murtvi.config import repo_root  # noqa: PLC0415

        path = repo_root() / "data" / FACTS_FILE
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return dict(data)


def _issue(d: dict[str, Any]) -> tuple[int, int]:
    return int(d["number"]), int(d["year"])


def _cite(d: dict[str, Any]) -> str:
    """„ДВ бр. 74/2016 (idMat 107550), § 27, т. 1“."""
    s = f"ДВ бр. {d['number']}/{d['year']}"
    if d.get("idMat"):
        s += f" (idMat {d['idMat']})"
    if d.get("provision"):
        s += f", {d['provision']}"
    return s


def _matches(a: Act, keys: set[str], base: tuple[int, int] | None) -> bool:
    """Is ``a`` the act of one of these titles, promulgated in ``base``? An act without a
    readable promulgation counts when its title is one of them exactly; an act of that
    promulgation, when its title is one of them as the index spells it („… унищожаване“)."""
    if a.base is None:
        return a.key in keys
    return a.base == base and any(a.key == k or _close(a.key, k) for k in keys)


def apply_facts(acts: list[Act], facts: dict[str, Any]) -> list[Act]:
    """The acts with the census facts applied (:func:`load_facts`). A renamed law becomes one
    act, under its title today, whatever title the index saw each of its materials under; its
    former titles are kept with the ДВ act that renamed each."""
    for f in facts.get("misprints") or []:
        key, wrong, right = name_key(f["title"]), _issue(f["printed"]), _issue(f["promulgated"])
        main = next((a for a in acts if a.base == right and _matches(a, {key}, right)), None)
        for a in acts:
            if main is not None and a.base == wrong and _matches(a, {key}, wrong):
                main.names |= a.names
                main.seen += a.seen
                if not f.get("noteOf"):
                    # a note printed with another law's history (`noteOf`: ДОПК, ДВ бр.
                    # 105/2005, § 13 gives the ЗМДТ the ЗДДС's) lists none of this law's issues
                    main.note_issues |= a.note_issues
                a.seen = []
                a.misprint_of = main.id
    for f in facts.get("promulgations") or []:
        key, base = name_key(f["title"]), _issue(f["promulgated"])
        for a in acts:
            if a.base is None and a.key == key:
                a.base = base
                a.base_date = a.base_date or str(base[1])
    for f in facts.get("repealed") or []:
        keys = {name_key(f["title"]), *(name_key(x) for x in [f.get("sameAs")] if x)}
        rb = f["repealedBy"]
        for a in acts:
            if a.key in keys:
                a.repealed.append(f"{rb.get('date', rb['year'])} {_cite(rb)} (census facts)")
    for f in facts.get("notLaws") or []:
        key, base = name_key(f["title"]), _issue(f["promulgated"])
        for a in acts:
            if a.key == key and a.base in (base, None):
                a.not_law = " ".join(str(f["what"]).split())
    for f in facts.get("renames") or []:
        base = _issue(f["promulgated"])
        title = normalize_inline(f["title"])
        formers = [{**x, "title": normalize_inline(x["title"])} for x in f.get("former") or []]
        keys = {name_key(title), *(name_key(x["title"]) for x in formers)}
        group = [a for a in acts if not a.misprint_of and _matches(a, keys, base)]
        if not group:
            continue
        # the act that keeps the promulgated material, else the one of today's title
        group.sort(key=lambda a: (not a.base_mat, a.key != name_key(title), a.base is None))
        main = group[0]
        for a in group[1:]:
            _merge(main, a)
            a.seen = []
            a.renamed_to = f"{base[1]}-{base[0]}:{name_key(title)}"
        main.key, main.base, main.current = name_key(title), base, title
        # another spelling of today's title is the act itself, not a former title of it
        acts[:] = [a for a in acts if not (a.renamed_to == main.id and a.key == main.key)]
        main.base_date = main.base_date or str(base[1])
        main.renames = formers
        old = {name_key(x["title"]) for x in formers}
        main.former |= {x["title"] for x in formers} | {n for n in main.names if name_key(n) in old}
        main.names -= main.former
    return acts


def _same_subject(a: str, b: str) -> bool:
    """Two titles of one act renamed: „кодекс за задължително обществено осигуряване“ →
    „кодекс за социално осигуряване“, „закон за патентите“ → „… и регистрацията на полезните
    модели“; not two laws of one issue („закон за водите“, „закон за държавния служител“)."""
    wa, wb = a.split()[2:], b.split()[2:]
    if not wa or not wb:
        return False
    if wa == wb[: len(wa)] or wb == wa[: len(wb)]:
        return True
    return difflib.SequenceMatcher(None, wa, wb).ratio() >= 0.4


def _close(a: str, b: str) -> bool:
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.9


_AMENDING = ("heading", "amend", "zid")


def _renames(acts: list[Act]) -> None:
    """Two titles with one promulgation, the first never seen after the second appears and
    never repealed: the act was renamed (ЗПКОНПИ → ЗПК, ДВ бр. 84/2023 is a new act, but
    renames do happen; e.g. a „Закон за …“ retitled by its ЗИД)."""
    by_base: dict[tuple[int, int], list[Act]] = defaultdict(list)
    for a in acts:
        # the renames of the census facts are done (apply_facts)
        if a.base and not a.renamed_to and not a.misprint_of:
            by_base[a.base].append(a)
    for group in by_base.values():
        if len(group) < 2:
            continue
        group.sort(key=lambda a: a.last_seen())
        for i, old in enumerate(group):
            # the later title is any later act of the issue, not the next one seen: ДВ бр.
            # 93/1998 promulgated the ЗБДС and two other laws, one of them seen until 2015
            for new in group[i + 1 :]:
                # a law that cites the act by its former title after the rename („Закона за
                # българските документи за самоличност“ in 2013, four years after ДВ бр.
                # 82/2009 renamed it) does not make it two acts; only an amendment does
                since = new.first_seen()
                late = sum(1 for d, _, r in old.seen if d > since and r in _AMENDING)
                if (
                    not old.repealed
                    and old.current is None
                    and old.base_mat is None
                    and old.kind == new.kind
                    and _same_subject(old.key, new.key)
                    and late <= 2
                ):
                    old.renamed_to = new.id
                    if old.amended():
                        # the amendments made under the former title are the act's:
                        # ЗСОЛЛДМ's of 2004 – 2007 name „Закона за съсловните организации на
                        # лекарите и стоматолозите“, and its history note lists them
                        new.former |= old.names | old.former
                        new.seen += old.seen
                        new.note_issues |= old.note_issues
                    break
    # one title, several promulgations. The act promulgated in the index most recently is
    # the one in force; an older one of that title was replaced by it (Изборен кодекс of 2011
    # and of 2014), whether or not its repeal clause was read. A later „обн.“ issue with no
    # promulgation in the index is a misprint of a note, merged into it. With no
    # promulgation in the index, the most often seen title is the act, the others misprints.
    by_key: dict[str, list[Act]] = defaultdict(list)
    for a in acts:
        if not a.renamed_to and not a.repealed and not a.misprint_of:
            by_key[a.key].append(a)
    for group in by_key.values():
        if len(group) < 2:
            continue
        anchors = sorted((a for a in group if a.base_mat), key=lambda a: a.base_date or "")
        main = anchors[-1] if anchors else max(group, key=lambda a: len(a.seen))
        for a in group:
            if a is main:
                continue
            if a.base_mat or (
                a.base
                and main.base
                and (a.base[1], a.base[0]) < (main.base[1], main.base[0])
                and anchors
            ):
                a.superseded_by = main.id
            else:
                main.names |= a.names
                main.seen += a.seen
                main.note_issues |= a.note_issues
                a.misprint_of = main.id


@dataclass
class InForce:
    id: str
    title: str
    short: str
    kind: str
    base: dict[str, Any]
    names: list[str]
    first_seen: str
    last_seen: str
    amended: bool
    evidence: str
    status: str
    #: its former titles, each with the ДВ act that renamed it (census facts), oldest first
    former: list[dict[str, Any]] = field(default_factory=list)


def in_force(
    acts: list[Act], *, html_from: str, stale_before: str = "2012-01-01"
) -> tuple[list[InForce], list[dict[str, Any]]]:
    """(the acts in force, the acts left out with the reason)."""
    keep: list[InForce] = []
    out: list[dict[str, Any]] = []
    for a in acts:
        reason = None
        if a.kind == "budget" or _BUDGET_KEY_RE.match(a.key):
            reason = "budget law for one year"
        elif _ONE_OFF_RE.match(a.key):
            reason = "one-off act (ratification, declaration, amnesty, census, closure)"
        elif a.repealed:
            reason = "repealed: " + a.repealed[-1]
        elif a.not_law:
            reason = f"not a law: {a.not_law}"
        elif a.renamed_to:
            reason = f"renamed: same promulgation as {a.renamed_to}"
            to = next((x for x in acts if x.id == a.renamed_to and x.renames), None)
            if to is not None:
                by = next((r for r in to.renames if name_key(r["title"]) == a.key), None)
                reason = f"renamed: a former title of {to.id}" + (
                    f", renamed by {_cite(by['renamedBy'])}" if by else ""
                )
            else:
                # found by the index alone (_renames): read the renaming act in ДВ and add it
                # to the census facts
                reason += " (not in the census facts)"
        elif a.misprint_of:
            reason = f"misprint: a note's promulgation of {a.misprint_of}"
        elif a.superseded_by:
            reason = f"superseded: a later act of the same title, {a.superseded_by}"
        elif a.base_mat is None and not a.amended() and not _quiet_since(a, html_from):
            reason = "only cited, never promulgated or amended in the index"
        if reason:
            out.append({"id": a.id, "title": a.title or next(iter(sorted(a.names)), a.key),
                        "reason": reason})  # fmt: skip
            continue
        title = a.title or _nominative(
            sorted(a.names, key=lambda n: (len(n), n))[0] if a.names else a.key
        )
        if (
            a.last_name
            and a.title
            and name_key(a.last_name[1]) != a.key
            and a.key.startswith("закон")
        ):
            title = _nominative(a.last_name[1])  # renamed, or a slip in the promulgated title
        if a.current:
            title = a.current  # read in ДВ (census facts)
        if a.base_mat:
            ev = f"promulgated in the index ({a.base_date}, idMat={a.base_mat})"
        else:
            ev = "promulgated before the index"
        ev += f"; last named with a note {a.last_seen()}; no repeal found"
        if not a.base_mat and a.last_seen() < stale_before:
            ev += f"; not named since {a.last_seen()[:4]}: may have been repealed unseen"
        for r in a.renames:
            ev += f"; renamed from „{r['title']}“ by {_cite(r['renamedBy'])}"
        keep.append(
            InForce(
                id=a.id,
                title=title,
                short=acronym(title),
                kind=a.kind,
                base={
                    "year": a.base[1] if a.base else None,
                    "number": a.base[0] if a.base else None,
                    "idMat": a.base_mat,
                    "idObj": a.base_obj,
                    "date": a.base_date if a.base_mat else None,
                    "html": bool(a.base_mat) or bool(a.base_date and a.base_date >= html_from),
                },
                names=sorted(a.names | a.former),
                first_seen=a.first_seen(),
                last_seen=a.last_seen(),
                amended=a.amended(),
                evidence=ev,
                status=(
                    "in-force" if a.base_mat or a.last_seen() >= stale_before else "unconfirmed"
                ),
                former=[dict(r) for r in a.renames],
            )
        )
    keep.sort(key=lambda x: (x.base.get("year") or 0, x.base.get("number") or 0, x.title))
    return keep, out


def _quiet_since(a: Act, html_from: str) -> bool:
    """A law promulgated and last amended before the index, cited since with its full
    history note: in force, though no material of the index amends it. ЗЛС (ДВ бр.
    182/1949), whose last amendment is бр. 120/2002, is named in the index only by a КС
    decision of 2014, „(обн., ДВ, бр. 182 от 1949 г.; посл. изм. и доп., ДВ, бр. 120 от 2002
    г.)“; a law amended since would be seen amended (a citation that names a law with more
    words than its title, „… от министъра на транспорта …“, ends in a later issue)."""
    year = int(html_from[:4])
    return bool(
        a.base
        and a.base[1] < year
        and a.noted_last is not None
        and a.noted_last != a.base  # a history note, not a bare promulgation
        and a.noted_last[1] < year
        and not a.repealed
        and not a.not_law
    )


def _nominative(name: str) -> str:
    """„Закона за X“ → „Закон за X“; „Кодекса на труда“ → „Кодекс на труда“; an adjective
    led title is left as printed (its nominative needs the base material's title)."""
    n = normalize_inline(name)
    n = re.sub(r"^Закона\b", "Закон", n)
    n = re.sub(r"^Кодекса\b", "Кодекс", n)
    n = re.sub(r"^Конституцията\b", "Конституция", n)
    return n


def write(rows: list[Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            d = asdict(r) if not isinstance(r, dict) else r
            f.write(json.dumps(d, ensure_ascii=False) + "\n")


__all__ = ["Act", "InForce", "apply_facts", "build", "in_force", "load_facts", "write"]
