# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Blast radius of a draft bill (#86): which references across the corpus would it break?

A bill on parliament.bg is an RTF file: the cover letter, the draft law ("Проект /
ЗАКОН / ЗА изменение … на <act>"), and the motives. The draft's § instructions are read
with the same parser that reads promulgated laws. Against the act as it stands today
(the export), a reference in force now breaks when the bill

* repeals the unit it points to, or a unit above it;
* renumbers it (the citation would then name a different unit, or none);
* sets a unit's text anew without one of its current parts ("т. 10 се изменя така: …"
  with only б. „а“ and „б“, while something cites т. 10, б. „в“).

The report never says a reference is fine because the bill reads it fine: an instruction
the parser cannot read is listed, so a reader knows what was not checked.
"""

from __future__ import annotations

import re
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from murtvi.amend.instructions import ops_for_act, split_instructions
from murtvi.legal.alphabet import index_letter
from murtvi.legal.paths import format_path, path_slug
from murtvi.parse.normalize import normalize_inline
from murtvi.parse.rtf import rtf_text


def bill_text(raw: bytes, filename: str) -> str:
    """Plain text of a bill file: RTF (Council of Ministers) or PDF (MPs)."""
    if filename.lower().endswith(".rtf"):
        return rtf_text(raw)
    with tempfile.TemporaryDirectory() as d:
        pdf = Path(d) / "bill.pdf"
        pdf.write_bytes(raw)
        out = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), "-"],
            capture_output=True,
            check=True,
        )
    # -layout keeps indentation; a line per printed line is what the parser expects
    return out.stdout.decode("utf-8", errors="replace")


def draft_lines(text: str) -> list[str]:
    """The lines of the draft law inside a bill: from "З А К О Н" to the motives."""
    lines = [normalize_inline(x) for x in text.splitlines()]
    lines = [x for x in lines if x]
    start = next(
        (
            i
            for i, x in enumerate(lines)
            if re.fullmatch(r"З\s*А\s*К\s*О\s*Н|ЗАКОН|КОДЕКС|К\s*О\s*Д\s*Е\s*К\s*С", x)
        ),
        0,
    )
    end = next(
        (i for i, x in enumerate(lines) if i > start and re.match(r"^М\s*О\s*Т\s*И\s*В\s*И\b", x)),
        len(lines),
    )
    return lines[start:end]


@dataclass
class Break:
    source: str  # "zop/chl-12/al-3"
    target: str  # "zdvp/chl-150a/al-2/t-10/b-v"
    why: str  # "repealed by § 3", …
    by: str  # the bill's §
    #: The bill also changes the citing provision (it may fix the reference itself).
    source_changed: bool = False


@dataclass
class BlastReport:
    act: str
    as_of: str
    changed: list[tuple[str, str, str]] = field(default_factory=list)  # (§, kind, unit)
    breaks: list[Break] = field(default_factory=list)
    unread: list[str] = field(default_factory=list)


_DESIGNATOR = {
    "para": lambda n: rf"\({n}\)",
    "item": lambda n: rf"{n}\.",
    "letter": lambda n: rf"{n}\)",
}


def _payload_has(payload: list[str], seg: dict[str, Any]) -> bool:
    """Whether a unit's new text still has the part ``seg`` (an ал., т. or буква)."""
    t, n = seg["t"], seg["n"]
    if t == "letter":
        n = index_letter(n) + (index_letter(seg["s"]) if seg.get("s") else "")  # подбуква „гг“
    elif seg.get("s"):
        n = f"{n}{index_letter(seg['s'])}"
    pat = _DESIGNATOR.get(t)
    if pat is None:
        return True
    rx = re.compile(r"^[„\"]?\s*" + pat(re.escape(str(n))) + r"(?:\s|$)")
    return any(rx.match(line) for line in payload)


def _at(versions: list[dict[str, Any]], day: str) -> dict[str, Any] | None:
    return next(
        (
            v
            for v in versions
            if v["span"]["from"] <= day and (not v["span"].get("to") or day < v["span"]["to"])
        ),
        None,
    )


