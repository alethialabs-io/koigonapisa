# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Consolidation engine: apply typed amendment ops to an act's unit tree.

Discipline (docs/METHODOLOGY.md §3): every op checks that what it changes is
actually there *before* it changes anything: the old words, the anchor, the unit
to replace, repeal or renumber, a free slot for an insertion. If the check fails
the op is **not** applied. The affected unit is marked ``partial`` instead, and
the failure is logged with its reason. Nothing is applied silently or by
guesswork.

Lineage: every unit carries an integer content identity. Text amendments
(words, wholesale "се изменя така") keep it. Renumbering („досегашната ал. 3
става ал. 4“) moves it with the unit to the new path. Inserted units get a fresh
one. The kernel's ``misdirected`` check compares lineages.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from typing import Literal

from murtvi.legal.alphabet import letter_index
from murtvi.legal.paths import RANK, ZONES, parse_heading, path_slug
from murtvi.model import Path, Segment, Zone
from murtvi.parse.amending import AmendOp
from murtvi.parse.structure import ParsedAct

Status = Literal["live", "repealed"]
Consolidation = Literal["verbatim", "derived", "partial"]
ChangeType = Literal["enacted", "amended", "inserted", "renumbered", "repealed"]


@dataclass(frozen=True)
class Change:
    """Why a unit looks the way it does: which source, which instruction."""

    type: ChangeType
    source: str  # source id (see timeline.Source)
    by: Path = ()  # instruction path inside the amending act
    by_label: str = ""
    raw: str = ""  # the instruction text, for anchors
    prev: Path | None = None  # previous path, for renumbering


@dataclass
class Node:
    path: Path
    text: str
    heading: str | None = None
    lineage: int = 0
    status: Status = "live"
    consolidation: Consolidation = "verbatim"
    change: Change | None = None
    parent: str | None = None
    #: Bumped whenever the unit's words are (re-)enacted as a whole; references
    #: in it are then new acts of the legislator (for ``Reference.intended``).
    enactment: int = 0

    @property
    def slug(self) -> str:
        return path_slug(self.path)


@dataclass
class Step:
    """The outcome of one op."""

    op: AmendOp
    source: str
    ok: bool
    reason: str | None = None
    touched: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class StepError(Exception):
    """An op's precondition failed; the op is not applied."""


# --------------------------------------------------------------------------- helpers


def is_prefix(prefix: Path, path: Path) -> bool:
    return len(prefix) <= len(path) and tuple(path[: len(prefix)]) == tuple(prefix)


_ZONE_ORDER: dict[Zone | None, int] = {None: 0, **{z: i + 1 for i, z in enumerate(ZONES)}}


def order_key(path: Path) -> tuple[tuple[int, int, int, int, int], ...]:
    """Document order: body, then ДР/ПР/ЗР/ПЗР/ПДР; within a level by number."""
    out = []
    for i, s in enumerate(path):
        z = _ZONE_ORDER.get(s.zone, 0) if s.t == "sec" else 0
        out.append((z if i == 0 else 0, RANK[s.t], s.n, s.s, s.sup))
    return tuple(out)


_PARA_RE = re.compile(r"^\((\d+)([а-я])?\)\s*(.*)$")
_ITEM_RE = re.compile(r"^(\d+)([а-я])?\.(?!\d)\s*(\S.*)$")
_LETTER_RE = re.compile(r"^([а-я])\)\s*(\S.*)$")
_ART_RE = re.compile(r"^(?:Чл\.|Член)\s*(\d+)([а-я])?\.\s*(.*)$")
_SEC_RE = re.compile(r"^§\s*(\d+)([а-я])?\.\s*(.*)$")


def _sfx(ch: str | None) -> int:
    return letter_index(ch) if ch else 0


@dataclass
class PNode:
    path: Path
    text: str
    heading: str | None = None


