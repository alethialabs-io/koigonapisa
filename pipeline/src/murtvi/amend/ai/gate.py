# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""The deterministic gate on a model's proposed edit (docs/AI-STEPS.md).

A proposal is a list of edits ``{unit, old, new}`` on the units of one amendment step as they
read on its in-force day. The gate accepts it only if every check holds; nothing here asks a
model anything, so the same proposal on the same text always gets the same answer. The
checks, by name (``GATE_VERSION`` changes whenever one of them does):

``unit``        each edit is on the unit the engine resolved from the instruction, or one of
                its own units (the engine's scope for a words instruction); the model never
                picks the target
``once``        each ``old`` span occurs exactly once in that scope (with „навсякъде“: at
                least once, and every unit of the scope that has it is edited)
``quote``       each ``old`` span matches a quote of the instruction: similar to it (≥ 0.80)
                or holding it, or held by it for most of its length
``numbers``     every number in an ``old`` span is a number the instruction quotes
``words``       every word an edit adds (not in its ``old`` span) is a word of the
                instruction's quotes
``together``    the edits do not overlap, and none touches words this instruction already put
                in: one instruction's edits apply at once, never one on another's result
``tidy``        the unit keeps its closing punctuation; no new „ ,“, „,,“, „, .“, double space,
                and its quotes and brackets stay balanced
``quotes-used`` each quote of the instruction is accounted for: it is the old words, an anchor
                still in the text, or in the result (each quoted new text is in the result)
``reparse``     each changed unit still reads as the one unit it is (no designator put in or
                taken out), so the act's structure and numbering are what the engine built
"""

from __future__ import annotations

import difflib
import itertools
import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

GATE_VERSION = "1"

#: The similarity of an ``old`` span to a quote that counts as the quote (``quote``).
SIMILAR = 0.80
#: A span inside a quote must cover this share of the quote (``quote``).
HELD_SHARE = 0.60


@dataclass(frozen=True)
class ScopeUnit:
    slug: str
    label: str
    text: str


@dataclass(frozen=True)
class Edit:
    unit: str
    old: str
    new: str


@dataclass(frozen=True)
class GateInput:
    """What the gate needs about one step: built from a request (``request.gate_input``)."""

    raw: str
    #: the unit the engine resolved (its slug), and that unit with its own live units
    unit: str
    scope: tuple[ScopeUnit, ...]
    #: quotes an ``old`` span must match (the op's old words or anchor; all the
    #: instruction's quotes when the parser did not read it)
    old_quotes: tuple[str, ...]
    #: quoted new text that must be in the result
    new_quotes: tuple[str, ...]
    #: every quote of the instruction (and the op's fields): the words an edit may add
    word_quotes: tuple[str, ...]
    #: quotes each of which must be accounted for (``quotes-used``)
    accounted: tuple[str, ...] = ()
    everywhere: bool = False
    #: words this instruction already put in: (unit, position, words)
    written: tuple[tuple[str, int, str], ...] = ()


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str = ""

    def to_json(self) -> dict[str, Any]:
        d: dict[str, Any] = {"name": self.name, "ok": self.ok}
        if self.detail:
            d["detail"] = self.detail
        return d


@dataclass
class GateResult:
    ok: bool
    checks: list[Check] = field(default_factory=list)
    #: the new text of every unit the edits change
    texts: dict[str, str] = field(default_factory=dict)

    def failed(self) -> list[Check]:
        return [c for c in self.checks if not c.ok]

    def to_json(self) -> dict[str, Any]:
        return {
            "version": GATE_VERSION,
            "ok": self.ok,
            "checks": [c.to_json() for c in self.checks],
        }

    def reason(self) -> str:
        bad = self.failed()
        return "; ".join(f"{c.name}: {c.detail}" if c.detail else c.name for c in bad)


# --------------------------------------------------------------------------- text helpers


def quotes(text: str) -> list[str]:
    """The outermost „…“ quotes of ``text``, inner quotes kept inside them."""
    out: list[str] = []
    depth = 0
    cur: list[str] = []
    for ch in text:
        if ch == "„":
            if depth:
                cur.append(ch)
            depth += 1
        elif ch == "“" and depth:
            depth -= 1
            if depth == 0:
                out.append("".join(cur))
                cur = []
            else:
                cur.append(ch)
        elif depth:
            cur.append(ch)
    return [q for q in out if q.strip()]


def norm(s: str) -> str:
    """Case, dashes and spaces folded; a decimal comma read as a point."""
    s = re.sub(r"[–—‒-]", "-", s.replace(" ", " "))
    s = re.sub(r"(?<=\d),(?=\d)", ".", s)
    return re.sub(r"\s+", " ", s).strip().lower()


_NUM_RE = re.compile(r"\d{1,3}(?:[  ]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?")
_WORD_RE = re.compile(r"[^\W_]+")


def numbers(s: str) -> set[str]:
    """Numbers as values: „5 000 000“ is 5000000, „19,00“ is 19.00."""
    return {re.sub(r"[  ]", "", m.group(0)).replace(",", ".") for m in _NUM_RE.finditer(s)}


def words(s: str) -> list[str]:
    return [w.lower() for w in _WORD_RE.findall(s)]


def matches_quote(span: str, quote: str) -> tuple[bool, float]:
    """Whether ``span`` is the quoted words: similar enough, holding the quote (and not much
    more), or held by it for most of its length."""
    s, q = norm(span).strip(" ,;"), norm(quote).strip(" ,;")
    if not s or not q:
        return False, 0.0
    ratio = difflib.SequenceMatcher(None, q, s, autojunk=False).ratio()
    if ratio >= SIMILAR:
        return True, ratio
    if q in s and len(s) <= 1.5 * len(q) + 20:
        return True, ratio
    if s in q and len(s) >= HELD_SHARE * len(q):
        return True, ratio
    return False, ratio


_UNTIDY = (" ,", " .", " ;", " :", ",,", ", .", ",.", "  ", "( ", " )", "„ ", " “")


def _balanced(s: str, a: str, b: str) -> bool:
    depth = 0
    for ch in s:
        if ch == a:
            depth += 1
        elif ch == b:
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def _overlaps(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def _positions(text: str, needle: str) -> list[int]:
    out: list[int] = []
    i = text.find(needle)
    while i != -1:
        out.append(i)
        i = text.find(needle, i + len(needle))
    return out


# --------------------------------------------------------------------------- the gate


def gate(inp: GateInput, edits: Sequence[Edit], reparse: Any = None) -> GateResult:
    """Run every check on ``edits``; the edits apply at once to the scope's texts.
    ``reparse(slug, text)`` returns a structure signature of a unit's text (the engine's own
    payload parser, :func:`murtvi.amend.ai.request.signature`); None skips ``reparse``."""
    checks: list[Check] = []
    by_slug = {u.slug: u for u in inp.scope}

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append(Check(name, ok, "" if ok else detail))

    if not edits:
        check("edits", False, "no edit proposed")
        return GateResult(False, checks)
    for e in edits:
        if not e.old:
            check("edits", False, "an edit with empty old words (an insertion names its anchor)")
            return GateResult(False, checks)
        if e.old == e.new:
            check("edits", False, f"„{e.old[:60]}“ left as it is")
            return GateResult(False, checks)

    # unit: the resolved unit or one of its own
    bad_units = sorted({e.unit for e in edits if e.unit not in by_slug})
    check("unit", not bad_units,
          f"{', '.join(bad_units)} not {inp.unit} or one of its units")  # fmt: skip
    if bad_units:
        return GateResult(False, checks)

    # once: each span exactly once in the scope (or, „навсякъде“, every unit that has it)
    spans: dict[str, list[tuple[int, int, str]]] = {}
    once_bad: list[str] = []
    for e in edits:
        total = sum(u.text.count(e.old) for u in inp.scope)
        here = _positions(by_slug[e.unit].text, e.old)
        if inp.everywhere:
            if not here:
                once_bad.append(f"„{e.old[:60]}“ not in {e.unit}")
            missed = [
                u.slug for u in inp.scope
                if e.old in u.text and not any(x.unit == u.slug and x.old == e.old for x in edits)
            ]  # fmt: skip
            if missed:
                once_bad.append(f"„{e.old[:60]}“ also in {', '.join(missed)}, not edited")
        elif total != 1 or len(here) != 1:
            once_bad.append(f"„{e.old[:60]}“ occurs {total}× in the scope")
        for i in here if inp.everywhere else here[:1]:
            spans.setdefault(e.unit, []).append((i, i + len(e.old), e.new))
    check("once", not once_bad, "; ".join(once_bad))

    # quote: each span is quoted words
    qbad: list[str] = []
    for e in edits:
        best = max((matches_quote(e.old, q) for q in inp.old_quotes), default=(False, 0.0),
                   key=lambda x: (x[0], x[1]))  # fmt: skip
        if not best[0]:
            qbad.append(f"„{e.old[:60]}“ matches no quote (similarity {best[1]:.2f})")
    check("quote", not qbad, "; ".join(qbad))

    # numbers: every number in a span is quoted
    quoted_numbers = {n for q in inp.word_quotes for n in numbers(q)}
    nbad = [f"„{e.old[:60]}“: {', '.join(sorted(numbers(e.old) - quoted_numbers))}"
            for e in edits if numbers(e.old) - quoted_numbers]  # fmt: skip
    check("numbers", not nbad, "numbers not quoted: " + "; ".join(nbad))

    # words: every added word is a quoted word
    quoted_words = {w for q in inp.word_quotes for w in words(q)}
    wbad: list[str] = []
    for e in edits:
        added = Counter(words(e.new)) - Counter(words(e.old))
        stray = sorted(w for w in added if w not in quoted_words)
        if stray:
            wbad.append(f"„{e.new[:60]}“ adds {', '.join(stray)}")
    check("words", not wbad, "; ".join(wbad))

    # together: no overlap, nothing written earlier by this instruction touched
    tbad: list[str] = []
    for slug, ss in spans.items():
        ss.sort()
        for x, y in itertools.pairwise(ss):
            if _overlaps(x[:2], y[:2]):
                tbad.append(f"edits overlap in {slug}")
        for wslug, start, w in inp.written:
            if wslug != slug:
                continue
            for s in ss:
                if _overlaps(s[:2], (start, start + len(w))):
                    tbad.append(f"„{w[:40]}“ in {slug} was put in by this instruction")
    check("together", not tbad, "; ".join(sorted(set(tbad))))

    if not all(c.ok for c in checks):
        return GateResult(False, checks)

    # apply at once
    texts: dict[str, str] = {}
    for slug, ss in spans.items():
        t = by_slug[slug].text
        for i, j, new in sorted(ss, reverse=True):
            t = t[:i] + new + t[j:]
        texts[slug] = t

    # tidy
    ybad: list[str] = []
    for slug, t in texts.items():
        was = by_slug[slug].text
        end = was.rstrip()[-1:]
        if end and end in ".;:" and t.rstrip()[-1:] != end:
            ybad.append(f"{slug} loses its closing „{end}“")
        for pat in _UNTIDY:
            if t.count(pat) > was.count(pat):
                ybad.append(f"{slug} gets „{pat}“")
        for op_, cl in (("„", "“"), ("(", ")")):
            if _balanced(was, op_, cl) and not _balanced(t, op_, cl):
                ybad.append(f"{slug}: {op_}{cl} unbalanced")
        if not t.strip():
            ybad.append(f"{slug} left without text")
    check("tidy", not ybad, "; ".join(ybad))

    # quotes-used: each quote is the old words, an anchor still there, or in the result
    after = norm(" ".join(texts.get(u.slug, u.text) for u in inp.scope))
    before = norm(" ".join(u.text for u in inp.scope))
    ubad: list[str] = []
    for q in inp.new_quotes:
        if norm(q) not in after:
            ubad.append(f"new text „{q[:60]}“ not in the result")
    for q in inp.accounted:
        nq = norm(q)
        if nq in after or nq in before:
            continue
        if any(matches_quote(e.old, q)[0] for e in edits):
            continue
        ubad.append(f"„{q[:60]}“ unaccounted for")
    check("quotes-used", not ubad, "; ".join(ubad))

    # reparse: each changed unit still reads as the one unit it is
    if reparse is not None:
        rbad = [slug for slug, t in texts.items()
                if reparse(slug, t) != reparse(slug, by_slug[slug].text)]  # fmt: skip
        check("reparse", not rbad, f"{', '.join(rbad)} no longer reads as one unit")

    ok = all(c.ok for c in checks)
    return GateResult(ok, checks, texts if ok else {})


def edits_from(proposal: dict[str, Any]) -> list[Edit]:
    """The edits of a structured proposal (``{"applicable", "edits": [{unit, old, new}]}``)."""
    return [Edit(str(e["unit"]), str(e["old"]), str(e["new"])) for e in proposal.get("edits") or []]


def all_quotes(*texts: Iterable[str | None]) -> tuple[str, ...]:
    seen: list[str] = []
    for group in texts:
        for t in group:
            if t and t not in seen:
                seen.append(t)
    return tuple(seen)