def blast_radius(
    bill_text: str,
    act: dict[str, Any],
    references: list[dict[str, Any]],
    *,
    title: str,
    genitive: str,
    as_of: str,
) -> BlastReport:
    """The bill against the act as it stands on ``as_of`` and the references in force that
    day (``references``: those of every act in the corpus, which cite this one or not)."""
    slug = act["summary"]["slug"]
    rep = BlastReport(slug, as_of)
    lines = draft_lines(bill_text)
    located, _ = ops_for_act(
        split_instructions(lines), own=True, target_title=title, target_genitive=genitive
    )
    units = {u["slug"]: u for u in act["units"]}
    live_now = {
        s for s, u in units.items() if (v := _at(u["versions"], as_of)) and v["status"] == "live"
    }
    touched: set[str] = set()
    gone: dict[str, tuple[str, str]] = {}  # unit slug → (why, §)
    for loc in located:
        op, sec = loc.op, loc.top.label
        for t in op.targets:
            rep.changed.append((sec, op.kind, format_path(t)))
            touched.add(path_slug(t))
        if op.kind == "unparsed":
            rep.unread.append(f"{sec}: {op.raw[:160]}")
        elif op.kind == "repeal":
            for t in op.targets:
                gone[path_slug(t)] = (f"отменена с {sec}", sec)
        elif op.kind == "renumber":
            for t, to in zip(op.targets, op.to, strict=False):
                gone[path_slug(t)] = (f"преномерирана на {format_path(to)} с {sec}", sec)
        elif op.kind == "replace" and op.payload:
            for t in op.targets:
                base = path_slug(t)
                for s, u in units.items():
                    if not s.startswith(base + "/") or s.count("/") != base.count("/") + 1:
                        continue
                    if s in live_now and not _payload_has(op.payload, u["path"][-1]):
                        gone[s] = (f"липсва в новия текст на {format_path(t)} ({sec})", sec)
    for r in references:
        if r["tgt"]["act"] != slug or not r["tgt"].get("slug"):
            continue
        live = r.get("live") or {}
        if not (live.get("from", "") <= as_of and (not live.get("to") or as_of < live["to"])):
            continue
        unit = r["tgt"]["slug"]
        if unit not in live_now:
            continue  # already broken that day: not this bill's doing
        hit = next((g for g in gone if unit == g or unit.startswith(g + "/")), None)
        if hit is None:
            continue
        why, sec = gone[hit]
        src_act, src_unit = r["src"]["act"], r["src"]["slug"]
        own = src_act == slug and any(
            src_unit == t or src_unit.startswith(t + "/") for t in touched
        )
        rep.breaks.append(Break(f"{src_act}/{src_unit}", f"{slug}/{unit}", why, sec, own))
    return rep


def report_markdown(rep: BlastReport, *, bill: str, title: str) -> str:
    out = [f"# {bill}: {title}", ""]
    if not rep.changed:
        # a scanned bill (MPs' bills are often image-only PDFs) or a text the parser does not
        # know: saying "nothing breaks" would be a false all-clear
        out.append(
            "No amending instruction could be read from the bill (a scanned PDF has no "
            "text): nothing was checked."
        )
        return "\n".join(out)
    out.append(f"Instructions read: {len(rep.changed)} changes to {rep.act} (as of {rep.as_of}).")
    if rep.unread:
        out.append(f"Not read ({len(rep.unread)}), so not checked:")
        out += [f"- {u}" for u in rep.unread]
    out.append("")
    if not rep.breaks:
        out.append("No reference in force on that day would break.")
    else:
        open_ = [b for b in rep.breaks if not b.source_changed]
        own = [b for b in rep.breaks if b.source_changed]
        out.append(f"References that would break and the bill does not touch: {len(open_)}")
        out += [f"- {b.source} → {b.target}: {b.why}" for b in open_]
        if own:
            out.append("")
            out.append(f"Would break, but the bill rewrites the citing unit (check it): {len(own)}")
            out += [f"- {b.source} → {b.target}: {b.why}" for b in own]
    return "\n".join(out)
