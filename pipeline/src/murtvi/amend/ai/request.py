# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""A step dossier: one failed step as the proposal's author reads it, and its content key.

The dossier holds everything a proposal depends on (the instruction, the engine's reading of
it, the resolved unit's text and its own units' on the step's in-force day, the words this
instruction already put in) and, for the reader only, the quotes, the context and the
engine's reason. Its key, a sha256 of the canonical JSON of the fields a proposal depends on,
names the proposal in the store: the same step on the same text has the same key in every
run, so a proposal is written once.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from murtvi.amend.ai.gate import GateInput, ScopeUnit, all_quotes, quotes
from murtvi.amend.engine import parse_payload
from murtvi.legal.paths import parse_slug, path_slug

#: The dossier's layout. Part of every key.
SCHEMA = 1
#: The brief proposal authors follow (:data:`BRIEF`); bumped when it changes. Recorded on
#: each proposal, not part of the key.
BRIEF_VERSION = "1"

#: The fields a dossier's key is made of: what a proposal depends on, and nothing a batch
#: names afresh (an act's slug and its amending laws' ids come from its short name, which a
#: census can change). Two steps with the same instruction on the same texts are one key and
#: one proposal. The rest (act, source, quotes, context, the engine's reason, the day,
#: labels) are for the reader.
KEY_FIELDS = ("schema", "instruction", "raw", "op", "unit", "scope", "written")

BRIEF = """\
You apply one amendment instruction of a Bulgarian amending law, as promulgated in the Държавен
вестник, to the text of the provision it amends. The deterministic consolidation engine has
already resolved which provision the instruction targets, and failed to apply it: usually the
quoted words differ slightly from the text as it stands (a preposition or comma more or less, a
decimal comma for a point, a range written with the unit once, an institution named by a later
name), or the parser does not read the instruction's wording.

Write the edits that carry out the instruction on the units of the dossier, as exact
substrings:
- unit: the slug of one of the dossier's units.
- old: copied character for character from that unit's text. It must occur exactly once in all
  the dossier's texts, unless the instruction says „навсякъде“ (then every occurrence in that
  unit changes, and every unit that has it needs its own edit). Take the quoted words as they
  stand in the text, with the punctuation they carry, and no more context than makes them
  unique; several anchors are several edits.
- new: what replaces old. Only words from the instruction's quotes, plus words of old you keep.
  An insertion is old = the anchor words, new = the anchor with the inserted words. A deletion
  has new = "" (or the punctuation that must stay).
- All edits apply at once to the text as given. Never edit words another edit puts in, nor
  words the dossier lists as already put in by this instruction.
- Keep the text tidy: the unit's closing punctuation, single spaces, no space before a comma or
  a period, balanced quotation marks.
- Never add or remove a designator (ал., т., буква) or change the structure.
- Do only what the instruction says for this provision; leave out its parts that concern other
  provisions or that the engine already applied.

If the instruction cannot be carried out faithfully on these texts (the words it names are not
there in a recognisable form, its numbers differ from the text's, or it needs a provision the
dossier does not give), write applicable=false with no edits. A wrong edit is far worse than
none: the deterministic gate checks every edit, and a step left unapplied is simply reported as
such. note: one sentence on what you did or why not.

Check each proposal with `python -m murtvi.amend.ai check` before it is committed; if the gate
refuses it, write one corrected proposal (a second line with the same key) or applicable=false."""

#: The proposal's shape (one line of the store, ``proposal``)
PROPOSAL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "applicable": {"type": "boolean"},
        "edits": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "unit": {"type": "string"},
                    "old": {"type": "string"},
                    "new": {"type": "string"},
                },
                "required": ["unit", "old", "new"],
                "additionalProperties": False,
            },
        },
        "note": {"type": "string"},
    },
    "required": ["applicable", "edits", "note"],
    "additionalProperties": False,
}


def canonical(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def request_key(req: dict[str, Any]) -> str:
    return sha256(canonical({k: req.get(k) for k in KEY_FIELDS}))


def op_fields(op: Any) -> dict[str, Any]:
    """The engine's reading of the instruction (an ``AmendOp``), as shown to the model."""
    d: dict[str, Any] = {"kind": op.kind}
    for k in ("old", "new", "anchor", "sentence", "note"):
        if (v := getattr(op, k)) is not None:
            d[k] = v
    if op.everywhere:
        d["everywhere"] = True
    return d


def gate_input(req: dict[str, Any]) -> GateInput:
    """The gate's view of a request: the quotes the spans must match and the words they may
    add. A words op the parser read: its old words (or anchor) and its new words; an
    instruction it did not read: every quote of the instruction."""
    op = req["op"]
    raw = req["raw"]
    rq = quotes(raw)
    if op["kind"] == "unparsed":
        old_q = tuple(rq)
        new_q: tuple[str, ...] = ()
        accounted = tuple(rq)
    else:
        old_q = all_quotes([op.get("old"), op.get("anchor")])
        new_q = all_quotes([op.get("new")]) if op["kind"] != "delete-words" else ()
        accounted = all_quotes(old_q, new_q)
    return GateInput(
        raw=raw,
        unit=req["unit"],
        scope=tuple(ScopeUnit(u["slug"], u.get("label", ""), u["text"]) for u in req["scope"]),
        old_quotes=old_q,
        new_quotes=new_q,
        word_quotes=all_quotes(rq, [op.get("old"), op.get("new"), op.get("anchor")]),
        accounted=accounted,
        everywhere=bool(op.get("everywhere")) or "навсякъде" in raw.lower(),
        written=tuple((w[0], int(w[1]), w[2]) for w in req.get("written") or []),
    )


def signature(slug: str, text: str) -> tuple[str, ...]:
    """How the engine's payload parser reads a unit's text placed where the unit is: the
    paths it finds (one bare node for plain wording)."""
    try:
        path = parse_slug(slug)
        zone = path[0].zone if path else None
        nodes = parse_payload([text], tuple(path[:-1]), zone)
    except Exception as e:  # any failure to read it is a different reading
        return ("error", type(e).__name__)
    return tuple(path_slug(n.path) for n in nodes)


def render(req: dict[str, Any]) -> str:
    """A dossier as Markdown, for the proposal's author."""
    op = req["op"]
    ctx = req.get("context") or {}
    lines = [
        f"### {req['act']} · {req.get('label') or req['unit']} · {req['source']}, "
        f"{req.get('instruction') or ''} (in force {req.get('inForce') or '?'})",
        "",
        f"key: `{req['key']}`",
        "",
        "Instruction:",
        "",
        f"> {req['raw']}",
        "",
        "Quotes: " + ("; ".join(f"„{q}“" for q in req.get("quotes") or []) or "none"),
        "",
        "The engine's reading: `" + canonical(op) + "`",
        f"Why the engine could not apply it: {req.get('failure') or 'not read'}",
    ]
    if ctx.get("parent"):
        p = ctx["parent"]
        lines += ["", f"Context, the unit above ({p['slug']}): {p['text']}"]
    if ctx.get("lead"):
        lines += ["", f"Context, the instruction's lead-in: {ctx['lead']}"]
    lines += ["", f"The units (resolved: {req['unit']}), as they read that day:", ""]
    lines += [f"- `{u['slug']}` {u.get('label') or ''}: {u['text']}" for u in req["scope"]]
    if req.get("written"):
        lines += ["", "Words this instruction already put in (do not edit them):", ""]
        lines += [f"- `{w[0]}` „{w[2]}“" for w in req["written"]]
    return "\n".join(lines)