def strip_outer_quotes(lines: list[str]) -> list[str]:
    """Remove the „ that opens and the “ that closes a quoted block."""
    if not lines:
        return []
    out = list(lines)
    if out[0].startswith("„"):
        out[0] = out[0][1:]
    last = out[-1]
    m = re.search(r"“\s*[.;,]?\s*$", last)
    if m:
        out[-1] = last[: m.start()]
    return [x.strip() for x in out if x.strip()]


def parse_payload(lines: list[str], anchor: Path, zone: Zone | None = None) -> list[PNode]:
    """Parse quoted new text into units placed under ``anchor``.

    ``anchor`` is the parent of the first unit (``чл. 20, ал. 1`` for a new т. 2).
    Text without a leading designator becomes a node with an empty path: the new
    wording of the target itself.
    """
    body = strip_outer_quotes(lines)
    nodes: list[PNode] = []
    art: Path | None = None
    para: Path | None = None
    item: Path | None = None
    pending: str | None = None
    for i, line in enumerate(body):
        nxt = body[i + 1] if i + 1 < len(body) else ""
        if m := _ART_RE.match(line):
            art = (Segment(t="art", n=int(m.group(1)), s=_sfx(m.group(2))),)
            para = item = None
            rest = m.group(3)
            nodes.append(PNode(art, "", pending))
            pending = None
            if mp := _PARA_RE.match(rest):
                para = (*art, Segment(t="para", n=int(mp.group(1)), s=_sfx(mp.group(2))))
                nodes.append(PNode(para, mp.group(3)))
            else:
                nodes[-1].text = rest
        elif m := _SEC_RE.match(line):
            art = (Segment(t="sec", n=int(m.group(1)), s=_sfx(m.group(2)), zone=zone),)
            para = item = None
            nodes.append(PNode(art, m.group(3)))
        elif m := _PARA_RE.match(line):
            parent = art if art is not None else anchor
            para = (*parent, Segment(t="para", n=int(m.group(1)), s=_sfx(m.group(2))))
            item = None
            nodes.append(PNode(para, m.group(3)))
        elif m := _ITEM_RE.match(line):
            parent = para or art or anchor
            item = (*parent, Segment(t="item", n=int(m.group(1)), s=_sfx(m.group(2))))
            nodes.append(PNode(item, m.group(3)))
        elif m := _LETTER_RE.match(line):
            parent = item or para or art or anchor
            nodes.append(
                PNode((*parent, Segment(t="letter", n=letter_index(m.group(1)))), m.group(2))
            )
        elif (h := parse_heading(line)) is not None and RANK[h[0].t] < 0:
            nodes.append(PNode((h[0],), "", h[1] or None))
        elif _ART_RE.match(nxt) and not line.endswith((".", ";", ":", ",")):
            pending = line  # article heading ("Временни мерки")
        elif nodes:
            nodes[-1].text = f"{nodes[-1].text} {line}".strip()
        else:
            nodes.append(PNode((), line))
    return nodes


_SENTENCE_ORD = {"първо": 1, "второ": 2, "трето": 3, "четвърто": 4, "пето": 5, "шесто": 6}
_SENTENCE_RE = re.compile(r"изречение\s+(първо|второ|трето|четвърто|пето|шесто|последно)", re.I)
_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[А-Я„(])")


def _sentence_span(text: str, which: str) -> tuple[int, int] | None:
    starts = [0, *(m.end() for m in _SPLIT_RE.finditer(text))]
    spans = [
        (a, (starts[i + 1] if i + 1 < len(starts) else len(text))) for i, a in enumerate(starts)
    ]
    k = len(spans) if which == "последно" else _SENTENCE_ORD[which]
    return spans[k - 1] if 0 < k <= len(spans) else None


def _tidy(text: str) -> str:
    t = re.sub(r"\s{2,}", " ", text)
    t = re.sub(r"\s+([,.;:])", r"\1", t)
    t = re.sub(r",\s*,", ",", t)
    t = re.sub(r"([;,:])\1+", r"\1", t)
    return t.strip()


# --------------------------------------------------------------------------- state


@dataclass
class ActState:
    nodes: dict[str, Node] = field(default_factory=dict)
    next_lineage: int = 1
    enactments: int = 0

    # -- construction ---------------------------------------------------------------

    @classmethod
    def from_parsed(cls, act: ParsedAct, source: str) -> ActState:
        st = cls()
        for u in act.units:
            st.nodes[u.slug] = Node(
                path=u.path,
                text=" ".join(u.text_lines),
                heading=u.heading,
                lineage=st._fresh(),
                change=Change("enacted", source),
                parent=u.parent,
            )
        return st

    def _fresh(self) -> int:
        n = self.next_lineage
        self.next_lineage += 1
        return n

    def _enact(self) -> int:
        self.enactments += 1
        return self.enactments

    # -- queries ----------------------------------------------------------------------

    def get(self, path: Path) -> Node | None:
        return self.nodes.get(path_slug(path))

    def live(self, path: Path) -> Node | None:
        n = self.get(path)
        return n if n is not None and n.status == "live" else None

    def subtree(self, path: Path) -> list[Node]:
        return sorted(
            (n for n in self.nodes.values() if is_prefix(path, n.path)),
            key=lambda n: order_key(n.path),
        )

    def ordered(self) -> list[Node]:
        """Units in document order; headings sit just before their first article."""
        arts = sorted(
            (n for n in self.nodes.values() if not _is_heading(n)), key=lambda n: order_key(n.path)
        )
        out: list[Node] = []
        heads = [n for n in self.nodes.values() if _is_heading(n)]
        placed: set[str] = set()
        for a in arts:
            if len(a.path) == 1 and a.parent:
                chain = _heading_chain(self, a.parent)
                for h in chain:
                    if h.slug not in placed:
                        out.append(h)
                        placed.add(h.slug)
            out.append(a)
        out += [h for h in heads if h.slug not in placed]
        return out

    def nearest(self, path: Path) -> Node | None:
        for k in range(len(path), 0, -1):
            if (n := self.get(path[:k])) is not None:
                return n
        return None

    # -- apply ------------------------------------------------------------------------

    def apply(self, op: AmendOp, change: Change) -> Step:
        step = Step(op=op, source=change.source, ok=True)
        try:
            handler = _HANDLERS.get(op.kind)
            if handler is None:
                raise StepError(f"op kind '{op.kind}' cannot be applied")
            if op.note and "stacked suffix unsupported" in op.note:
                raise StepError("stacked suffix (чл. 143я¹) not encoded")
            handler(self, self._resolved(op, step), change, step)
        except StepError as e:
            step.ok = False
            step.reason = str(e)
            self.mark_partial(op, change, step)
        return step

    def _resolved(self, op: AmendOp, step: Step) -> AmendOp:
        """Targets as they exist: an elided ал. ("В чл. 6, т. 1" where only ал. 1 has
        points) is filled in when exactly one reading names a unit; "в текста преди
        т. 1" becomes the lead-in of т. 1's parent."""
        if op.kind in ("insert", "renumber"):
            return op
        lead = bool(op.note and "lead text" in op.note)
        out: list[Path] = []
        for t in op.targets:
            r = self._resolve(t, step)
            out.append(r[:-1] if lead and len(r) > 1 else r)
        return replace(op, targets=out)

    def _resolve(self, t: Path, step: Step) -> Path:
        if self.get(t) is not None:
            return t
        for i in range(1, len(t)):
            if t[i].t == "item" and t[i - 1].t in ("art", "sec"):
                head = t[:i]
                cands = [
                    (*head, n.path[i], *t[i:])
                    for n in self.nodes.values()
                    if len(n.path) == i + 1 and is_prefix(head, n.path) and n.path[i].t == "para"
                ]
                cands = [c for c in cands if self.get(c) is not None]
                if len(cands) == 1:
                    step.warnings.append(
                        f"{path_slug(t)} read as {path_slug(cands[0])} (elided ал.)"
                    )
                    return cands[0]
        return t

    def mark_partial(self, op: AmendOp, change: Change, step: Step) -> None:
        """The op could not be applied: what we hold for its target is now stale."""
        seen: set[str] = set()
        for t in [*op.targets, *op.to]:
            n = self.nearest(t)
            if n is None or n.slug in seen:
                continue
            seen.add(n.slug)
            n.consolidation = "partial"
            n.change = replace(change, type="amended")
            step.touched.append(n.slug)

    # -- op implementations -----------------------------------------------------------

    def _scope(self, op: AmendOp) -> list[Node]:
        if op.everywhere and not op.targets:
            return [n for n in self.ordered() if n.status == "live"]
        if not op.targets:
            raise StepError("no target unit")
        out: list[Node] = []
        for t in op.targets:
            if self.live(t) is None:
                raise StepError(f"target {path_slug(t)} does not exist")
            out += [n for n in self.subtree(t) if n.status == "live"]
        return out

    def _occurrences(self, nodes: list[Node], needle: str, op: AmendOp) -> list[tuple[Node, int]]:
        """(node, index) of every occurrence of ``needle`` in scope, honouring
        "изречение второ"."""
        sm = _SENTENCE_RE.search(op.raw)
        hits: list[tuple[Node, int]] = []
        if op.note and "lead text" in op.note:
            nodes = [n for n in nodes if any(n.path == t for t in op.targets)]
            sm = None
        for n in nodes:
            lo, hi = 0, len(n.text)
            if sm and nodes and n is nodes[0]:
                span = _sentence_span(n.text, sm.group(1).lower())
                if span is None:
                    continue
                lo, hi = span
            elif sm:
                continue
            i = n.text.find(needle, lo)
            while i != -1 and i + len(needle) <= hi:
                hits.append((n, i))
                i = n.text.find(needle, i + len(needle))
        return hits

    def _words(self, op: AmendOp, change: Change, step: Step) -> None:
        scope = self._scope(op)
        needle = op.anchor if op.kind == "insert-words" else op.old
        if op.kind in ("append-words", "prepend-words"):
            self._edge_words(op, change, step, scope)
            return
        assert needle is not None
        hits = self._occurrences(scope, needle, op)
        if not hits:
            raise StepError(f"text not found: „{needle}“")
        if not op.everywhere:
            for t in op.targets:
                k = sum(1 for n, _ in hits if is_prefix(t, n.path))
                if k > 1:
                    step.warnings.append(
                        f"{k} occurrences of „{needle}“ in {path_slug(t)}; all changed"
                    )
        by_node: dict[str, list[int]] = {}
        for n, i in hits:
            by_node.setdefault(n.slug, []).append(i)
        for slug, idxs in by_node.items():
            n = self.nodes[slug]
            text = n.text
            for i in sorted(idxs, reverse=True):
                text = self._edit(text, i, needle, op)
            after = _tidy(text)
            if op.kind == "replace-words" and op.new and op.new not in after:
                raise StepError("after-check failed: new words absent")
            n.text = after
            self._touch(n, change, step)

    @staticmethod
    def _edit(text: str, i: int, needle: str, op: AmendOp) -> str:
        j = i + len(needle)
        if op.kind == "replace-words":
            return text[:i] + (op.new or "") + text[j:]
        if op.kind == "delete-words":
            start = i
            if re.search(r"запетаята\s+пред", op.raw):
                start = text.rfind(",", 0, i)
                start = i if start == -1 else start
            return text[:start] + " " + text[j:]
        # insert-words
        new = op.new or ""
        if op.note and op.note.startswith("пред"):
            return text[:i] + new + " " + text[i:]
        sep = ", " if re.search(r"поставя\s+запетая", op.raw) else " "
        return text[:j] + sep + new + text[j:]

    def _edge_words(self, op: AmendOp, change: Change, step: Step, scope: list[Node]) -> None:
        targets = [n for n in scope if any(n.path == t for t in op.targets)] or scope[:1]
        new = op.new or ""
        for n in targets:
            text = n.text
            sm = _SENTENCE_RE.search(op.raw)
            lo, hi = 0, len(text)
            if sm:
                span = _sentence_span(text, sm.group(1).lower())
                if span is None:
                    raise StepError(f"sentence '{sm.group(1)}' not found")
                lo, hi = span
            seg = text[lo:hi].rstrip()
            if not seg:
                raise StepError("target has no text to extend")
            if op.kind == "prepend-words":
                out = new + " " + seg
            else:
                m = re.search(r"[.;:,]$", seg)
                trail = m.group(0) if m else ""
                core = seg[: -len(trail)] if trail else seg
                sep = ", " if re.search(r"поставя\s+запетая", op.raw) else " "
                out = core + sep + new + ("" if re.search(r"[.;:,]$", new) else trail)
            n.text = _tidy(text[:lo] + out + " " + text[hi:])
            self._touch(n, change, step)

    def _touch(self, n: Node, change: Change, step: Step, typ: ChangeType = "amended") -> None:
        if n.consolidation != "partial":
            n.consolidation = "derived"
        n.change = replace(change, type=typ)
        if n.slug not in step.touched:
            step.touched.append(n.slug)

    def _payload(self, op: AmendOp) -> list[str]:
        if op.payload:
            return op.payload
        m = re.search(r"(?:така|следния текст)\s*:\s*(„.*)$", op.raw)
        return [m.group(1)] if m else []

    def _replace(self, op: AmendOp, change: Change, step: Step) -> None:
        if not op.targets:
            raise StepError("no target unit")
        for t in op.targets:
            if self.live(t) is None:
                raise StepError(f"target {path_slug(t)} does not exist")
        payload = self._payload(op)
        if not payload:
            raise StepError("no new text")
        anchor = op.targets[0][:-1]
        zone = op.targets[0][0].zone if op.targets[0] else None
        pnodes = parse_payload(payload, anchor, zone)
        if len(pnodes) >= 1 and pnodes[0].path == () and len(op.targets) == 1:
            # bare wording: the whole text of the target, its children dropped
            pnodes = [PNode(op.targets[0], " ".join(p.text for p in pnodes), None)]
        tset = {path_slug(t) for t in op.targets}
        roots = [
            p for p in pnodes if not any(is_prefix(t, p.path) and t != p.path for t in op.targets)
        ]
        if {path_slug(p.path) for p in roots} != tset:
            got = ", ".join(path_slug(p.path) for p in roots) or "nothing"
            raise StepError(f"new text is for {got}, not {', '.join(sorted(tset))}")
        enact = self._enact()
        for t in op.targets:
            old = {n.slug: n for n in self.subtree(t)}
            root = old[path_slug(t)]
            for slug in old:
                if slug != root.slug:
                    del self.nodes[slug]
            for p in pnodes:
                if not is_prefix(t, p.path):
                    continue
                prev = old.get(path_slug(p.path))
                node = Node(
                    path=p.path,
                    text=p.text,
                    heading=p.heading
                    if p.heading is not None
                    else (prev.heading if prev else None),
                    lineage=prev.lineage if prev else self._fresh(),
                    consolidation="derived",
                    change=replace(change, type="amended" if prev else "inserted"),
                    parent=root.parent if p.path == t else path_slug(p.path[:-1]),
                    enactment=enact,
                )
                self.nodes[node.slug] = node
                step.touched.append(node.slug)

    def _insert(self, op: AmendOp, change: Change, step: Step) -> None:
        payload = self._payload(op)
        if not op.targets:
            if op.note and op.note.lower().startswith("изречени") and payload:
                raise StepError("sentence insertion without a resolvable unit")
            raise StepError(f"insertion point not understood: {op.note or op.raw[:60]}")
        if not payload:
            raise StepError("no new text")
        anchor = op.targets[0][:-1]
        if anchor and self.live(anchor) is None:
            raise StepError(f"parent {path_slug(anchor)} does not exist")
        if not anchor and RANK[op.targets[0][0].t] > 0:
            raise StepError(
                f"no parent unit for {path_slug(op.targets[0])} (annex or unresolved context)"
            )
        zone = op.targets[0][0].zone if op.targets[0] else None
        pnodes = parse_payload(payload, anchor, zone)
        if any(p.path == () for p in pnodes):
            raise StepError("new text has no designator")
        roots = [
            p for p in pnodes if not any(is_prefix(q.path, p.path) and q is not p for q in pnodes)
        ]
        want = {path_slug(t) for t in op.targets if RANK[t[-1].t] >= 0}
        got = {path_slug(p.path) for p in roots if RANK[p.path[-1].t] >= 0}
        if not want <= got and not got <= want:
            raise StepError(
                f"new text is for {', '.join(sorted(got))}, not {', '.join(sorted(want))}"
            )
        for p in pnodes:
            if (n := self.get(p.path)) is not None and n.status == "live":
                raise StepError(f"{n.slug} already exists")
        for r in roots:
            seg = r.path[-1]
            if seg.t in ("para", "item") and seg.n > 1 and seg.s == 0:
                sib = (*r.path[:-1], seg.model_copy(update={"n": seg.n - 1}))
                if self.get(sib) is None and all(q.path != sib for q in pnodes):
                    step.warnings.append(
                        f"{r.path and path_slug(r.path)} created, but "
                        f"{path_slug(sib)} does not exist"
                    )
        enact = self._enact()
        prev_parent = self._parent_for(pnodes[0].path)
        for p in pnodes:
            node = Node(
                path=p.path,
                text=p.text,
                heading=p.heading,
                lineage=self._fresh(),
                consolidation="derived",
                change=replace(change, type="inserted"),
                parent=prev_parent if len(p.path) == 1 else path_slug(p.path[:-1]),
                enactment=enact,
            )
            self.nodes[node.slug] = node
            step.touched.append(node.slug)

    def _parent_for(self, path: Path) -> str | None:
        """Heading parent of a new top-level unit: that of its predecessor."""
        if len(path) != 1:
            return path_slug(path[:-1]) if path[:-1] else None
        before = [
            n
            for n in self.nodes.values()
            if len(n.path) == 1 and not _is_heading(n) and order_key(n.path) < order_key(path)
        ]
        if not before:
            return None
        return max(before, key=lambda n: order_key(n.path)).parent

    def _renumber(self, op: AmendOp, change: Change, step: Step) -> None:
        if not op.targets and len(op.to) == 1 and re.search(r"текст", op.raw):
            self._text_to_para(op, change, step)
            return
        if not op.targets or len(op.targets) != len(op.to):
            raise StepError(f"cannot pair {len(op.targets)} old with {len(op.to)} new numbers")
        moving: list[tuple[Path, Path, list[Node]]] = []
        for src, dst in zip(op.targets, op.to, strict=True):
            if self.live(src) is None:
                gone = self.get(src) is not None
                raise StepError(f"{path_slug(src)} {'is repealed' if gone else 'does not exist'}")
            moving.append((src, dst, self.subtree(src)))
        leaving = {n.slug for _, _, ns in moving for n in ns}
        for _, dst, _ in moving:
            occ = self.get(dst)
            if occ is not None and occ.status == "live" and occ.slug not in leaving:
                raise StepError(f"{occ.slug} is occupied")
        for _, _, ns in moving:
            for n in ns:
                del self.nodes[n.slug]
        for src, dst, ns in moving:
            for n in ns:
                new_path = (*dst, *n.path[len(src) :])
                moved = replace(
                    n,
                    path=new_path,
                    change=replace(change, type="renumbered", prev=n.path),
                    consolidation="partial" if n.consolidation == "partial" else "derived",
                    parent=n.parent if n.path == src else path_slug(new_path[:-1]),
                )
                self.nodes[moved.slug] = moved
                step.touched.append(moved.slug)

    def _text_to_para(self, op: AmendOp, change: Change, step: Step) -> None:
        """ "Досегашният текст става ал. 1": the article's text and its points move
        under a new ал. 1."""
        dst = op.to[0]
        art = self.live(dst[:-1])
        if art is None:
            raise StepError(f"{path_slug(dst[:-1])} does not exist")
        kids = [n for n in self.subtree(art.path) if n is not art]
        if any(len(k.path) == len(art.path) + 1 and k.path[-1].t == "para" for k in kids):
            raise StepError(f"{art.slug} already has paragraphs")
        if not art.text and not kids:
            raise StepError(f"{art.slug} has no text")
        al = Node(
            path=dst,
            text=art.text,
            lineage=self._fresh(),
            consolidation="derived",
            change=replace(change, type="renumbered"),
            parent=art.slug,
            enactment=art.enactment,
        )
        art.text = ""
        self._touch(art, change, step)
        for k in kids:
            del self.nodes[k.slug]
        self.nodes[al.slug] = al
        step.touched.append(al.slug)
        for k in kids:
            np = (*dst, *k.path[len(art.path) :])
            moved = replace(
                k,
                path=np,
                parent=path_slug(np[:-1]),
                change=replace(change, type="renumbered", prev=k.path),
                consolidation="partial" if k.consolidation == "partial" else "derived",
            )
            self.nodes[moved.slug] = moved
            step.touched.append(moved.slug)

    def _repeal(self, op: AmendOp, change: Change, step: Step) -> None:
        if not op.targets:
            raise StepError("no target unit")
        for t in op.targets:
            n = self.get(t)
            if n is None:
                raise StepError(f"{path_slug(t)} does not exist")
            if n.status == "repealed":
                raise StepError(f"{n.slug} is already repealed")
        for t in op.targets:
            for n in self.subtree(t):
                if n.status == "live":
                    n.status = "repealed"
                    self._touch(n, change, step, "repealed")


def _is_heading(n: Node) -> bool:
    return bool(n.path) and RANK[n.path[-1].t] < 0


def _heading_chain(st: ActState, slug: str) -> list[Node]:
    chain: list[Node] = []
    cur: str | None = slug
    while cur and (h := st.nodes.get(cur)) is not None and _is_heading(h):
        chain.append(h)
        cur = h.parent
    return list(reversed(chain))


_HANDLERS = {
    "replace-words": ActState._words,
    "delete-words": ActState._words,
    "insert-words": ActState._words,
    "append-words": ActState._words,
    "prepend-words": ActState._words,
    "replace": ActState._replace,
    "insert": ActState._insert,
    "renumber": ActState._renumber,
    "repeal": ActState._repeal,
}


def apply_group(state: ActState, ops: Iterable[tuple[AmendOp, Change]]) -> list[Step]:
    """Apply the ops of one amending § in order. An insertion whose slot is still
    occupied is retried once after the rest of the § (drafters sometimes write
    "създава се нова ал. 3" before "досегашната ал. 3 става ал. 4")."""
    steps: list[Step] = []
    deferred: list[tuple[AmendOp, Change]] = []
    for op, ch in ops:
        if op.kind == "insert" and any(state.live(t) is not None for t in op.targets):
            deferred.append((op, ch))
            continue
        steps.append(state.apply(op, ch))
    steps += [state.apply(op, ch) for op, ch in deferred]
    return steps


__all__ = [
    "ActState",
    "Change",
    "Node",
    "PNode",
    "Step",
    "apply_group",
    "is_prefix",
    "order_key",
    "parse_payload",
    "strip_outer_quotes",
]
