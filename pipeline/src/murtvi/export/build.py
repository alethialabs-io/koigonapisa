# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Rebuild an act from ДВ, extract its references, judge them, write the export.

``murtvi export ACT`` → ``data/export/acts/{slug}.json`` + ``index.json`` +
``graph.json`` (schema-valid), and ``data/export/consolidation/{slug}.json``,
the step log: every amendment op, whether it applied, and why not.

Findings are the kernel's verdicts (``certify.semantics.check``, the mirror of
``Check.lean``) on every reference live at ``asOf``. Out-of-scope citations
(acts outside the corpus) are never findings (METHODOLOGY §2). Tiers follow
METHODOLOGY §4: nothing is ``proven`` before the first human review round.
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import re
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path as FsPath
from typing import Any, Literal

import jsonschema
import yaml
from referencing import Registry as SchemaRegistry
from referencing import Resource

from murtvi import config
from murtvi.amend import ocr
from murtvi.amend.ai import provenance
from murtvi.amend.ai.applier import AiApplier
from murtvi.amend.ai.store import store_from_env
from murtvi.amend.engine import (
    ActState,
    Change,
    StepRescuer,
    is_prefix,
    order_key,
    parse_payload,
)
from murtvi.amend.instructions import (
    Instruction,
    Located,
    _norm_name,
    act_genitive,
    ops_for_act,
    split_instructions,
)
from murtvi.certify import lean
from murtvi.certify import semantics as sem
from murtvi.export import aireview, lawyerreview
from murtvi.export.spent import spent_refs
from murtvi.legal.alphabet import index_letter, letter_index, transliterate
from murtvi.legal.ordinals import from_roman
from murtvi.legal.paths import (
    ZONES,
    format_path,
    is_subletter,
    letter_text,
    parse_citation,
    parse_heading,
    parse_slug,
    path_slug,
)
from murtvi.model import (
    Act,
    ActSummary,
    Anchor,
    BrokenSince,
    Cause,
    Coverage,
    Deliberate,
    DeliberateRule,
    DvIssue,
    Explanation,
    Finding,
    FindingCounts,
    Graph,
    GraphEdge,
    GraphNode,
    Health,
    HeldBack,
    Index,
    LexifinaKind,
    Path,
    Reference,
    Segment,
    TimelineEntry,
    Timing,
    TimingCase,
    Totals,
    Unit,
    UnitRef,
    Version,
    dump,
)
from murtvi.parse.amending import (
    _CTX_ACT_RE,
    _MONTHS,
    PARTIAL_NOTE,
    AmendOp,
    _citations,
    _Ctx,
    _expand,
    about_spans,
    classify_text,
    extract_in_force,
)
from murtvi.parse.dvpdf import denominate_leva, ocr_glue, sections_read_as_digits
from murtvi.parse.ks import _OPERATIVE_RE as KS_OPERATIVE_RE
from murtvi.parse.ks import _VOIDS_RE as KS_VOIDS_RE
from murtvi.parse.ks import is_vas_ruling, ks_ops
from murtvi.parse.normalize import normalize_inline
from murtvi.parse.seed import REPEALED_MARK, SeedDoc, read_seed, sha256_text
from murtvi.parse.structure import ParsedAct, parse_structure, text_sha256
from murtvi.refs.extract import (
    PREVIOUS_ARTICLE_RE,
    UNRESOLVED,
    extract_refs,
    previous_article,
)
from murtvi.refs.registry import Registry, load_registry
from murtvi.sources.dv import Material, fetch_material, issue_pdf_url, material_url
from murtvi.sources.fetcher import Fetcher
from murtvi.store import RawStore
from murtvi.timeline import (
    Group,
    History,
    Source,
    VersionRec,
    build_groups,
    in_force_date,
    resolve_in_force,
    run,
)

# METHODOLOGY §6
WEIGHT = {
    "act-repealed": 1.0,
    "dangling": 1.0,
    "repealed": 1.0,
    "ks-voided": 1.0,
    "orphan-delegation": 1.0,
    "misdirected": 0.8,
    "ambiguous": 0.8,
    "pending": 0.5,
    "absent": 0.5,
}
TIER_WEIGHT = {"proven": 1.0, "probable": 0.7, "signal": 0.2}


# --------------------------------------------------------------------------- recipe


@dataclass
class Recipe:
    slug: str
    base: dict[str, Any]
    amendments: list[dict[str, Any]]
    complete: dict[str, Any] = field(default_factory=dict)
    #: Official consolidated text used as the starting state (parse.seed); ``base`` unused.
    seed: dict[str, Any] | None = None
    #: Original promulgation (needed when the act starts from a seed).
    promulgated: dict[str, Any] | None = None
    #: "not-modelled": the act's annexes (forms, tables, file layouts) are not consolidated;
    #: their amending steps are logged, their units are marked partial (ППЗДДС, #28)
    annexes: str | None = None


def load_recipes(path: FsPath | None = None) -> dict[str, Recipe]:
    p = path or config.registry_path().parent / "consolidation.yaml"
    raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return {
        slug: Recipe(
            slug,
            dict(d.get("base") or {}),
            list(d.get("amendments") or []),
            dict(d.get("complete") or {}),
            d.get("seed"),
            d.get("promulgated"),
            d.get("annexes"),
        )
        for slug, d in (raw.get("acts") or {}).items()
    }


def on_day(recipe: Recipe, as_of: str) -> Recipe:
    """The recipe as it stands on ``as_of``: an amendment marked ``published`` (its ДВ
    issue's day, ISO) is left out of an export that judges on an earlier day. An as_of move
    is prepared in the recipes before it is made (docs/SCALE.md, „as_of move (runbook)“):
    the ППЗДДС amendment of ДВ бр. 116/23.12.2026 is in the recipe while the published
    export stays on 19.12.2026, unchanged byte for byte. An entry without ``published`` is
    always read."""
    kept = [a for a in recipe.amendments if str(a.get("published") or "") <= as_of]
    if len(kept) == len(recipe.amendments):
        return recipe
    return replace(recipe, amendments=kept)


def _source_slug(short: str, dv: DvIssue) -> str:
    s = transliterate(short.replace(" на ", " "))
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return f"{s}-{dv.year}-{dv.number}"


def load_pdf_lines(spec: dict[str, Any]) -> list[str]:
    """Committed text of one act cut from a pre-2003 ДВ issue PDF (parse.dvpdf),
    checked against its recorded sha256. With ``denominate: true`` amounts in old leva
    are read as denominated (parse.dvpdf.denominate_leva); the committed text stays
    the ДВ's own."""
    path = config.data_dir() / str(spec["text"])
    text: str = path.read_text(encoding="utf-8")
    if (got := sha256_text(text)) != spec["textSha256"]:
        raise ValueError(f"ДВ PDF text {path}: sha256 {got} != recorded {spec['textSha256']}")
    # a § whose sign the OCR read as a digit („61. По смисъла на този закон:“, ДВ бр. 1/2002,
    # ЗЗЛД): read as a § here too, the committed cut staying as it was made
    lines: list[str] = sections_read_as_digits([ocr_glue(x) for x in text.splitlines()])
    if spec.get("denominate"):
        small = int(spec.get("year") or 9999) < 1999
        lines = [denominate_leva(x, small=small) for x in lines]
    return lines


def _load_pdf(
    fetcher: Fetcher, spec: dict[str, Any], short: str, slug: str | None
) -> tuple[Source, list[str]]:
    pdf = spec["pdf"]
    url = issue_pdf_url(int(pdf["idFileAtt"]))
    f = fetcher.get(url)  # cache-first; the bytes must be the pinned issue PDF
    if f.sha256 != pdf["sha256"]:
        raise ValueError(f"{url}: sha256 {f.sha256} != recorded {pdf['sha256']}")
    dv = DvIssue(
        year=int(pdf["year"]), number=int(pdf["number"]), date=pdf["date"], idObj=pdf.get("idObj")
    )
    src = Source(
        id=slug or _source_slug(short, dv),
        title=spec.get("act") or short,
        short=short,
        dv=dv,
        url=url,
        sha256=f.sha256,
        id_mat=0,
    )
    # a line the cut joined wrongly ("медико-" / "социални" → "медикосоциални", ДВ бр. 36/2000)
    # is read as the recipe records it, as on an HTML page
    return src, apply_reads(load_pdf_lines(pdf), spec)


def _load_lines(
    fetcher: Fetcher, spec: dict[str, Any], short: str, slug: str | None
) -> tuple[Source, list[str]]:
    if "pdf" in spec:
        return _load_pdf(fetcher, spec, short, slug)
    src, mat = _load(fetcher, spec, short, slug)
    return src, with_pdf_annexes(int(spec["idMat"]), apply_reads(mat.lines, spec))


#: "(Забележка на редакцията: виж приложението в PDF-а на броя)" (ДВ бр. 106/2006, ЗУЗСО):
#: the HTML page leaves the material's annex to the issue's PDF
_SEE_PDF_RE = re.compile(r"^\(?Забележка на редакцията:\s*виж\s+приложени\w*\s+в\s+PDF", re.I)


def pdf_annexes(path: FsPath | None = None) -> dict[int, dict[str, Any]]:
    """``data/dvpdf/annexes.yaml``: annexes ДВ's HTML leaves to the issue's PDF, written out
    by hand from the page images (a table in the markup of
    :data:`murtvi.parse.structure.TABLE_OPEN`), by the material's idMat."""
    p = path or config.data_dir() / "dvpdf" / "annexes.yaml"
    if not p.exists():
        return {}
    raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return {int(a["idMat"]): a for a in raw.get("annexes") or []}


def with_pdf_annexes(id_mat: int, lines: list[str]) -> list[str]:
    """A material's lines with the annex its HTML leaves to the issue's PDF put in where
    the page says so (:func:`pdf_annexes`); the text is checked against its sha256."""
    spec = pdf_annexes().get(id_mat)
    if spec is None:
        return lines
    path = config.data_dir() / str(spec["text"])
    text = path.read_text(encoding="utf-8")
    if (got := sha256_text(text)) != spec["textSha256"]:
        raise ValueError(f"annex text {path}: sha256 {got} != recorded {spec['textSha256']}")
    hits = [i for i, x in enumerate(lines) if _SEE_PDF_RE.match(x.strip())]
    if len(hits) != 1:
        raise ValueError(f"idMat={id_mat}: the note on the PDF's annex found {len(hits)}×")
    return [*lines[: hits[0]], *(x for x in text.splitlines() if x.strip()), *lines[hits[0] + 1 :]]


def apply_reads(lines: list[str], spec: dict[str, Any]) -> list[str]:
    """Lines the ДВ page prints garbled, read as the recipe records them, each with its
    reason and a corrections.json entry:

        - {idMat: 175010, …, reads: [{line: "§ 42.18 към чл.3 се изменя така:",
           as: "§ 42. Приложение № 18 към чл. 95, ал. 3 се изменя така:", reason: "…"}]}

    (ДВ бр. 59/2022, ППЗДДС: the HTML drops „Приложение №“ and „95, ал.“, which turned an
    annex's replacement into one of чл. 3). The line must be found exactly, once."""
    out = list(lines)
    for r in spec.get("reads") or []:
        hits = [i for i, x in enumerate(out) if x.strip() == r["line"].strip()]
        if len(hits) != 1:
            pdf = spec.get("pdf") or {}
            where = f"idMat={spec['idMat']}" if spec.get("idMat") else pdf.get("text")
            raise ValueError(f"{where}: read „{r['line']}“ found {len(hits)}×")
        # "4. Създава се раздел I „…“." (ДВ бр. 62/2006, § 15, ЗВО): a list reads one line as
        # several, the instruction and the new heading it names inline
        out[hits[0] : hits[0] + 1] = r["as"] if isinstance(r["as"], list) else [r["as"]]
    return out


def _load(
    fetcher: Fetcher, spec: dict[str, Any], short: str, slug: str | None
) -> tuple[Source, Material]:
    f, mat = fetch_material(fetcher, int(spec["idMat"]))
    if mat.issue_number is None or mat.issue_date is None:
        raise ValueError(f"idMat={spec['idMat']}: issue number/date not found")
    dv = DvIssue(
        year=int(mat.issue_date[:4]),
        number=mat.issue_number,
        date=mat.issue_date,
        idObj=spec.get("idObj"),
    )
    src = Source(
        id=slug or _source_slug(short, dv),
        title=spec.get("act") or mat.title,
        short=short,
        dv=dv,
        url=material_url(int(spec["idMat"])),
        sha256=f.sha256,
        id_mat=int(spec["idMat"]),
    )
    return src, mat


# --------------------------------------------------------------------------- consolidate


@dataclass
class Consolidated:
    slug: str
    short: str
    title: str
    kind: str
    base: Source
    base_act: ParsedAct
    history: History
    recipe: Recipe
    #: Original promulgation; differs from ``base.dv`` when the act starts from a seed.
    promulgated: DvIssue | None = None
    seed: SeedDoc | None = None
    #: Units a seed lacks because a КС ruling before it voided them (seed "voidedBefore"):
    #: slug -> (the ruling's source, the path)
    voided_before: dict[str, tuple[Source, Path]] = field(default_factory=dict)

    @property
    def failed(self) -> list[dict[str, Any]]:
        return [s for s in self.step_log() if not s["ok"]]

    def step_log(self) -> list[dict[str, Any]]:
        out = []
        superseded = provenance.superseded(self.history.steps)
        not_modelled = self.recipe is not None and self.recipe.annexes == "not-modelled"
        for k, (g, s) in enumerate(self.history.steps):
            loc = next((x for x in g.ops if x.op is s.op), None)
            heads = [loc.top.text, loc.instruction.text] if loc is not None else []
            scope = "annex" if is_annex_op(s.op, heads) else "body"
            reason = s.reason
            if not s.ok and scope == "annex" and not_modelled:
                reason = f"annex table/form not modelled: {reason}"
            out.append(
                {
                    "scope": scope,
                    "source": g.source.id,
                    "dv": f"бр. {g.source.dv.number}/{g.source.dv.year}",
                    "url": g.source.url,
                    "instruction": g.top_label,
                    "inForce": g.in_force,
                    "inForceRule": g.rule,
                    "op": s.op.to_json(),
                    "ok": s.ok,
                    "reason": reason,
                    "touched": s.touched,
                    "warnings": s.warnings,
                    # docs/AI-STEPS.md: applied from a gated proposal, or asked and not
                    **({"by": "ai"} if s.ok and s.ai else {}),
                    **({"ai": s.ai} if s.ai else {}),
                    # failed, but a later step replaced or repealed the unit whole
                    **({"superseded": superseded[k]} if k in superseded else {}),
                }
            )
        return out


_TYPE_WORD = {
    "kodeks": "КОДЕКС",
    "konstitutsiya": "КОНСТИТУЦИЯ",
    "zakon": "ЗАКОН",
    "pravilnik": "ПРАВИЛНИК",
    "naredba": "НАРЕДБА",
}


def load_seed(spec: dict[str, Any], kind: str) -> tuple[Source, SeedDoc]:
    """Read a seed's committed plain text and check it against the recorded sha256."""
    path = config.data_dir() / spec["text"]
    text = path.read_text(encoding="utf-8")
    if (got := sha256_text(text)) != spec["textSha256"]:
        raise ValueError(f"seed {path}: sha256 {got} != recorded {spec['textSha256']}")
    doc = read_seed(text, type_word=_TYPE_WORD.get(kind, "ЗАКОН"), layout=spec.get("layout"))
    last = doc.last
    want = spec.get("through") or {}
    if want and (last.year, last.number) != (want.get("year"), want.get("number")):
        raise ValueError(
            f"seed {path}: last issue in its history is бр. {last.number}/{last.year}, "
            f"recipe says бр. {want.get('number')}/{want.get('year')}"
        )
    src = Source(
        id=f"seed-{spec['slug']}",
        title=f"Консолидиран текст ({spec['publisher']}), към ДВ бр. {last.number}/{last.year}",
        short=f"seed {spec['publisher']}",
        dv=last,
        url=spec["url"],
        sha256=spec["sha256"],
        id_mat=0,
        seed=True,
    )
    return src, doc


_PREP_END_RE = re.compile(r"(?:^|\s)(?:в|във|на|за|от|с|със|по|до|при|към|без|чрез|и|или)$", re.I)


def strike_words(text: str, words: str) -> str:
    """``text`` without ``words`` and the comma the cut leaves over: "в часове, дни" less
    "часове" is "в дни"; "държавата, независимо чия собственост е, а" less the middle is
    "държавата, а"."""
    i = text.index(words)
    head, tail = text[:i].rstrip(), text[i + len(words) :].lstrip()
    if tail.startswith(",") and (not head or head.endswith(",") or _PREP_END_RE.search(head)):
        # "държавата, независимо чия собственост е, а": one comma for the two sides; "в
        # часове, дни": the first of a list after a preposition, its comma goes with it.
        # Otherwise the comma is the sentence's ("отпуск, отложен …, правото за който")
        tail = tail[1:].lstrip()
    if not tail or tail[0] in ".;:)":
        return head.rstrip(",") + tail
    if tail[0] == ",":
        return head + tail
    return f"{head} {tail}" if head else tail


def seed_state(parsed: ParsedAct, doc: SeedDoc, src: Source) -> ActState:
    """The seed's units as an :class:`ActState`: every unit ``Change("seed")``,
    consolidation ``derived`` (not read from ДВ); units whose text is only an
    "Отм." note are repealed, dated by that note's ДВ issue."""
    st = ActState.from_parsed(parsed, src.id)
    st.seeded = True
    owner: dict[int, str] = {}
    for u in parsed.units:  # several units can start on one line: the note is the deepest's
        owner[u.line] = u.slug
    for u in parsed.units:
        n = st.nodes[u.slug]
        n.text = n.text.replace(REPEALED_MARK, "").strip()
        n.consolidation = "derived"
        n.change = Change("seed", src.id)
        notes = doc.notes.get(u.line, []) if owner.get(u.line) == u.slug else []
        rep = next((x for x in reversed(notes) if x.repealed), None)
        if rep is not None and not n.text and not u.is_heading:
            dv = None
            if rep.issue is not None:
                y, num = rep.issue
                date = doc.date_of(y, num)
                dv = DvIssue(year=y, number=num, date=date) if date else None
            for k in st.subtree(n.path):
                k.status = "repealed"
                k.change = Change("repealed", src.id, raw=f"({rep.raw})", dv=dv)
            continue
        # "(1) (… обявена за противоконституционна в частта „часове“ с РКС № 17 от 2026 г. – ДВ,
        # бр. 99 от 2026 г.) …" (КТ чл. 355): the seed prints the voided words; strike them
        # when they occur once in the unit's own text (#105)
        part = next((x for x in reversed(notes) if x.voided_words), None)
        if part is not None and part is notes[-1] and part.voided_words:
            w = part.voided_words
            if n.text.count(w) == 1:
                n.text = strike_words(n.text, w)
                n.change = Change("seed", src.id, raw=f"({part.raw})")
        # "(2) (… обявена за противоконституционна с РКС № 13 от 2022 г. – ДВ, бр. 79 от
        # 2022 г.) Който системно …" (НК чл. 329): the seed prints a voided unit's text
        void = next((x for x in reversed(notes) if x.voided), None)
        if void is not None and re.search(r"обявен\s", void.raw) and len(n.path) > 1:
            # "Чл. 259а. (Нов – …, обявен за противоконституционен с РКС № 14 от 2000 г.)
            # (1) …": "обявен" (masculine) is the article, printed on the line of its ал. 1
            n = st.nodes[path_slug(n.path[:1])]
        if void is not None and n.status == "live":
            dv = None
            if void.issue is not None:
                y, num = void.issue
                date = doc.date_of(y, num)
                dv = DvIssue(year=y, number=num, date=date) if date else None
            for k in st.subtree(n.path):
                k.status = "voided"
                k.change = Change("ks-voided", src.id, raw=f"({void.raw})", dv=dv)
    return st


def ai_applier(slug: str, registry: Registry) -> StepRescuer | None:
    """The AI step applier for an automatic act, when ``MURTVI_AI_STEPS`` names the proposal
    store (``data/review/applier``, docs/AI-STEPS.md). Curated acts are checked by a person:
    never."""
    store = store_from_env()
    if store is None or slug not in registry or registry.get(slug).curation != "automatic":
        return None
    return AiApplier(slug, store, is_annex=is_annex_op)


def consolidate(slug: str, fetcher: Fetcher, registry: Registry, recipe: Recipe) -> Consolidated:
    ract = registry.get(slug)
    ai = ai_applier(slug, registry)
    amendments = []
    for spec in recipe.amendments:
        src, lines = _load_lines(fetcher, spec, spec.get("short") or "ЗИД", None)
        if spec.get("ks"):
            src = replace(src, ks=True)
        amendments.append((src, lines))
    if recipe.seed is not None:
        seed_src, doc = load_seed({**recipe.seed, "slug": slug}, ract.kind)
        voided = voided_before(fetcher, recipe.seed, ract, doc)
        return consolidate_sources(
            slug=slug,
            short=ract.short,
            title=ract.title,
            kind=ract.kind,
            base=(seed_src, doc.lines),
            amendments=amendments,
            recipe=recipe,
            seed=doc,
            genitive=ract.genitive,
            ks_names=list(ract.forms),
            voided_before=voided,
            ai=ai,
            whole_annexes=recipe.annexes != "not-modelled",
        )
    if "unknown" in recipe.base:
        # the act's earliest text is not available: it starts from its first amendment we
        # hold, the units that amendment and later ones name put in with unknown words
        u = recipe.base["unknown"]
        dv = DvIssue.model_validate(u["from"])
        src = Source(
            id=f"unknown-{slug}",
            title=f"текстът преди ДВ, бр. {dv.number} от {dv.year} г., не е известен",
            short="неизвестен текст",
            dv=dv,
            url=str(u["url"]),
            sha256=str(u["sha256"]),
            id_mat=0,
            seed=True,
        )
        word, _, rest = ract.title.partition(" ")
        return consolidate_sources(
            slug=slug,
            short=ract.short,
            title=ract.title,
            kind=ract.kind,
            base=(src, [word.upper(), rest]),
            amendments=amendments,
            recipe=recipe,
            genitive=ract.genitive,
            ks_names=list(ract.forms),
            ai=ai,
            whole_annexes=recipe.annexes != "not-modelled",
        )
    base_src, base_lines = _load_lines(fetcher, recipe.base, ract.short, slug)
    return consolidate_sources(
        slug=slug,
        short=ract.short,
        title=ract.title,
        kind=ract.kind,
        base=(base_src, base_lines),
        amendments=amendments,
        recipe=recipe,
        genitive=ract.genitive,
        ks_names=list(ract.forms),
        ai=ai,
        whole_annexes=recipe.annexes != "not-modelled",
    )


_POSTPONE_HEAD_RE = re.compile(
    r"разпоредби\s+на\s+Закона\s+за\s+(?:изменение|допълнение)[^()]*?\s+на\s+(?P<act>[^()]+?)"
    r"\s*\(ДВ,\s*бр\.\s*(?P<n>\d+)\s+от\s+(?P<y>\d{4})\s*г\.\)"
)
_POSTPONE_OWN_RE = re.compile(
    r"^за\s+изменение(?:\s+и\s+допълнение)?\s+на\s+(?P<act>[^()]+?)"
    r"\s*\((?:обн\.,\s*)?ДВ,\s*бр\.\s*(?P<n>\d+)\s+от\s+(?P<y>\d{4})\s*г\.[^()]*\)\s*$"
)
#: "§ 1. В § 56 от преходните и заключителните разпоредби думите …" / "Параграф единствен.
#: В преходните и заключителните разпоредби в § 45 думите …" (ДВ бр. 101/2019, ЗИ на ЗСУ)
_POSTPONE_OWN_SEC_RE = re.compile(
    r"^(?:§\s*\d+|Параграф\s+единствен)\.\s*В\s+(?:§\s*(\d+)\s+от\s+преходните\s+и\s+"
    r"заключителните\s+разпоредби|преходните\s+и\s+заключителните\s+разпоредби\s+в\s+"
    r"§\s*(\d+))\s+думите"
)
#: "Параграф единствен. В преходните и заключителните разпоредби се правят следните
#: изменения:" (ДВ бр. 89/1998, on the Закон за митниците): its points move the dates
_POSTPONE_OWN_LEAD_RE = re.compile(
    r"^(?:§\s*\d+|Параграф\s+единствен)\.\s*В\s+преходните\s+и\s+заключителните\s+"
    r"разпоредби\s+се\s+правят"
)
_POSTPONE_RE = re.compile(
    r"(?:\b[Вв]\s+§\s*(?P<sec>\d+)[^„]*?)?думите\s+„(?P<old>\d{1,2}\s+\w+\s+\d{4}\s*г\.|"
    r"(?P<n>\d+|\w+)\s+(?P<unit>години|година|месеца|месец|дни|ден)\s+след\s+обнародването"
    r"[^„“]*(?:„[^„“]*)?)“\s+се\s+заменят\s+с\s+„(?:от\s+)?(?P<new>\d{1,2}\s+\w+\s+\d{4}\s*г\.)“"
)
#: "В Закона за изменение и допълнение на Закона за съдебната власт (обн., ДВ, бр. 62 от
#: 2016 г.; изм., …) в преходните и заключителните разпоредби се правят следните
#: изменения:" (ДВ бр. 11/2020, § 71); "… (ДВ, бр. 62 от 2016 г.) в § 229 от преходните и
#: заключителните разпоредби се правят …" (ДВ бр. 76/2016, § 11)
_POSTPONE_HEAD2_RE = re.compile(
    r"\bВ\s+Закона\s+за\s+(?:изменение|допълнение)[^()]*?\s+на\s+(?P<act>[^()]+?)\s*"
    r"\((?:обн\.,\s*)?ДВ,\s*бр\.\s*(?P<n>\d+)\s+от\s+(?P<y>\d{4})\s*г\.[^()]*\)\s+в\s+"
    # "… (ДВ, бр. 60 от 2023 г.) в преходните и заключителни разпоредби се правят …" (ДВ
    # бр. 84/2023, § 59)
    r"(?:(?:§\s*(?P<sec>\d+)\s+от\s+)?преходните\s+и\s+заключителн(?:ите|и)\s+разпоредби"
    # "(ДВ, бр. 98 от 2013 г.) в § 10 накрая се добавя …" (ДВ бр. 104/2013, § 5)
    r"|§\s*(?P<sec2>\d+)\s+накрая)"
)
#: "1. Създава се нова т. 2: „2. параграфи 156, 158 и 195, които влизат в сила от 1 януари
#: 2018 г.;“." (ДВ бр. 76/2016, § 11): a new in-force clause of that §; "В § 68 … накрая се
#: добавя „и § 2 - 10, … § 37 - 51, …, които влизат в сила от 1 януари 2010 г.“" (ДВ бр.
#: 32/2009 on the ЗИД на ДОПК of бр. 12/2009)
_POSTPONE_ADD_RE = re.compile(
    r"(?:Създава\s+се\s+(?:нова\s+)?т\.\s*\d+:?\s*„(?=\d+\.\s*параграф)|"
    # "в § 10 накрая се добавя „с изключение на § 7, т. 1, …, които влизат в сила от 1
    # януари 2014 г.“" (ДВ бр. 104/2013, § 5, on the ЗИД на ДОПК of бр. 98/2013)
    r"накрая\s+се\s+добавя\s+„(?:и|с\s+изключение\s+на)\s+(?=§|параграф))"
    r"(?P<clause>.+?влиза(?:т)?\s+в\s+сила.+?);?“"
)
#: "4. В § 141, т. 4 след думите „чл. 36а, ал. 5“ се поставя запетая и се добавя „която
#: влиза в сила от 1 януари 2020 г.“" (ДВ бр. 102/2019, § 61, on the ЗИД на ЗОП of бр.
#: 86/2018): a clause of its own for the words before, inside a point of that §
_POSTPONE_AFTER_RE = re.compile(
    r"В\s+§\s*(?P<sec>\d+),\s*т\.\s*(?P<pt>\d+)\s+след\s+думите\s+„(?P<after>[^“]+)“\s+се\s+"
    r"поставя\s+запетая\s+и\s+се\s+добавя\s+„(?P<clause>(?:който|която|което|които)\s+"
    r"влиза(?:т)?\s+в\s+сила[^“]+?)“"
)
#: "2. В § 30: а) в ал. 1 т. 1 се отменя;" (ДВ бр. 84/2023, § 59, on the ЗИД на ЗМИП of бр.
#: 60/2023): a point of that §'s in-force clause is repealed, so what it deferred falls
#: under the § again, from the day the repeal is in force
_POSTPONE_SEC_RE = re.compile(r"^(?:\d+\.\s*)?В\s+§\s*(?P<sec>\d+)\s*:\s*$")
_POSTPONE_REPEAL_RE = re.compile(
    r"^(?:[а-я]\)\s*|\d+\.\s*)?(?:[Вв]\s+(?:§\s*(?P<sec>\d+),?\s*)?(?:ал\.\s*\d+\s*,?\s*)?)?"
    r"(?:т\.|точка)\s*(?P<pt>\d+)\s+се\s+отменя\b"
)
_PERIOD_UNIT = {"год": "y", "мес": "m", "дн": "d", "ден": "d"}
_NUM_WORDS_BG = {"един": 1, "една": 1, "два": 2, "две": 2, "три": 3, "четири": 4, "пет": 5,
                 "шест": 6, "седем": 7, "осем": 8, "девет": 9, "десет": 10}  # fmt: skip


def _period_rule(n: str, unit: str) -> str | None:
    """ "три години" → "promulgation+3y", the rule an in-force clause of that wording has."""
    k = int(n) if n.isdigit() else _NUM_WORDS_BG.get(n.lower())
    u = next((v for p, v in _PERIOD_UNIT.items() if unit.lower().startswith(p)), None)
    return f"promulgation+{k}{u}" if k and u else None


def _bg_date(text: str) -> str | None:
    m = re.fullmatch(r"(\d{1,2})\s+(\w+)\s+(\d{4})\s*г\.", text.strip())
    if m is None or m.group(2) not in _MONTHS:
        return None
    return f"{m.group(3)}-{_MONTHS[m.group(2)]:02d}-{int(m.group(1)):02d}"


#: "параграф 194 относно чл. 360о – 360т, които влизат в сила …" (ДВ бр. 62/2016, § 229)
#: A unit that names crimes itself: "от престъпление по чл. 114а – 114с, …" (ЗАНН чл. 83а),
#: "тежки умишлени престъпления по глава първа, …" (НПК чл. 172, ал. 2)
_NAMES_CRIMES_RE = re.compile(r"престъплени\w*\s+(?:\S+\s+){0,3}?по\s+(?:чл\.|глава)")
_CLAUSE_ABOUT_RE = re.compile(r"\bотносно\s+(?P<what>(?:чл\.|член).+?)(?:,\s*(?:който|които)\s|$)")
#: "Чл. 182а.", "Чл. 260я41." (ЗКПО, ДВ бр. 110/2026: я, then a number)
_ART_LINE_RE = re.compile(r"(?:„)?Чл\.\s*(\d+)([а-я]?)(\d*)\.")


def _art_seg(m: re.Match[str]) -> Segment:
    sfx, sup = m.group(2), m.group(3)
    return Segment(t="art", n=int(m.group(1)), s=letter_index(sfx) if sfx else 0,
                   sup=int(sup) if sup else 0)  # fmt: skip


_PARA_LINE_RE = re.compile(r"„?\((\d+[а-я]?)\)")
#: ", с изключение на разпоредбите на чл. 151, ал. 5, 6, 7 и 9" after an "относно" span
_EXCEPT_RE = re.compile(
    r",\s*с\s+изключение\s+на\s+(?:разпоредбите\s+на\s+)?(?P<what>(?:чл\.|член)[^;]+)"
)


def split_by_clauses(
    located: list[Located], clauses: list[AmendOp], promulgated: str
) -> list[Located]:
    """An in-force clause on some articles of a § that creates several ("2. параграф 194
    относно чл. 360о – 360т, които влизат в сила 6 месеца след обнародването"; "3.
    параграф 194 относно чл. 360в, ал. 2, чл. 360ж, чл. 360з, ал. 1 и чл. 360м, които
    влизат в сила три години след обнародването", ДВ бр. 62/2016, § 229): those articles,
    or paragraphs, are created on their own date; the rest of the § on the § date."""
    #: (the unit "относно" qualifies, the units it names, their date, the units excepted)
    about: list[tuple[Path, list[Path], tuple[str, str], list[Path]]] = []
    others: list[AmendOp] = []
    for c in clauses:
        # each "относно" qualifies the unit named right before it: "параграф 194 относно чл.
        # 360о – 360т"; "1. параграф 10 и § 43, т. 3 относно чл. 173, ал. 8, 9 и 10, които
        # влизат в сила от 1 януари 2021 г.; 2. … § 43, т. 3 относно чл. 173, ал. 12, 13 и ал.
        # 15, т. 2, които влизат в сила от 1 юли 2022 г." (ДВ бр. 14/2022, § 51); "параграф 19
        # относно чл. 36а, ал. 5 и § 23 относно чл. 39а, ал. 2, т. 5 – 7 и 9 и ал. 3, които
        # …" (ЗИД на ЗОП, ДВ бр. 86/2018, § 141, т. 4); its units run to the next § named
        qualified: list[Path] = []
        prev = 0
        spans = about_spans(c.raw)
        for i, (a, b) in enumerate(spans):
            before = _citations(c.raw[prev:a])
            q = before[-1].start if before and not before[-1].is_range else ()
            what = c.raw[a:b].strip().removeprefix("относно")
            prev = b
            if not q or q[0].t != "sec" or not any(t == q for t in c.targets):
                continue
            date = in_force_date(promulgated, c.in_force_rule, c.in_force)
            # the exception after "… влизат в сила от …", before the next "относно"
            nxt = spans[i + 1][0] if i + 1 < len(spans) else len(c.raw)
            exc = _EXCEPT_RE.search(c.raw, b, nxt)
            units = _heading_units(what) if _HEADING_WORD_RE.match(what) else _units_of(what)
            about.append((q, units, date, _units_of(exc["what"]) if exc else []))
            qualified.append(q)
        rest_targets = [t for t in c.targets if t not in qualified]
        if not qualified:
            others.append(c)
        elif rest_targets:
            others.append(replace(c, targets=rest_targets))
    if not about:
        return located
    out: list[Located] = []
    for loc in located:
        spec = [(u, d) for q, units, d, _ in about if _names(q, loc.instruction.path)
                for u in units]  # fmt: skip
        if loc.op.kind == "insert":
            # "§ 20 относно чл. 151 влизат в сила от 19 януари 2013 г., с изключение на
            # разпоредбите на чл. 151, ал. 5, 6, 7 и 9" (ДВ бр. 54/2010, § 38) on "Създават се
            # ал. 5 – 9": the clause speaks of the new paragraphs, so ал. 8 takes its date (#106)
            gone = {path_slug(x) for q, _, _, exc in about for x in exc}
            spec += [
                (t, d)
                for q, units, d, exc in about
                if exc and _names(q, loc.instruction.path)
                for t in loc.op.targets
                if len(t) > 1 and t[-1].t == "para" and path_slug(t) not in gone
                and any(len(u) < len(t) and t[: len(u)] == u for u in units)
            ]  # fmt: skip
        if not spec:
            out.append(loc)
            continue
        # the rest of the § is in force on the § date, as if those clauses were not there
        rest = resolve_in_force(promulgated, others, loc.instruction.path)
        if loc.op.kind == "insert" and loc.op.payload and all(u[0].t in _HEADS for u, _ in spec):
            # "§ 34 относно глава тридесет и четвърта „м“ и глава тридесет и четвърта „н“,
            # раздели I и II, които влизат в сила от 1 януари 2026 г." (ЗИД на ЗКПО, ДВ бр.
            # 110/2026, § 56; the act from 1.01.2027): the chapters stand from the clause's
            # day; the articles of the units it does not name (раздел III, чл. 260я41 –
            # 260я55) are taken out to the date of the rest
            early = min(d for _, d in spec)
            late = [(a, rest) for a in _arts_outside(loc.op.payload, [u for u, _ in spec])]
            pieces = _split_insert(loc, late) if late else [loc]
            out += [x if x.in_force else replace(x, in_force=early) for x in pieces]
            continue
        if loc.op.kind == "insert" and loc.op.payload:
            # "§ 43 относно чл. 157а, ал. 4 … от 1 април 2021 г." on a new чл. 157а in force
            # from 1 юли 2021 г. (ЗИД на ЗДДС, ДВ бр. 104/2020, § 125): a paragraph cannot
            # stand before the article the op creates; it comes with it
            created = {path_slug(t) for t in loc.op.targets if t[-1].t == "art"}
            spec = [(u, d) for u, d in spec
                    if not (len(u) > 1 and path_slug(u[:1]) in created and u[0].t == "art"
                            and _named_date(u[:1], spec, rest) > d[0])]  # fmt: skip
            pieces = _split_insert(loc, spec)
            out += [x if x.in_force else replace(x, in_force=_frame_date(x, spec) or rest)
                    for x in pieces]  # fmt: skip
            continue
        # a clause added later ("… се добавя „която влиза в сила …“") overrides
        hit = [d for u, d in spec for t in loc.op.targets if u == t[: len(u)]]
        out.append(replace(loc, in_force=hit[-1] if hit else rest))
    return out


#: "по отношение на промяната на размера на глобата от лева в евро" (ДВ бр. 27/2026, § 197)
_AMOUNT_WORDS_RE = re.compile(
    r"размер\w*\s+на\s+(?:глоба|санкция|имуществена\s+санкция|обезщетение)\w*"
)
_EURO_AMOUNT_RE = re.compile(r"(?:\d[\d ]*(?:,\d+)?\s+до\s+)?\d[\d ]*(?:,\d+)?\s*евро\b")


def _early_amount(op: AmendOp, what: str) -> tuple[AmendOp | None, bool]:
    """What of ``op`` a clause "по отношение на промяната на размера на глобата …" puts in
    force early, and whether the rest stays for the act's own date: a change of the words
    of the amount alone is the op itself; a new text of the whole unit ("точка 1 се изменя
    така: „1. на чл. 121а, …, се наказва с глоба в размер от 1500 до 20 000 евро;“") yields
    the change of its one amount. Anything else cannot be isolated: (None, True), and the
    unit keeps its old text until the act's date."""
    if not _AMOUNT_WORDS_RE.search(what):
        return None, True
    if op.kind == "replace-words" and op.new and _EURO_AMOUNT_RE.fullmatch(op.new.strip()):
        return op, False
    if op.kind == "replace" and op.payload and not op.heading and not op.sentence:
        found = _EURO_AMOUNT_RE.findall(" ".join(op.payload))
        if len(set(found)) == 1:
            return AmendOp(kind="replace-words", unit=op.unit, targets=list(op.targets),
                           new=found[0], note="amount",
                           raw=f"{op.raw} [{PARTIAL_NOTE} {what}]"), True  # fmt: skip
    return None, True


def split_partial(
    located: list[Located], clauses: list[AmendOp], promulgated: str
) -> tuple[list[Located], list[AmendOp]]:
    """An in-force clause on part of what a unit changes: "§ 170, т. 1, буква „а“ по
    отношение на промяната на размера на глобата от лева в евро, …, които влизат в сила от
    деня на обнародването" (ЗИД на КСО, ДВ бр. 27/2026, § 197; the act from 1.01.2027).
    The part the words name goes in force on the clause's date when it can be isolated
    (_early_amount); the rest of the op, and the whole op when nothing can be isolated,
    on the date the act gives the rest (the safe reading: the unit keeps its old text).
    Returns the ops, and the clauses without the partial ones."""
    part = [c for c in clauses if c.kind == "set-in-force"
            and (c.note or "").startswith(PARTIAL_NOTE)]  # fmt: skip
    if not part:
        return located, clauses
    rest = [c for c in clauses if all(c is not p for p in part)]
    out: list[Located] = []
    for loc in located:
        hit = [c for c in part if any(_names(t, loc.instruction.path) for t in c.targets)]
        if not hit or loc.in_force is not None:
            out.append(loc)
            continue
        c = hit[-1]
        what = (c.note or "").removeprefix(PARTIAL_NOTE).strip()
        main = resolve_in_force(promulgated, rest, loc.instruction.path)
        early = in_force_date(promulgated, c.in_force_rule, c.in_force)
        op, keep = _early_amount(loc.op, what)
        if op is not None and early[0] < main[0]:
            out.append(replace(loc, op=op, in_force=(early[0], f"{early[1]} ({c.note})")))
        if keep or op is None:
            out.append(replace(loc, in_force=main))
    return out, rest


def _named_date(art: Path, spec: list[tuple[Path, tuple[str, str]]], rest: tuple[str, str]) -> str:
    """The day an article an op creates stands from: its own clause's, else the § date."""
    return next((d[0] for u, d in spec if u == art), rest[0])


def _frame_date(loc: Located, spec: list[tuple[Path, tuple[str, str]]]) -> tuple[str, str] | None:
    """The date of what is left of an insertion once the units the clauses name are cut
    out, when each of its paragraphs is named through its points: "§ 23 относно чл. 39а,
    ал. 1, ал. 2, т. 1 – 4, 8, 10 и 11 и ал. 4 – 11 … от 1 ноември 2019 г." and "§ 23
    относно чл. 39а, ал. 2, т. 5 – 7 и 9 и ал. 3 … от 1 януари 2021 г." (ЗИД на ЗОП, ДВ бр.
    86/2018, § 141): чл. 39а and its ал. 2 stand from the first of those days."""
    if not loc.op.targets:
        return None
    art = loc.op.targets[0]
    if art[-1].t in ("part", "division", "chapter", "section"):
        # "10. В дял четвърти се създава глава двадесет и първа „а“ с чл. 182а – 182д" and
        # "т. 10 относно чл. 182а – 182г … 9 месеца …", "т. 10 относно чл. 182д … три дни …"
        # (ДВ бр. 66/2023, § 46): the chapter stands from the first of its articles' days;
        # with an article no clause names (it stays in the frame), from the date of the rest
        if any(_ART_LINE_RE.match(x) for x in loc.op.payload):
            return None
        return min((d for _, d in spec), default=None)
    paras = [_para_seg(m.group(1)) for x in loc.op.payload if (m := _PARA_LINE_RE.match(x))]
    dates = [d for u, d in spec if len(u) > len(art) and u[: len(art)] == art]
    for p in paras:
        if not any(len(u) > len(art) + 1 and u[: len(art) + 1] == (*art, p) for u, _ in spec):
            return None  # a paragraph no clause names: the act's own date
    return min(dates) if dates else None


_HEADS = ("part", "division", "chapter", "section")
_HEADING_WORD_RE = re.compile(r"\s*(?:глава|част|дял|раздел)\s", re.I)


def _heading_units(what: str) -> list[Path]:
    """ "глава тридесет и четвърта „м“ и глава тридесет и четвърта „н“, раздели I и II" →
    (глава 34м), (глава 34н, раздел I), (глава 34н, раздел II)."""
    out: list[Path] = []
    starts = [m.start() for m in re.finditer(r"(?i)(?<!\w)(?:глава|част|дял)\s", what)]
    for k, a in enumerate(starts):
        h = parse_heading(what[a:])
        if h is None:
            continue
        tail = what[a : starts[k + 1] if k + 1 < len(starts) else len(what)]
        ms = re.search(r"раздел(?:и)?\s+(?P<l>[IVXLC]+(?:\s*(?:,|и)\s*[IVXLC]+)*)\b", tail)
        if ms is None:
            out.append((h[0],))
            continue
        out += [(h[0], Segment(t="section", n=from_roman(x)))
                for x in re.findall(r"[IVXLC]+", ms["l"])]  # fmt: skip
    return out


def _arts_outside(payload: list[str], units: list[Path]) -> list[Path]:
    """The articles a new text creates outside the chapters and sections named."""
    chapter: Segment | None = None
    section: Segment | None = None
    out: list[Path] = []

    def inside() -> bool:
        for u in units:
            ch = next((s for s in u if s.t == "chapter"), None)
            se = next((s for s in u if s.t == "section"), None)
            if ch is not None and (chapter is None or (ch.n, ch.s) != (chapter.n, chapter.s)):
                continue
            if se is not None and (section is None or (se.n, se.s) != (section.n, section.s)):
                continue
            return True
        return False

    for line in payload:
        x = line.lstrip("„").strip()
        if re.match(r"(?:Глава|Раздел)\s", x) and (h := parse_heading(x)) is not None:
            if h[0].t == "chapter":
                chapter, section = h[0], None
            elif h[0].t == "section":
                section = h[0]
            continue
        if (m := _ART_LINE_RE.match(x)) is not None and not inside():
            out.append((_art_seg(m),))
    return out


def _names(q: Path, path: Path) -> bool:
    """``q`` names ``path`` or an ancestor of it; zones aside (a clause writes "§ 43")."""
    return len(q) <= len(path) and all(
        (a.t, a.n, a.s) == (b.t, b.n, b.s) for a, b in zip(q, path, strict=False)
    )


def _para_seg(label: str) -> Segment:
    """ "3а" → ал. 3а."""
    m = re.fullmatch(r"(\d+)([а-я]?)", label)
    assert m is not None
    return Segment(t="para", n=int(m.group(1)), s=letter_index(m.group(2)) if m.group(2) else 0)


def _units_of(text: str) -> list[Path]:
    """The units cited, a range of lettered articles in full ("чл. 360о – 360т")."""
    out: list[Path] = []
    for t in _citations(text):
        ends = t.expand() if t.is_range else []
        a, b = (ends[0], ends[-1]) if ends else ((), ())
        if len(a) == len(b) == 1 and a[0].t == b[0].t == "art" and a[0].n == b[0].n:
            out += [(Segment(t="art", n=a[0].n, s=k),) for k in range(a[0].s, b[0].s + 1)]
        else:
            out += _expand([t])
    return out


def _fill_letters(paths: list[Path]) -> list[Path]:
    """ "глава тридесет и първа „а“ с чл. 411а – 411е": the articles between two lettered
    endpoints of one number too."""
    out = list(paths)
    arts = [p for p in paths if len(p) == 1 and p[0].t == "art"]
    for a in arts:
        for b in arts:
            if a[0].n == b[0].n and a[0].s + 1 < b[0].s:
                out += [(Segment(t="art", n=a[0].n, s=k),) for k in range(a[0].s + 1, b[0].s)]
    return out


def defer_to_pending(groups: list[Group]) -> list[Group]:
    """An op on a unit that an earlier act creates but has not yet put in force takes
    effect with it: глава 31а (ДВ бр. 13/2011, in force 1.01.2012) is amended by бр. 61/2011
    and its чл. 411а, ал. 4 voided by КС (бр. 93/2011) before that day. So do edits of
    words such an act puts in."""
    made = [
        (h, _fill_letters(list(loc.op.targets)))
        for h in groups
        for loc in h.ops
        if loc.op.kind == "insert"
    ]
    put = [
        (h, loc)
        for h in groups
        for loc in h.ops
        if loc.op.kind in ("replace-words", "insert-words", "append-words")
    ]

    def before(h: Group, g: Group) -> bool:
        # published earlier: a recipe may list the КС rulings last (ГПК), and бр. 55/2025
        # re-enacting чл. 78а after КС Решение № 11/2024 voided it is no earlier act
        return (h.source.dv.date or "", h.order) < (g.source.dv.date or "", g.order)

    out: list[Group] = []
    for g in groups:
        keep: list[Located] = []
        later: dict[str, list[Located]] = {}
        for loc in g.ops:
            dates = [
                h.in_force
                for h, paths in made
                if before(h, g)
                and h.source.id != g.source.id
                and h.in_force > g.in_force
                and any(is_prefix(p, t) for p in paths for t in loc.op.targets)
            ]
            if loc.op.kind in ("replace-words", "delete-words") and loc.op.old:
                # "думите „244а – 246“ се заменят с „243 – 246“" (ДВ бр. 61/2011, § 1): words
                # an earlier act puts in from a later day (бр. 13/2011, from 1.01.2012)
                dates += [
                    h.in_force
                    for h, x in put
                    if before(h, g)
                    and h.source.id != g.source.id
                    and h.in_force > g.in_force
                    and loc.op.old in (x.op.new or "")
                    and any(t in x.op.targets for t in loc.op.targets)
                ]
            if dates:
                later.setdefault(max(dates), []).append(loc)
            else:
                keep.append(loc)
        if not later:
            out.append(g)
            continue
        # "В чл. 18: … Създава се нова ал. 4: … Досегашните ал. 4, 5, 6 и 7 стават съответно
        # ал. 5, 6, 7 и 8." (ДВ бр. 14/2018, § 10, ЗБЛД), where ал. 6 and 7 wait for 1.01.2019
        # (бр. 101/2016): a renumbering that waits takes the § 's other ops on that article
        # with it, or the new ал. 4 goes in alone and the old ones move twice
        moved = {
            t[:1]: date
            for date, ops in later.items()
            for loc in ops
            if loc.op.kind == "renumber"
            for t in loc.op.targets
            if t
        }
        if moved:
            stay: list[Located] = []
            for loc in keep:
                arts = {t[:1] for t in loc.op.targets if t} & set(moved)
                if arts and loc.op.kind in ("insert", "renumber", "repeal", "replace"):
                    later.setdefault(max(moved[a] for a in arts), []).append(loc)
                else:
                    stay.append(loc)
            keep = stay
            for ops_ in later.values():
                ops_.sort(key=lambda x: next(i for i, y in enumerate(g.ops) if y is x))
        if keep:
            out.append(replace(g, ops=keep))
        for k, (date, ops) in enumerate(sorted(later.items())):
            out.append(replace(g, ops=ops, in_force=date, rule=f"{g.rule}; with the unit it amends",
                               order=g.order + k + 1))  # fmt: skip
    return out


def _is_art_heading(rest: list[str]) -> bool:
    """The last line kept is an article's heading: plain text, not a designator, not a
    chapter's or section's own title (the line after "Глава …" / "Раздел …")."""
    last = rest[-1].lstrip("„")
    if (
        not last
        or last.isupper()
        or re.match(r"(?:Чл\.|\(\d|\d+[а-я]?\.|[а-я]\)|§|Глава|Раздел|Част|Дял)", last)
    ):
        return False
    before = rest[-2].lstrip("„") if len(rest) > 1 else ""
    return not re.match(r"(?:Глава|Раздел|Част|Дял)\s", before)


def _split_insert(loc: Located, spec: list[tuple[Path, tuple[str, str]]]) -> list[Located]:
    dates = {path_slug(p): d for p, d in spec}
    rest: list[str] = []
    later: dict[str, tuple[Path, tuple[str, str], list[str]]] = {}
    # "Създават се ал. 7 и 8: „(7) … (8) …“" (ДВ бр. 54/2010, § 14, т. 2, ЗДвП чл. 147):
    # paragraphs of the article the op names
    t0 = loc.op.targets[0] if loc.op.targets else ()
    art: Path | None = t0[:1] if len(t0) >= 2 and t0[0].t == "art" else None
    taken: str | None = None  # the paragraph taken out, whose points follow it
    whole = False  # an article the op creates, taken out whole from its heading line
    left: list[Path] = []  # paragraphs left in the frame
    for line in loc.op.payload:
        head = _ART_LINE_RE.match(line)
        para: Segment | None = None
        if head is not None:
            art = (_art_seg(head),)
            mp = _PARA_LINE_RE.match(line[head.end() :].strip())
            para = _para_seg(mp.group(1)) if mp else None
            taken = None
        elif art is not None and (mp := _PARA_LINE_RE.match(line)) is not None:
            para = _para_seg(mp.group(1))
            taken = None
        elif (
            art is not None
            and not re.match(r"„?\d+\.|„?[а-я]{1,2}\)", line)
            and not re.search(r"[.;:,]“?$", line.strip())
        ):
            # a heading closes the article; a formula's lines („РОВД = РОВДОД х (0,15/ДС),“,
            # „където:“) and a буква's own letters („аа)“) do not (ДВ бр. 110/2026, § 34, ЗКПО
            # чл. 260я42, ал. 3 and чл. 260я44, т. 4; AI review round 2)
            art, taken = None, None
        if head is not None:
            whole = path_slug(art) in dates if art is not None else False
        # "§ 20 относно чл. 151 … с изключение на … чл. 151, ал. 5, 6, 7 и 9" (ДВ бр. 54/2010,
        # § 38) on "Създават се ал. 5 – 9": a date for the article is not one for the
        # paragraphs an op adds to it
        if art is not None and whole:
            k = path_slug(art)
            if head is not None and k not in later and rest and _is_art_heading(rest):
                # "Уведомление за сключен договор или предявен изпълнителен лист / Чл. 182а."
                # (ДВ бр. 66/2023, § 14, т. 10, ДОПК): the article's heading goes with it
                later.setdefault(k, (art, dates[k], []))[2].append(rest.pop())
            later.setdefault(k, (art, dates[k], []))[2].append(line)
            continue
        if art is not None and para is not None:
            pk = path_slug((*art, para))
            if pk in dates:
                body = line
                if head is not None:
                    rest.append(line[: head.end()])  # the article stays, without that ал.
                    body = line[head.end() :].strip()
                later.setdefault(pk, ((*art, para), dates[pk], []))[2].append(body)
                taken = pk
                continue
        if taken is not None and para is None:
            later[taken][2].append(line)  # a point of the paragraph taken out
            continue
        if art is not None and para is not None:
            left.append((*art, para))
        rest.append(line)
    if not later:
        return [loc]
    kept = {path_slug((_art_seg(h),)) for line in rest if (h := _ART_LINE_RE.match(line))}
    gone = {path_slug(t) for t, _, _ in later.values()}
    targets = [
        t for t in loc.op.targets
        if path_slug(t) not in gone and (len(t) != 1 or t[-1].t != "art" or path_slug(t) in kept)
    ]  # fmt: skip
    if any(len(t) > 1 and t[-1].t == "para" for t in loc.op.targets):
        # "Създават се ал. 3а – 3ж" with ал. 3а, 3б, 3г and 3ж dated (ДВ бр. 105/2018, § 14,
        # т. 2; ЗДвП чл. 179): the range's ends are gone, ал. 3в, 3д and 3е stay
        targets = [t for t in left if path_slug(t) not in gone]
    out = [replace(loc, op=replace(loc.op, payload=rest, targets=targets))] if targets else []
    for target, date, lines in later.values():
        out.append(replace(loc, op=replace(loc.op, payload=lines, targets=[target]), in_force=date))
    return out


def postponements(
    amendments: list[tuple[Source, list[str]]], names: list[str]
) -> dict[tuple[int, int], list[tuple[int, str, str, str, str]]]:
    """Dates moved in an earlier amending act's ПЗР: "В § 25 от преходните и
    заключителните разпоредби на Закона за изменение и допълнение на Гражданския
    процесуален кодекс (ДВ, бр. 11 от 2023 г.) думите „1 юли 2024 г.“ се заменят с „1 юли
    2025 г.“" (ДВ бр. 67/2024). Keyed by that act's issue: (§, old ISO date, new ISO date,
    the moving act). Only an in-force clause of that § is moved (in consolidate_sources);
    a transitional deadline with the same words is not a clause and is left alone.

    The moved act is an amending act of ours, or another act's ЗИД in the recipe that
    amends ours in its ПЗР (ДВ бр. 11/2023, § 21 amends ЗСВ; бр. 67/2024 moves its § 25):
    the last item names it ("" for ours), and only the source of that title is moved."""
    out: dict[tuple[int, int], list[tuple[int, str, str, str, str]]] = {}
    titles: dict[tuple[int, int], list[str]] = {}
    for s, _ in amendments:
        titles.setdefault((s.dv.number, s.dv.year), []).append(" ".join(s.title.split()))
    for src, lines in amendments:
        of = ""
        cur: tuple[int, int, int | None] | None = None
        # "Закон за изменение на Закона за търговския регистър (ДВ, бр. 34 от 2006 г.)":
        # "В § 56 от преходните и заключителните разпоредби думите „1 октомври 2006 г.“
        # се заменят с „1 юли 2007 г.“" moves the date of another amending act of ours
        own = next((m for x in lines[:20] if (m := _POSTPONE_OWN_RE.match(x))), None)
        if own is not None and any(own.group("act").startswith(n) for n in names):
            own = None
        top: int | None = None  # the moving act's own § the line is in
        for k, line in enumerate(lines):
            if (mt := re.match(r"§\s*(\d+)[а-я]?\.", line)) is not None:
                top = int(mt.group(1))
            h = _POSTPONE_HEAD_RE.search(line) or _POSTPONE_HEAD2_RE.search(line)
            mo = _POSTPONE_OWN_SEC_RE.match(line) if own is not None else None
            act = " ".join(h.group("act").split()) if h is not None else ""
            key = (int(h.group("n")), int(h.group("y"))) if h is not None else (0, 0)
            foreign = h is not None and any(t.endswith(" на " + act) for t in titles.get(key, []))
            if h is not None and (any(act.startswith(n) for n in names) or foreign):
                ms = re.match(r"(?:(?:§\s*\d+|Параграф\s+единствен)\.\s*)?В\s+§\s*(\d+)", line)
                hsec = h.groupdict().get("sec") or h.groupdict().get("sec2")
                cur = (*key, int(ms.group(1)) if ms else int(hsec) if hsec else None)
                of = "" if any(act.startswith(n) for n in names) else act
            elif own is not None and mo is not None:
                cur = (int(own.group("n")), int(own.group("y")), int(mo.group(1) or mo.group(2)))
                of = ""
            elif own is not None and _POSTPONE_OWN_LEAD_RE.match(line):
                cur = (int(own.group("n")), int(own.group("y")), None)
                of = ""
            elif re.match(r"§\s*\d+\.", line):
                cur = None
            if cur is None:
                continue
            by = f"срокът е изменен с ДВ, бр. {src.dv.number}/{src.dv.year}"
            if h is None and (msec := _POSTPONE_SEC_RE.match(line)) is not None:
                cur = (cur[0], cur[1], int(msec["sec"]))
            if (mr := _POSTPONE_REPEAL_RE.match(line)) is not None:
                sec_r = int(mr["sec"]) if mr["sec"] else cur[2]
                if sec_r is not None:
                    seg = Segment(t="sec", n=top or 0, s=0, sup=0, zone=None)
                    clauses = extract_in_force(parse_structure(lines)[0])
                    when, _ = resolve_in_force(src.promulgated, clauses, (seg,))
                    what = f"{mr['pt']}\x1f{when}"
                    out.setdefault((cur[0], cur[1]), []).append((sec_r, "repeal", what, by, of))
            for m in _POSTPONE_RE.finditer(line):
                sec = int(m.group("sec")) if m.group("sec") else cur[2]
                old = (_bg_date(m.group("old")) if m.group("n") is None
                       else _period_rule(m.group("n"), m.group("unit")))  # fmt: skip
                new = _bg_date(m.group("new"))
                if sec is not None and old and new:
                    out.setdefault((cur[0], cur[1]), []).append((sec, old, new, by, of))
            both = line
            if re.search(r"Създава\s+се\s+(?:нова\s+)?т\.\s*\d+:\s*$", line) and k + 1 < len(lines):
                both = f"{line} {lines[k + 1]}"  # the new point on the next line
            if (mf := _POSTPONE_AFTER_RE.search(line)) is not None:
                what = f"{mf['pt']}\x1f{mf['after']}\x1f{mf['clause']}"
                out.setdefault((cur[0], cur[1]), []).append((int(mf["sec"]), "after", what, by, of))
            if (ma := _POSTPONE_ADD_RE.search(both)) is not None and cur[2] is not None:
                # the clause text stands in for the new date; "+" marks it
                clause = ma.group("clause")
                out.setdefault((cur[0], cur[1]), []).append((cur[2], "+", clause, by, of))
    return out


#: "Поправка. Министерският съвет прави следната поправка на техническа грешка в
#: Постановление № 30 … (ДВ, бр. 17 от 2019 г.): В § 4 от преходните и заключителните
#: разпоредби думите „т. 27, буква „в“ да се четат „т. 27, буква „г“." (ДВ бр. 20/2019)
_CORRECTION_RE = re.compile(
    r"\(ДВ,\s*бр\.\s*(?P<n>\d+)\s+от\s+(?P<y>\d{4})\s*г\.\)"
    # "… (ДВ, бр. 15 от 2012 г.) се прави следната поправка: В § 20 думите …" (ДВ бр. 16/2012)
    r"(?:\s+се\s+прав(?:и|ят)\s+следн\w+\s+поправк\w+)?\s*:\s*"
    # "В § 5, т. 1, буква „б“, ал. 3 думите …" (ДВ бр. 114/1999): a quoted letter on the way
    r"В\s+§\s*(?P<sec>\d+[а-я]?)\b(?:[^„]|„[а-я]“)*?думите\s+„(?P<old>.+?)\s+да\s+се\s+"
    r"четат\s+„(?P<new>.+?)\.?\s*$"
)


_CORRECTIONS_HEAD_RE = re.compile(
    r"В\s+§\s*(?P<sec>\d+[а-я]?)\s+от\s+.*?\(ДВ,\s*бр\.\s*(?P<n>\d+)\s+от\s+(?P<y>\d{4})\s*г\.\)"
    r"\s+се\s+прав(?:и|ят)\s+следн\w+\s+поправк\w+\s*:\s*$"
)
_CORRECTION_ITEM_RE = re.compile(
    r"^\d+\.\s.*?думите\s+„(?P<old>.+?)\s+да\s+се\s+четат\s+„(?P<new>.+?)\.?\s*$"
)


#: "Поправка. В Закона за изменение и допълнение на Закона за администрацията (ДВ, бр. 99 от
#: 2001 г.) в § 8, т. 4 текстът „Създава се ал. 6:“ да се чете: „Създава се нова ал. 6:“, а
#: накрая след „прекратяване на правомощията му.“ да се добави: „5. Досегашната ал. 6 става
#: ал. 7.“" (ДВ бр. 101/2001): an instruction's own text read otherwise, and a point added
_CORRECTION_TEXT_RE = re.compile(
    r"\(ДВ,\s*бр\.\s*(?P<n>\d+)\s+от\s+(?P<y>\d{4})\s*г\.\)\s+[вВ]\s+§\s*(?P<sec>\d+[а-я]?)"
    r"(?:,\s*т\.\s*(?P<pt>\d+))?\s+текстът\s+„(?P<old>[^„“]+)“\s+да\s+се\s+чете:?\s+"
    r"„(?P<new>[^„“]+)“(?:,\s*а\s+накрая\s+след\s+„(?P<after>[^„“]+)“\s+да\s+се\s+добави:?\s+"
    r"„(?P<add>[^„“]+)“)?\.?\s*$"
)


def _correct_text(lines: list[str], m: re.Match[str], where: str) -> list[str]:
    """``lines`` of the corrected material with the correction ``m``
    (:data:`_CORRECTION_TEXT_RE`) made: within its § (and point), the text read otherwise,
    and the added point put after the point's last line. Raises when the § or the text is
    not there."""
    sec, pt = m["sec"], m["pt"]
    top = next((i for i, x in enumerate(lines) if re.match(rf"§\s*{sec}\.\s", x)), None)
    if top is None:
        raise ValueError(f"{where}: § {sec} not found")
    end = next((i for i in range(top + 1, len(lines))
                if re.match(r"§\s*\d+[а-я]?\.\s", lines[i])), len(lines))  # fmt: skip
    lo, hi = top, end
    if pt is not None:
        at = next((i for i in range(top, end)
                   if re.match(rf"(?:§\s*{sec}\.\s+)?{pt}\.\s", lines[i])), None)  # fmt: skip
        if at is None:
            raise ValueError(f"{where}: т. {pt} of § {sec} not found")
        lo = at
        hi = next((i for i in range(lo + 1, end) if re.match(r"\d+\.\s", lines[i])), end)
    hit = next((i for i in range(lo, hi) if m["old"] in lines[i]), None)
    if hit is None:
        raise ValueError(f"{where}: „{m['old']}“ not found in § {sec}")
    out = list(lines)
    out[hit] = lines[hit].replace(m["old"], m["new"], 1)
    if m["add"]:
        # "а накрая след „…“": the point's last line ends with the words quoted (ДВ quotes
        # them loosely: „прекратяване на правомощията му.“ for „… прекратяването на
        # правомощията му.“)
        tail = " ".join(m["after"].split()[-2:]).rstrip(".")
        if tail not in out[hi - 1]:
            raise ValueError(f"{where}: § {sec} does not end with „{m['after']}“")
        out.insert(hi, m["add"])
    return out


def _close_quote(s: str) -> str:
    """ "т. 27, буква „в“" stays; "т. 27, буква „в" gains its collapsed closing quote."""
    s = s.strip()
    while s.count("„") > s.count("“"):
        s += "“"
    while s.endswith("“") and s.count("“") > s.count("„"):
        s = s[:-1]
    return s


#: "приет от 44-то Народно събрание на 19 ноември 2020 г., повторно приет на 3 декември
#: 2020 г." (the УКАЗ or the closing line): the day a law was first passed
_ADOPTED_RE = re.compile(
    r"прие[тм]\w*\s+от\s+[^.;]{0,60}?Народно\s+събрание\s+на\s+(\d{1,2}\s+\w+\s+\d{4}\s*г\.)"
)


def _adopted(lines: list[str]) -> str | None:
    for x in [*lines[:40], *lines[-40:]]:
        if (m := _ADOPTED_RE.search(x)) is not None:
            return _bg_date(m.group(1))
    return None


def adoption_order(
    amendments: list[tuple[Source, list[str]]],
) -> list[tuple[Source, list[str]]]:
    """Laws of one ДВ issue in the order the Народно събрание passed them. ДВ бр. 104/2020
    printed the budget law for 2021 (passed 26.11.2020), whose § 13 repeals чл. 19, ал. 7
    of the ЗПК and т. 14 of its чл. 4, ал. 1, before the ЗИД на ЗДДС (passed 19.11.2020,
    again after a veto on 3.12.2020), whose § 93 created that ал. 7 and rewrote т. 14; both
    in force on 1.01.2021. In the order of the issue the repeal finds nothing and the ЗДДС's
    words stay. Only when every law of the issue in the recipe says when it was passed;
    otherwise, and for rulings and corrections, the recipe's order stands."""
    out = list(amendments)
    by_issue: dict[tuple[int, int], list[int]] = {}
    for i, (src, _) in enumerate(out):
        by_issue.setdefault((src.dv.number, src.dv.year), []).append(i)
    for idx in by_issue.values():
        if len(idx) < 2 or any(out[i][0].ks for i in idx):
            continue
        days = [_adopted(out[i][1]) for i in idx]
        if any(d is None for d in days):
            continue
        ordered = [out[i] for _, i in sorted(zip(days, idx, strict=True))]
        for i, item in zip(idx, ordered, strict=True):
            out[i] = item
    return out


_REST_RE = re.compile(
    r"^(?:§\s*\d+[а-я]?\.\s*|\d+[а-я]?\.\s*)?В\s+останалите\s+(?:текстове|разпоредби)\b"
)


def rest_excludes(located: list[Located]) -> list[Located]:
    """ "9. В останалите текстове на закона думите „или доказателства“, „или
    доказателствата“ … се заличават. 10. В приложението към чл. 3: … в) в буква „е“: аа)
    думите „Описание на имуществото или доказателствата и местонахождението им“ се
    заменят с „Описание на имуществото и местонахождението му“; … вв) навсякъде думите „или
    доказателствата“ … се заличават." (ДВ бр. 16/2018, § 4, on ЗПИПИАОИ): the remaining
    texts are those the law does not change by name for the same words; a unit it names for
    them is left to that instruction."""
    out = list(located)
    for k, loc in enumerate(out):
        op = loc.op
        if not (op.everywhere and not op.targets and op.old and _REST_RE.match(op.raw.strip())):
            continue
        words = _fold_ws(op.old)
        named = [
            t
            for other in out
            if other.op.targets and other is not loc
            for w in (other.op.old, other.op.anchor)
            if w and len(w) > 3 and (words in _fold_ws(w) or _fold_ws(w) in words)
            for t in other.op.targets
        ]
        if named:
            out[k] = replace(loc, op=replace(op, exclude=[*op.exclude, *named]))
    return out


def apply_corrections(
    amendments: list[tuple[Source, list[str]]],
) -> list[tuple[Source, list[str]]]:
    """A "Поправка" material corrects a technical error in an earlier material of the
    recipe: its words are read as corrected (the correction does not amend our act
    itself, so it yields no ops). A correction whose words are not found raises."""
    out: list[tuple[Source, list[str]]] = []
    fixes: list[tuple[Source, int, int, str, str, str]] = []
    text_fixes: list[tuple[Source, re.Match[str]]] = []
    for src, lines in amendments:
        texts = [m for x in lines if (m := _CORRECTION_TEXT_RE.search(x))]
        if lines and lines[0].startswith("Поправка") and texts:
            text_fixes.extend((src, m) for m in texts)
            continue
        hits = [m for x in lines if (m := _CORRECTION_RE.search(x))]
        head = _CORRECTIONS_HEAD_RE.search(lines[0]) if lines else None
        items = [m for x in lines[1:] if (m := _CORRECTION_ITEM_RE.search(x))]
        if lines and lines[0].startswith("Поправка") and hits:
            fixes.extend(
                (src, int(m["n"]), int(m["y"]), m["sec"], m["old"], m["new"]) for m in hits
            )
        elif lines and lines[0].startswith("Поправка") and head is not None and items:
            # "Поправка. В § 25 от Закона … (ДВ, бр. 60 от 1999 г.) се правят следните
            # поправки:" / "1. В т. 1, буква „б“ … думите „…“ да се четат „…“." (ДВ бр. 66/1999)
            fixes.extend(
                (src, int(head["n"]), int(head["y"]), head["sec"], m["old"], m["new"])
                for m in items
            )
        else:
            out.append((src, lines))
    for fsrc, n, y, sec, old_raw, new_raw in fixes:
        old, new = _close_quote(old_raw), _close_quote(new_raw)
        for k, (src, lines) in enumerate(out):
            if (src.dv.number, src.dv.year) != (n, y):
                continue
            # the words are in the § or in a line it quotes, before the next §: "§ 5. В Закона
            # за лечебните заведения …" / "„(3) Лекарите … в помещенията на съответното
            # лечебно заведение или на учредени от тях …" (ДВ бр. 113/1999, corrected in 114)
            top = next((i for i, x in enumerate(lines) if re.match(rf"§\s*{sec}\.\s", x)), None)
            end = next(
                (i for i in range(top + 1, len(lines)) if re.match(r"§\s*\d+[а-я]?\.\s", lines[i])),
                len(lines),
            ) if top is not None else 0  # fmt: skip
            hit = next((i for i in range(top or 0, end) if old in lines[i]), None)
            if hit is None:
                raise ValueError(f"{fsrc.url}: „{old}“ not found in § {sec} of {src.url}")
            fixed = list(lines)
            fixed[hit] = lines[hit].replace(old, new, 1)
            out[k] = (src, fixed)
            break
        else:
            raise ValueError(f"{fsrc.url}: corrects ДВ бр. {n}/{y}, not in the recipe")
    for fsrc, m in text_fixes:
        n, y = int(m["n"]), int(m["y"])
        for k, (src, lines) in enumerate(out):
            if (src.dv.number, src.dv.year) == (n, y):
                out[k] = (src, _correct_text(lines, m, f"{fsrc.url} on {src.url}"))
                break
        else:
            raise ValueError(f"{fsrc.url}: corrects ДВ бр. {n}/{y}, not in the recipe")
    return out


#: "2. В Закона за изменение и допълнение на Закона за кредитните институции (обн., ДВ, бр. 70
#: от 2024 г.; изм., бр. 54 и 67 от 2025 г.) в § 1, т. 2 думите „т. 1 се отменя“ се заменят с
#: „т. 1, 3 и 4 се отменят“." (ДВ бр. 99/2025, § 67): a later law rewrites an instruction of
#: an amending law of the recipe before it is in force
_ZID_WORDS_RE = re.compile(
    r"В\s+Закона\s+за\s+(?:изменение\s+и\s+допълнение|изменение|допълнение)\s+на\s+"
    r"(?P<act>[^()]+?)\s*\((?:обн\.,\s*)?ДВ,\s*бр\.\s*(?P<n>\d+)\s+от\s+(?P<y>\d{4})\s*г\.[^()]*\)"
    r"\s+в\s+§\s*(?P<sec>\d+),\s*т\.\s*(?P<pt>\d+)\s+думите\s+„(?P<old>[^„“]+)“\s+се\s+заменят\s+"
    r"(?:с|със)\s+„(?P<new>[^„“]+)“"
)


def apply_zid_rewrites(
    amendments: list[tuple[Source, list[str]]], names: list[str]
) -> tuple[list[tuple[Source, list[str]]], dict[tuple[int, int], list[tuple[str, str]]]]:
    """An instruction of an amending law of the recipe that a later law of the recipe
    rewrites is read as rewritten: "в § 1, т. 2 думите „т. 1 се отменя“ се заменят с „т. 1, 3
    и 4 се отменят“" (ДВ бр. 99/2025, § 67, on the ЗИД на ЗКИ of бр. 70/2024, both in force
    on 1.01.2026). Words not found leave the instruction as it is. Also returns, per issue
    rewritten, the new words and the note that marks the ops read from them."""
    want = {" ".join(x.split()) for x in names}
    out = list(amendments)
    notes: dict[tuple[int, int], list[tuple[str, str]]] = {}
    for bsrc, blines in amendments:
        bsec = ""
        for x in blines:
            if ms := re.match(r"§\s*(\d+[а-я]?)\.\s", x):
                bsec = ms.group(1)
            for m in _ZID_WORDS_RE.finditer(x):
                if " ".join(m.group("act").split()) not in want:
                    continue
                n, y = int(m.group("n")), int(m.group("y"))
                sec, pt = m.group("sec"), m.group("pt")
                for k, (src, lines) in enumerate(out):
                    if (src.dv.number, src.dv.year) != (n, y) or src.promulgated > bsrc.promulgated:
                        continue
                    start = next((i for i, ln in enumerate(lines)
                                  if re.match(rf"§\s*{sec}\.\s", ln)), None)  # fmt: skip
                    if start is None:
                        continue
                    for i in range(start + 1, len(lines)):
                        if re.match(r"§\s*\d+[а-я]?\.\s", lines[i]):
                            break
                        if re.match(rf"{pt}\.\s", lines[i]) and m.group("old") in lines[i]:
                            fixed = list(lines)
                            fixed[i] = lines[i].replace(m.group("old"), m.group("new"), 1)
                            out[k] = (src, fixed)
                            by = (f"текстът е изменен с ДВ, бр. {bsrc.dv.number}/"
                                  f"{bsrc.dv.year}, § {bsec}")  # fmt: skip
                            notes.setdefault((n, y), []).append((m.group("new"), by))
                            break
    return out, notes


def consolidate_sources(
    *,
    slug: str,
    short: str,
    title: str,
    kind: str,
    base: tuple[Source, list[str]],
    amendments: list[tuple[Source, list[str]]],
    recipe: Recipe | None = None,
    seed: SeedDoc | None = None,
    genitive: str | None = None,
    ks_names: list[str] | None = None,
    voided_before: dict[str, tuple[Source, Path]] | None = None,
    ai: StepRescuer | None = None,
    whole_annexes: bool = True,
) -> Consolidated:
    """Pure core of :func:`consolidate`: material lines in, history out. ``ai``: asked about
    every step the engine fails (the AI step applier, docs/AI-STEPS.md)."""
    base_src, lines = base
    acts = [a for a in parse_structure(lines) if not a.amending]
    # A decree of the Council of Ministers that adopts the act prints its own text first
    # ("ПОСТАНОВЛЕНИЕ № 73 … за приемане на нормативни актове": Чл. 1. Приема Правилник …),
    # then the act, then possibly others (a Тарифа): take the act by its title.
    want = " ".join(title.lower().split())
    base_act = next((a for a in acts if " ".join(a.title.lower().split()) == want), None)
    if base_act is None and acts and acts[0].kind == "postanovlenie" and kind != "postanovlenie":
        # the title written otherwise than in the census (quotes, a dash): the decree's act of
        # the recipe's kind, not the decree
        base_act = next((a for a in acts if a.kind == kind), None)
    base_act = base_act or next(iter(acts), None)
    decree = next((a for a in acts if a.kind == "postanovlenie" and a is not base_act), None)
    if base_act is None:
        raise ValueError(f"{slug}: no base act in {base_src.url}")
    promulgated = base_src.dv
    base_later: dict[str, str] = {}
    unknown = (recipe.base.get("unknown") if recipe else None) or None
    if unknown is not None:
        state = ActState(unknown_base=True, unknown_source=base_src.id)
        base_in_force = str(unknown["inForce"])
        if recipe is not None and recipe.promulgated:
            promulgated = DvIssue(**recipe.promulgated)
    elif seed is not None:
        state = seed_state(base_act, seed, base_src)
        base_in_force = str((recipe.seed or {}).get("inForce") if recipe else "") or ""
        if not base_in_force:
            raise ValueError(f"{slug}: a seed needs 'inForce' (the day its text is in force)")
        promulgated = seed.history[0]
    else:
        state = ActState.from_parsed(base_act, base_src.id)
        base_clauses = extract_in_force(base_act)
        own_clauses = list(base_clauses)
        if not base_clauses and decree is not None:
            # "§ 2. Постановлението влиза в сила от 15 април 2016 г." (ДВ бр. 28/2016): the
            # adopting decree's clause dates the act it adopts
            base_clauses = extract_in_force(decree)
        base_in_force, _ = resolve_in_force(base_src.promulgated, base_clauses, ())
        # "… с изключение на чл. 48 – 52, които влизат в сила от 1 януари 2017 г." (ЗСч, ДВ
        # бр. 95/2015, § 29): units of the base itself in force on a later day. Only the
        # base's own clause: an adopting decree's units are its own ("по чл. 1", ПМС №
        # 73/2016, § 2, of the decree's чл. 1, not of the ППЗОП)
        for c in own_clauses:
            day, _ = in_force_date(base_src.promulgated, c.in_force_rule, c.in_force)
            if c.targets and day > base_in_force:
                for t in c.targets:
                    if t and path_slug(t) in state.nodes:
                        base_later[path_slug(t)] = max(day, base_later.get(path_slug(t), day))
    amendments = adoption_order(apply_corrections(amendments))
    # an amending act read from a scan: OCR's damage to its designators, repaired from
    # context (amend.ocr; ДВ бр. 26/2001 on ЗВСВГЗГФ)
    amendments = [
        (s, ocr.repair(ls) if "fileUploadShowing" in s.url else ls) for s, ls in amendments
    ]
    groups: list[Group] = []
    target_gen = genitive or act_genitive(title)
    names = sorted({target_gen, *(ks_names or [])}, key=len, reverse=True)
    amendments, rewritten = apply_zid_rewrites(amendments, names)
    moved = postponements([(src, ls) for src, ls in amendments if not src.ks], names)
    seen: dict[tuple[int, int], list[Located]] = {}
    corrected = ks_corrections([(src, ls) for src, ls in amendments if src.ks])
    for i, (src, am_lines) in enumerate(amendments):
        if src.ks:
            # Конституция чл. 151, ал. 2: in force three days after promulgation (the default)
            ins = Instruction(path=(), text="", line=0)
            kops = [_ks_amending(o, am_lines, seen) for o in ks_ops(am_lines, names)]
            for reading in corrected.get((src.dv.number, src.dv.year), []):
                # the ruling as a later ruling of the court corrected it (КС Решение № 16/1996
                # on № 11/1996, ЗВСВОНИ): what it voids is read in the corrected words
                read = ks_ops(["Р Е Ш И :", f"Обявява за противоконституционен {reading}"], names)
                if read:
                    kops = [o for o in kops if o.note != "voids an amending provision"
                            and o.kind != "revive"] + [
                        replace(o, raw=f"{o.raw} [поправка: „{reading}“]") for o in read
                    ]  # fmt: skip
            located = [Located(o, ins, ins) for o in kops]
            kgroups = build_groups(src, located, [], order0=i * 100_000)
            if is_vas_ruling(am_lines):
                # АПК чл. 194: annulled from the day the ruling became final, which ДВ does
                # not print; it publishes final rulings only, so its date is the bound used
                for g in kgroups:
                    g.in_force = src.promulgated
                    g.rule = "АПК чл. 194: от влизането в сила на решението (ДВ, обнародване)"
            for g in kgroups:
                # a voided point not yet in force is voided on the day it would enter into
                # force (бр. 64/2025, § 45, т. 3: чл. 147, ал. 9а from 7.05.2026)
                later = [
                    h.in_force
                    for h in groups
                    for loc in h.ops
                    for kl in g.ops
                    if kl.op.note == "ks-voided" and kl.op.raw.startswith("§")
                    and any(t in loc.op.targets for t in kl.op.targets)
                    and loc.op.kind == "insert"
                ]  # fmt: skip
                if later and max(later) > g.in_force:
                    g.in_force = max(later)
            groups += kgroups
            continue
        own = amends_by_title(src.title, names) or (
            "fileUploadShowing" in src.url and pdf_zid_of(src.title, names)
        )
        located, clauses = ops_for_act(
            split_instructions(am_lines),
            own=own,
            target_title=title,
            target_genitive=target_gen,
            aliases=names,
        )
        for words, by in rewritten.get((src.dv.number, src.dv.year), []):
            for loc in located:
                if words in loc.op.raw:
                    loc.op = replace(loc.op, raw=f"{loc.op.raw} [{by}]")
        ops = [c.op for c in clauses]
        for sec, old_date, new_date, by, of in moved.get((src.dv.number, src.dv.year), []):
            if of and not " ".join(src.title.split()).endswith(" на " + of):
                continue
            if old_date == "after":
                pt, after, words = new_date.split("\x1f")
                for o in list(ops):
                    if re.match(rf"§\s*{sec},\s*т\.\s*{pt}\b", o.unit) and after in o.raw:
                        cut = o.raw.index(after) + len(after)
                        added, _ = classify_text(f"{o.raw[:cut]}, {words}", _Ctx(), unit=o.unit)
                        ops += [replace(a, raw=f"{a.raw} [{by}]")
                                for a in added if a.kind == "set-in-force"]  # fmt: skip
                        break
                continue
            if old_date == "repeal":
                # the deferred units fall under the § again: its act-wide date, but not
                # before the repeal is in force (ДВ бр. 84/2023, § 59 on бр. 60/2023, § 30)
                pt, when = new_date.split("\x1f")
                whole = next((o for o in ops if not o.targets), None)
                general = in_force_date(
                    src.promulgated,
                    whole.in_force_rule if whole is not None else None,
                    whole.in_force if whole is not None else None,
                )[0]
                for k, o in enumerate(ops):
                    if not o.targets or not re.match(rf"§\s*{sec},\s*т\.\s*{pt}$", o.unit):
                        continue
                    date, _ = in_force_date(src.promulgated, o.in_force_rule, o.in_force)
                    if date > when:
                        ops[k] = replace(o, in_force=max(general, when), in_force_rule="date",
                                         raw=f"{o.raw} [{by}: точката е отменена]")  # fmt: skip
                continue
            if old_date == "+":
                added, _ = classify_text(new_date, _Ctx(), unit=f"§ {sec}")
                ops += [replace(o, raw=f"{o.raw} [{by}]")
                        for o in added if o.kind == "set-in-force"]  # fmt: skip
                continue
            for k, o in enumerate(ops):
                if (
                    o.in_force == old_date or (o.in_force is None and o.in_force_rule == old_date)
                ) and re.match(rf"§\s*{sec}\b", o.unit):
                    ops[k] = replace(
                        o, in_force=new_date, in_force_rule="date", raw=f"{o.raw} [{by}]"
                    )
        located = rest_excludes([_override(loc, src, recipe) for loc in located])
        located, ops = split_partial(located, ops, src.promulgated)
        located = split_by_clauses(located, ops, src.promulgated)
        seen[(src.dv.number, src.dv.year)] = located
        groups += build_groups(src, located, ops, order0=i * 100_000)
    if base_later:
        _postpone_base_later(base_later, groups)
    groups = defer_to_pending(groups)
    if unknown is not None:
        state = assume_units(state, base_src, base_in_force, groups)
    state.ai = ai
    # an annex (or a раздел of one) replaced whole, unless the recipe says its annexes are
    # not consolidated (ППЗДДС, #28: its forms' steps are logged, their units partial)
    state.whole_annexes = whole_annexes
    hist = run(state, base_src, base_in_force, groups, base_later)
    state.ai = None  # the state is pickled with the history; the applier stays behind
    return Consolidated(
        slug,
        short,
        title,
        kind,
        base_src,
        base_act,
        hist,
        recipe or Recipe(slug, {}, []),
        promulgated=promulgated,
        seed=seed,
        voided_before=voided_before or {},
    )


def pdf_zid_of(title: str, names: Sequence[str]) -> bool:
    """An amending law cut from an issue PDF (bulk.pre2003) amends the act its title names,
    as the cut read the name: a letter or a word apart („Закон са изменение и допълнение на
    Закона за възстановяване на собствеността върху одържавени недвижими имоти“, ДВ бр.
    20/1995, for the Закон за възстановяване собствеността …; OCR's „са“ for „за“)."""
    from murtvi.bulk.pre2003 import same_act  # noqa: PLC0415
    from murtvi.bulk.scan import name_key, zid_target  # noqa: PLC0415

    t = zid_target(re.sub(r"^(Закон)\s+са\s+(изменение|допълнение)\b", r"\1 за \2", title))
    return t is not None and same_act(t, {name_key(n) for n in names})


def amends_by_title(title: str, names: Sequence[str]) -> bool:
    """Whether an amending law's title names the act by one of its forms: „Закон за
    изменение и допълнение на Закона за правната помощ“ amends the act whose forms include
    „Закона за правна помощ“ first (the census sorts them) and „Закона за правната помощ“;
    case, spacing, quotes and a hyphen inside a word aside. The form must end the name: not
    „Закона за данъците“ inside „Закона за данъците върху доходите“."""
    t = _norm_name(title)
    for n in names:
        k = _norm_name(n)
        if len(k.split()) > 1 and re.search(
            rf"(?<!\w){re.escape(k)}(?=\s*(?:\(|,|$|\s+и\s+(?:на\s+|за\s+)))", t
        ):
            return True
    return False


def _words_date(words: str) -> str | None:
    """„1 януари 2022 г.“ → "2022-01-01", read as an in-force clause reads it."""
    ops, _ = classify_text(f"Законът влиза в сила от {words.strip()}.", _Ctx())
    return next((o.in_force for o in ops if o.kind == "set-in-force" and o.in_force), None)


def _postpone_base_later(base_later: dict[str, str], groups: list[Group]) -> None:
    """A later law moves the day the base puts some of its units in force: „В параграф 14 от
    преходните и заключителните разпоредби думите „1 януари 2022 г.“ се заменят с „31
    декември 2023 г.““ (ДВ бр. 85/2020, § 11, Закон за киберсигурност; AI review round 2)."""
    for g in groups:
        for loc in g.ops:
            o = loc.op
            if not (o.kind == "replace-words" and o.old and o.new and o.targets
                    and all(t and t[0].t == "sec" and t[0].zone for t in o.targets)):  # fmt: skip
                continue
            was, now = _words_date(o.old), _words_date(o.new)
            if was is None or now is None or g.in_force > was:
                continue
            for k, day in list(base_later.items()):
                if day == was:
                    base_later[k] = now


def assume_units(
    state: ActState, base_src: Source, base_in_force: str, groups: list[Group]
) -> ActState:
    """The starting state of an act whose earliest text is not available: every unit the
    amendments name and find missing, its words unknown (engine ``ActState._assume``). A
    trial run finds them; the state returned has them from the first day we hold."""
    trial = ActState(unknown_base=True, unknown_source=state.unknown_source)
    run(trial, base_src, base_in_force, copy.deepcopy(groups))
    out = ActState(unknown_base=True, unknown_source=state.unknown_source)
    for q in trial.assumed:
        out.put_unknown(q)
    return out


#: "изм. с РКС № 13 от 2024 г. - ДВ, бр. 66 от 2024 г." (a seed's note): a КС ruling
_KS_NOTE_RE = re.compile(r"\bРКС\b|Решение\s+№\s*\d+\s+на\s+Конституционния\s+съд")


def voided_before(
    fetcher: Fetcher, spec: dict[str, Any], ract: Any, doc: SeedDoc
) -> dict[str, tuple[Source, Path]]:
    """Units a seed lacks because a КС ruling before the seed voided them; the seed prints
    the text the ruling restored. The recipe names the amending act and the ruling:

        seed: {…, voidedBefore: [{amending: 202060, ruling: 223760}]}

    (Конституция: ДВ бр. 106/2023, § 17 rewrote чл. 130б with ал. 3, т. 2; КС Решение №
    13/2024, ДВ бр. 66/2024, voided it, and the seed of 2024 prints the old чл. 130б.) A
    unit counts when the amending act's new text has it, the seed has no unit at its path,
    and the seed's note on the article it sits in names that act's issue and, after it, a
    КС ruling ("изм. - ДВ, бр. 106 от 2023 г., изм. с РКС № 13 от 2024 г. - ДВ, бр. 66 …")."""
    out: dict[str, tuple[Source, Path]] = {}
    items = spec.get("voidedBefore") or []
    if not items:
        return out
    parsed = parse_structure(doc.lines)[0]
    have = {u.slug for u in parsed.units}
    notes = {u.slug: " ".join(n.raw for n in doc.notes.get(u.line, [])) for u in parsed.units}
    names = sorted({ract.genitive or act_genitive(ract.title), *ract.forms}, key=len, reverse=True)
    for it in items:
        am_src, am_lines = _load_lines(fetcher, {"idMat": it["amending"]}, "ЗИД", None)
        ks_src, _ = _load_lines(fetcher, {"idMat": it["ruling"]}, "Решение на КС", None)
        ks_src = replace(ks_src, ks=True)
        issue = rf"бр\.\s*{am_src.dv.number}\s+от\s+{am_src.dv.year}\b"
        located, _ = ops_for_act(split_instructions(am_lines), own=True, target_title=ract.title,
                                 target_genitive=names[0], aliases=names)  # fmt: skip
        for loc in located:
            op = loc.op
            if op.kind not in ("replace", "insert") or not op.payload or not op.targets:
                continue
            for pn in parse_payload(op.payload, op.targets[0][:-1], None):
                k = path_slug(pn.path)
                note = notes.get(path_slug(pn.path[:1]), "")
                m = _KS_NOTE_RE.search(note)
                if pn.path and k not in have and m and re.search(issue, note[: m.start()]):
                    out[k] = (ks_src, pn.path)
    return out


def _override(loc: Located, src: Source, recipe: Recipe | None) -> Located:
    """An op the recipe reads otherwise than its words, with the reason recorded there:

        - {idMat: 248036, …, overrides: [{instruction: "§ 32, т. 1", everywhere: true,
           ambiguous: true, reason: "…"}]}

    ("В ал. 4 думите „5 дни“ се заменят с „10 дни“", ДВ бр. 110/2026, § 32, ЗДДС чл. 113:
    one deadline written three times). ``redundant: true`` marks an op an earlier law
    already carried out: an expected no-op, applied as nothing (#120)."""
    if recipe is None:
        return loc
    for spec in recipe.amendments:
        pdf = spec.get("pdf")
        if pdf is not None:
            # a pre-2003 issue PDF: the source is that PDF (and the act cut out of it)
            if src.url != issue_pdf_url(int(pdf["idFileAtt"])) or src.title != spec.get("act"):
                continue
        elif spec.get("idMat") != src.id_mat:
            continue
        for ov in spec.get("overrides") or []:
            if ov.get("instruction") != loc.instruction.label:
                continue
            if "kind" in ov and ov["kind"] != loc.op.kind:
                continue
            if "quoted" in ov and ov["quoted"] not in (loc.op.old, loc.op.anchor):
                continue  # one op of several in the instruction: the one quoting these words
            note = "; ".join(x for x in (loc.op.note, "ambiguous" if ov.get("ambiguous")
                                         else None, "redundant" if ov.get("redundant")
                                         else None) if x) or None  # fmt: skip
            # "след думите „чл. 163а“ се добавя „ал. 2“" where the text reads „чл. 161 и
            # 163а“ (ДВ бр. 102/2022, § 17, ЗДДС чл. 117, ал. 1, т. 4): the words as meant
            return replace(loc, op=replace(
                loc.op,
                everywhere=bool(ov.get("everywhere", loc.op.everywhere)),
                # "Досегашната т. 6 става т. 7" where another law had just created a т. 7
                # (ДВ бр. 62/2015, § 11, ЗБН ДР § 1): the units as the later laws number them
                targets=[parse_slug(x) for x in ov["targets"]] if "targets" in ov
                else loc.op.targets,
                to=[parse_slug(x) for x in ov["to"]] if "to" in ov else loc.op.to,
                anchor=ov.get("anchor", loc.op.anchor),
                old=ov.get("old", loc.op.old),
                new=ov.get("new", loc.op.new),
                note=note,
            ))  # fmt: skip
    return loc


#: "§ 45, т. 3 от Закона за изменение и допълнение на … (ДВ, бр. 64 от 2025 г.)"
_KS_AMENDING_RE = re.compile(
    r"§\s*(?P<sec>\d+)(?:,\s*т\.\s*(?P<item>\d+))?\s+от\s+Закона\s+за\s+изменение[^()]*"
    r"\((?:обн\.,\s*)?ДВ,\s*бр\.\s*(?P<n>\d+)\s+от\s+(?P<y>\d{4})\s*г\.\)"
)


#: "Обявява за противоконституционен Закона за изменение на Закона за … (обн., ДВ, бр. 103
#: от 2009 г., в сила от …)": a whole amending law and its issue
_KS_AMENDING_LAW_RE = re.compile(
    r"противоконституцион\w*\s+Закона\s+за\s+(?:изменение|допълнение)[^()§]*"
    r"\((?:обн\.,?\s*)?ДВ,?\s*бр\.\s*(?P<n>\d+)(?:\s+от\s+|/)(?P<y>\d{4})\s*г\."
)


#: "Допуска поправка на очевидна фактическа грешка в Решение № 11 от 9 юли 1996 г. по к.д.
#: № 10 от 1996 г. (ДВ, бр. 61 от 1996 г.), като изразът „§ 4 ЗИДЗВСОНИ (ДВ, бр. 51 от 1996
#: г.)“ навсякъде в решението да се чете „§ 4 от допълнителните разпоредби на Закона за …,
#: създаден с § 2, т. 2 от Закона за изменение и допълнение … (ДВ, бр. 51 от 1996 г.)“." (КС
#: Решение № 16/1996, ДВ бр. 87/1996)
_KS_CORRECTION_RE = re.compile(
    r"Допуска\s+поправка\s+на\s+очевидна\s+фактическа\s+грешка\s+в\s+Решение\s+№\s*\d+"
    r"[^()]*\(ДВ,?\s*бр\.\s*(?P<n>\d+)\s+от\s+(?P<y>\d{4})\s*г\.\),?\s+като\s+"
    r"(?:изразът|израза|текстът|думите)\s+„(?P<a>(?:[^„“]|„[^„“]*“)*)“\s+навсякъде\s+в\s+"
    r"решението\s+да\s+се\s+чете\s+„(?P<b>(?:[^„“]|„[^„“]*“)*)“"
)


def ks_corrections(rulings: list[tuple[Source, list[str]]]) -> dict[tuple[int, int], list[str]]:
    """Rulings of the Constitutional Court that correct an obvious error in an earlier one
    („Допуска поправка на очевидна фактическа грешка …“), by the corrected ruling's ДВ
    issue: the words to read in it. The correction is the ruling's own reading from the
    start, so it takes effect with the ruling it corrects."""
    out: dict[tuple[int, int], list[str]] = {}
    for _, lines in rulings:
        text = normalize_inline(" ".join(lines))
        for m in _KS_CORRECTION_RE.finditer(text):
            out.setdefault((int(m["n"]), int(m["y"])), []).append(m["b"].strip())
    return out


def ks_sentence(lines: list[str], unit: str) -> str:
    """The sentence of a ruling's operative part an op of :func:`ks_ops` comes from (its
    ``unit``, „т. 2“: the second); the whole text when it cannot be told."""
    text = normalize_inline(" ".join(lines))
    m = re.fullmatch(r"т\.\s*(\d+)", unit or "")
    op = KS_OPERATIVE_RE.search(text)
    if m is None or op is None:
        return text
    found = list(KS_VOIDS_RE.finditer(op.group("body")))
    k = int(m.group(1))
    return found[k - 1].group(0) if 0 < k <= len(found) else text


def _ks_amending(
    op: AmendOp, lines: list[str], seen: dict[tuple[int, int], list[Located]]
) -> AmendOp:
    """A ruling that voids a point of an amending act ("§ 45, т. 3 от Закона за
    изменение … (ДВ, бр. 64 от 2025 г.)", КС Решение № 3/2026). When that point only
    created units ("Създава се ал. 9а"), those units are voided; a point that changed
    existing text would revive the old text, which the engine cannot replay, so it stays
    ``unparsed``."""
    if op.kind == "unparsed" and op.note == "voids an amending law":
        # the law of this sentence of the ruling, not the first one it names („Обявява за
        # противоконституционен Закона … (ДВ, бр. 20 от 1995 г.). Обявява за
        # противоконституционен Закона … (ДВ, бр. 40 от 1995 г.).“, КС Решение № 9/1995)
        mw = _KS_AMENDING_LAW_RE.search(ks_sentence(lines, op.unit))
        if mw is None or (int(mw["n"]), int(mw["y"])) not in seen:
            return op
        return replace(op, kind="revive", anchor=f"{int(mw['n'])}/{int(mw['y'])}")
    if op.kind != "unparsed" or op.note != "voids an amending provision":
        return op
    # in the ruling's sentence the op comes from, the § the op names („… чл. 33, ал. 2 и § 52
    # от Закона за изменение и допълнение …“, КС Решение № 11/2011 on ЗДС: not a § named
    # elsewhere in the ruling)
    ruling = ks_sentence(lines, op.unit)
    m = next(
        (
            x
            for x in _KS_AMENDING_RE.finditer(ruling)
            if re.search(rf"§\s*{x.group('sec')}(?!\d)", op.raw)
        ),
        None,
    )
    if m is None:
        return op
    # "§ 2 от Закона за изменение и допълнение на Закона за приватизация … (ДВ, бр. 20 от 2003
    # г.) в частта, с която са създадени чл. 35г и чл. 35е …" (КС Решение № 5/2003, ЗПСК): only
    # the units the ruling names, not every unit the § created (AI review round 9: чл. 35б)
    in_part = re.match(r"\s*,?\s*в\s+частта", ruling[m.end() :]) is not None
    if in_part and not op.targets:
        return op
    sec, item = int(m.group("sec")), m.group("item")
    point = [
        loc
        for loc in seen.get((int(m.group("n")), int(m.group("y"))), [])
        if loc.instruction.path[:1] and loc.instruction.path[0].t == "sec"
        and loc.instruction.path[0].n == sec
        and (item is None or (len(loc.instruction.path) > 1
                              and loc.instruction.path[1].n == int(item)))
    ]  # fmt: skip
    if not point:
        return op
    if any(loc.op.kind != "insert" or loc.op.sentence for loc in point):
        if in_part:
            return op  # a part of a point that changed text: not undone
        # the point changed text the act had: the units it touched take back their words
        # from the ruling's day (:func:`murtvi.timeline._revive`, by § and point)
        where = f"{int(m.group('n'))}/{int(m.group('y'))} § {sec}" + (
            f", т. {item}" if item else ""
        )
        return replace(op, kind="revive", anchor=where)
    targets = [t for loc in point for t in loc.op.targets]
    if in_part:
        # the § only created units (checked above): the ones the ruling names are among them
        targets = list(op.targets)
    raw = f"{m.group(0)}: {'; '.join(loc.op.raw for loc in point)}"
    return replace(op, kind="repeal", targets=targets, note="ks-voided", raw=raw)


# --------------------------------------------------------------------------- units


_ZONE_EN = {
    "dr": "Additional Provisions",
    "pr": "Transitional Provisions",
    "zr": "Final Provisions",
    "pzr": "Transitional and Final Provisions",
    "pdr": "Transitional and Additional Provisions",
    "dzr": "Additional and Final Provisions",
}


def en_label(path: Path, short: str) -> str:
    """English citation: "Art. 19(1), item 3 of ЗЗЛПСПОИН", "§ 9 of the Final Provisions"."""
    out = ""
    zone = None
    for seg in path:
        sfx = (index_letter(seg.s) if seg.s else "") + (str(seg.sup) if seg.sup else "")
        if seg.t == "art":
            out += f"Art. {seg.n}{sfx}"
        elif seg.t == "sec":
            out += f"§ {seg.n}{sfx}"
            zone = seg.zone
        elif seg.t == "para":
            out += f"({seg.n}{sfx})"
        elif seg.t == "item":
            out += f", item {seg.n}{sfx}"
        elif seg.t == "letter":
            out += f", letter „{letter_text(seg)}“"
        else:
            out += f"{seg.t} {seg.n}{sfx} "
    out = out.strip()
    if zone:
        out += f" of the {_ZONE_EN[zone]}"
    return f"{out} of {short}" if out else short


def unit_label(path: Path, short: str) -> str:
    lab = format_path(path)
    if not lab:
        return short
    return f"{lab} {'на' if '§' in lab and ' от ' in lab else 'от'} {short}"


def _cause(rec: VersionRec, short_of: dict[str, str]) -> Cause:
    ch = rec.node.change
    typ = ch.type if ch else "enacted"
    by = None
    if ch and ch.by:
        by = UnitRef(
            act=rec.source.id,
            path=list(ch.by),
            slug=path_slug(ch.by),
            label=f"{ch.by_label} от {rec.source.short} (ДВ, бр. {rec.source.dv.number}"
            f" от {rec.source.dv.year} г.)",
        )
    prev = list(ch.prev) if ch and ch.prev is not None and typ == "renumbered" else None
    doc: dict[str, Any] = {"type": typ, "dv": dump(ch.dv if ch and ch.dv else rec.source.dv)}
    if by:
        doc["by"] = dump(by)
    if typ == "ks-voided":
        doc["ruling"] = rec.source.title
    if prev:
        doc["from"] = [dump(s) for s in prev]
    return Cause.model_validate(doc)


def _version(rec: VersionRec, short_of: dict[str, str]) -> Version:
    n = rec.node
    text = n.text if rec.status != "repealed" and n.text else None
    return Version.model_validate(
        {
            "span": {"from": rec.start, **({"to": rec.stop} if rec.stop else {})},
            "published": rec.published,
            "status": rec.status,
            "cause": dump(_cause(rec, short_of)),
            **({"text": text, "textSha256": text_sha256(text)} if text else {}),
            "consolidation": n.consolidation,
            "lineage": n.lineage,
        }
    )


#: An amending step on an annex: its target is an annex unit, or its words name an annex, a
#: table, a column, a file or a form section ("В приложение № 10 …", "в колона 12 …")
_ANNEX_WORDS_RE = re.compile(
    r"[Пп]риложени[ея]|таблица|таблицата|колона|колони|файл|секция|раздел\s+„[^“]*“\s+на\s+файла"
    # the rows and Roman-numbered points of a tariff: "В т. I се създава ред 35а:", "В раздел
    # IV се създава т. XI:" (ДВ бр. 101/2018, § 99; бр. 15/2018, § 16; ЗКФН приложение)
    r"|\b[Рр]ед(?:ове|а)?\s+\d|\b(?:т\.|[Тт]очка)\s*[IVX]+[а-я]?\b"
)


#: The lead-in of an instruction that opens an annex: "§ 22. В приложения № 13 и 19 се правят
#: следните изменения:" (ДВ бр. 58/2018, ППЗДДС)
_ANNEX_LEAD_RE = re.compile(
    r"^(?:§\s*\d+[а-я]?\.\s*|\d+[а-я]?\.\s*|[а-я]\)\s*)?В\s+приложени[ея]\b"
)


def is_annex_op(op: Any, heads: list[str] | None = None) -> bool:
    """Whether an amending step edits an annex (forms, tables, file layouts): by its target,
    its own words, or the lead-in of the instruction it sits in."""
    if any(t and t[0].t == "annex" for t in (op.targets or [])):
        return True
    if _ANNEX_WORDS_RE.search(op.raw or ""):
        return True
    return any(_ANNEX_LEAD_RE.match(h or "") for h in heads or [])


def table_label(path: Path, versions: dict[str, list[Any]]) -> str:
    """A unit's label; a row of an annex's table without a number is named by its words, as
    ДВ names it: „Приложение, ред „Група жилищни устройствени зони“, колона 6“ (the row's
    number among such rows is only its place)."""
    label = format_path(path)
    k = next((i for i, s in enumerate(path) if s.t == "row"), None)
    if k is None:
        return label
    recs = versions.get(path_slug(path[: k + 1])) or []
    name = recs[-1].node.heading if recs else None
    if not name and recs and k == 1 and recs[-1].node.text.rstrip().endswith(":"):
        # a list of a form, named by the line that leads it („ред „Прилагам следните
        # документи:““, murtvi.parse.structure._form_lists)
        name = recs[-1].node.text
    if not name:
        return label
    name = " ".join(name.split())
    head = format_path(path[:k])
    tail = format_path(path[k + 1 :]) if len(path) > k + 1 else ""
    return ", ".join(x for x in (head, f"ред „{name}“", tail) if x)


def build_units(c: Consolidated) -> list[Unit]:
    st = c.history.final
    assert st is not None
    short_of = {s.id: s.short for s in c.history.sources.values()}
    final_order = [n.slug for n in st.ordered()]
    gone = sorted(
        (s for s in c.history.versions if s not in st.nodes),
        key=lambda s: order_key(c.history.versions[s][-1].node.path),
    )
    units = []
    for slug in [*final_order, *gone]:
        recs = c.history.versions.get(slug, [])
        if not recs:
            continue
        last = recs[-1].node
        units.append(
            Unit(
                slug=slug,
                path=list(last.path),
                label=table_label(last.path, c.history.versions),
                heading=last.heading,
                # a parent changes without a new version ("наименованието „Раздел І …“ се
                # заличава", ДВ бр. 63/2017, § 37 on НПК): the final state's
                parent=st.nodes[slug].parent if slug in st.nodes else last.parent,
                versions=[_version(r, short_of) for r in recs],
                parallel=[_version(r, short_of) for r in c.history.parallel[slug]]
                if c.history.parallel.get(slug)
                else None,
            )
        )
    if c.recipe is not None and c.recipe.annexes == "not-modelled":
        # an annex whose amendments are not applied is not a consolidated text
        for u in units:
            if u.path and u.path[0].t == "annex":
                for v in u.versions:
                    v.consolidation = "partial"
    return units


# --------------------------------------------------------------------------- references


@dataclass
class _Span:
    start: str
    stop: str | None
    enactment: int
    rec: VersionRec


def _fold_ws(text: str) -> str:
    return " ".join(text.split()).rstrip(" .;").lower()


def _reaffirmed(
    units: dict[str, Unit],
    src: str,
    tgt: str,
    intended: int | None,
    stop: str | None,
    *,
    src_units: dict[str, Unit] | None = None,
    since: str | None = None,
    restated: Callable[[str, str], bool] | None = None,
) -> int | None:
    """ "за нарушения по ал. 1, т. 15 – от …" (ЗПФИ чл. 290, ал. 2, т. 12, of 2018): бр.
    25/2022 repealed т. 15; бр. 99/2025 created a new т. 15 and, in the same law, rewrote the
    fines of the points that cite it. A law that creates the unit now at the cited number and
    amends the citing unit on or after that day means the new unit."""
    tu, su = units.get(tgt), (units if src_units is None else src_units).get(src)
    if intended is None or tu is None or su is None or not tu.versions:
        return intended
    now = tu.versions[-1].lineage
    born = next((v for v in tu.versions if v.lineage == now), None)
    if born is not None and now != intended and born.text:
        # "по чл. 18, ал. 3" (ЗЗНН чл. 20, ал. 2): ДВ бр. 11/2024, § 2 puts back at ал. 3 the
        # very words ДВ бр. 54/2023 had there; the citation still finds what it meant
        meant = {v.text for u in units.values() for v in u.versions
                 if v.lineage == intended and v.text}  # fmt: skip
        if _fold_ws(born.text) in {_fold_ws(t) for t in meant}:
            return now
    if (
        born is not None
        and now != intended
        and born.cause is not None
        and born.cause.type in ("amended", "renumbered")
        and born.cause.by is not None
        and (stop is None or stop > born.span.from_)
        and since is not None
        and any(v.span.from_ <= since and v.cause is not None and v.cause.by is not None
                and v.cause.by.act == born.cause.by.act for v in su.versions)
    ):  # fmt: skip
        # "информацията по чл. 115, ал. 5 и 8" (ЗППЦК чл. 120, бр. 26/2020, § 16, in force
        # on promulgation) and the new text of чл. 115, ал. 8 (§ 9 of the same law, in force
        # five months later): the law that rewrote, or renumbered, the cited unit wrote the
        # citing words themselves (later laws may have amended other words of the same list:
        # ЗППЦК чл. 221, ал. 1, т. 4, бр. 26/2020, then бр. 64/2020)
        return now
    if born is not None and now != intended and restated is not None:
        # "разпределя по комисии предложенията по чл. 5, ал. 1 и 2" (ЗИСС чл. 13, ал. 1, т. 7):
        # ДВ бр. 20/2003 put a new ал. 2 in чл. 5; бр. 36/2008 restated чл. 5 whole („Член 5
        # се изменя така:“, § 4) and, in § 11, struck words of т. 7 without touching its „ал.
        # 1 и 2“. A law that wrote the cited unit's whole text anew and amended the citing
        # unit kept the citation for that text (sample 12, false). A renumbering, or a change
        # of other words of the cited unit, chooses nothing (test_timeline_export)
        mine = {
            v.cause.by.act
            for v in su.versions
            if v.cause is not None and v.cause.type == "amended" and v.cause.by is not None
        }
        for v in tu.versions:
            if (
                v.lineage == now
                and v.span.from_ >= born.span.from_
                and v.cause is not None
                and v.cause.type == "amended"
                and v.cause.by is not None
                and v.cause.by.act in mine
                and (stop is None or stop > v.span.from_)
                and restated(tgt, v.span.from_)
            ):
                return now
    if born is None or now == intended or born.cause is None or born.cause.type != "inserted":
        return intended
    if stop is not None and stop <= born.span.from_:
        return intended  # the citation is gone before the new unit comes (КСО чл. 124, ал. 1)
    by = born.cause.by.act if born.cause.by else None
    # the citing unit's own words amended by that law (moving it is no new choice)
    if by and any(v.cause is not None and v.cause.type == "amended" and v.cause.by is not None
                  and v.cause.by.act == by and v.span.from_ >= born.span.from_
                  for v in su.versions):  # fmt: skip
        return now
    return intended


def _lineage_at(units: dict[str, Unit], slug: str, date: str) -> int | None:
    u = units.get(slug)
    if u is None:
        return None
    for v in u.versions:
        if v.span.from_ <= date and (v.span.to is None or date < v.span.to):
            return v.lineage
    return None


def _slug_at(by_lineage: dict[int, list[tuple[str, str, str | None]]], lineage: int,
             date: str) -> str | None:  # fmt: skip
    """Where a unit of that lineage stood on that day."""
    for slug, a, b in by_lineage.get(lineage, []):
        if a <= date and (b is None or date < b):
            return slug
    return None


def build_references(
    c: Consolidated,
    units: list[Unit],
    registry: Registry,
    law: list[Unit] | None = None,
    enacted: dict[str, str] | None = None,
) -> tuple[list[Reference], dict[str, VersionRec]]:
    """``law`` are the units of the law a правилник implements, when rebuilt in the same
    run: an алинея its own article never had is read against them. ``enacted`` gets, for
    each reference to a unit of another act, the day its words were enacted (read against
    that act's history when every act is rebuilt: :func:`intend_cross_act`)."""
    by_slug = {u.slug: u for u in units}
    law_slug = {u.slug: u for u in law or []}

    def law_has(day: str) -> Callable[[Path], bool] | None:
        if not law_slug:
            return None

        def has(p: Path) -> bool:
            u = law_slug.get(path_slug(p))
            return u is not None and any(
                v.status in ("live", "pending")
                and v.span.from_ <= day
                and (v.span.to is None or day < v.span.to)
                for v in u.versions
            )

        return has

    by_lineage: dict[int, list[tuple[str, str, str | None]]] = {}
    for u in units:
        for v in u.versions:
            if v.lineage is not None:
                by_lineage.setdefault(v.lineage, []).append((u.slug, v.span.from_, v.span.to))
    refs: list[Reference] = []
    origin: dict[str, VersionRec] = {}
    spent = _amending_units(c)
    # When were these words enacted? A renumbered unit carries its words (same lineage,
    # same enactment) to a new path; the legislator's intent dates from the first day the
    # words are in force. Not from publication: an amendment that inserts ал. 4 and in
    # the same act rewrites "ал. 1 – 3" as "ал. 1 – 4" (both in force later) means the
    # new ал. 4, not the one that stands there while the change is pending.
    #: the live versions of each (lineage, enactment), under whatever number they stood
    carried: dict[tuple[int, int], list[tuple[str, str | None, str]]] = {}
    for recs in c.history.versions.values():
        for rec in recs:
            if rec.status != "live":
                continue
            k = (rec.node.lineage, rec.node.enactment)
            carried.setdefault(k, []).append((rec.start, rec.stop, rec.node.text or ""))

    def words_since(k: tuple[int, int], quote: str, start: str) -> str:
        """The first day of the unbroken run of versions up to ``start`` that read
        ``quote``. "Досегашната ал. 7 става ал. 8 и в нея думите „2, 3 и 5“ се заменят с
        „2, 3, 5 и 6“" (ЗДДС, ДВ бр. 97/2017, § 7): "ал. 6" is the new ал. 6 the same §
        creates, not the one that stood there when the unit was enacted."""
        day = start
        while (prev := next((a for a, b, t in carried.get(k, []) if b == day and quote in t),
                            None)) is not None:  # fmt: skip
            day = prev
        return day

    def exists(p: Path) -> bool:
        return path_slug(p) in by_slug

    crime_units = {
        u.slug
        for u in by_slug.values()
        if any(v.text and _NAMES_CRIMES_RE.search(v.text) for v in u.versions)
    }

    def names_crimes(p: Path) -> bool:
        return path_slug(p) in crime_units

    def lead_bases(path: Path, date: str) -> tuple[Path, ...]:
        """Units cited by the lead-in ("… :") of the citing unit's parent on ``date``."""
        if len(path) < 2:
            return ()
        parent = by_slug.get(path_slug(path[:-1]))
        if parent is None:
            return ()
        v = next(
            (x for x in parent.versions
             if x.span.from_ <= date and (x.span.to is None or date < x.span.to)),
            None,
        )  # fmt: skip
        if v is None or not v.text or not v.text.rstrip().endswith(":"):
            return ()
        found = extract_refs(v.text, act=c.slug, src=path[:-1], registry=registry)
        out = tuple(m.path for m in found if m.act == c.slug and m.path)
        # "Ако деецът след деянието по предходния член …, наказанието е: … в) по ал. 3,
        # буква „а“ …" (НК чл. 343а, ал. 1): the lead-in cites the article before
        if (
            path[0].t == "art"
            and PREVIOUS_ARTICLE_RE.search(v.text)
            and (prev := previous_article(path[0], exists)) is not None
        ):
            out = (*out, prev)
        return out

    def sibling_act(path: Path, date: str) -> tuple[str, str | None] | None:
        """The other act the previous sibling point names on ``date``: "1. чл. 79, ал. 1,
        т. 3 и 4, … и чл. 182, ал. 1, т. 1 от ЗОП …; 2. чл. 79, ал. 1, т. 7 и 8 …"
        (ППЗОП чл. 65, ал. 1): a list the act name closed in the point before."""
        if not path or path[-1].t not in ("item", "letter") or path[-1].n < 2:
            return None
        last = path[-1]
        # the подбуква before „вв“ is „бб“
        k = last.n - 1
        before = Segment(t=last.t, n=k, s=k if is_subletter(last) else 0)
        prev = by_slug.get(path_slug((*path[:-1], before)))
        if prev is None:
            return None
        v = next(
            (x for x in prev.versions
             if x.span.from_ <= date and (x.span.to is None or date < x.span.to)),
            None,
        )  # fmt: skip
        if v is None or not v.text:
            return None
        found = extract_refs(v.text, act=c.slug, src=tuple(prev.path), registry=registry)
        named = [(m.act, m.act_text) for m in found if m.path and m.act != c.slug]
        if named and last.t == "letter":
            # "6а. … изискванията: а) на чл. 26, ал. 2, т. 1, буква „а“ от Закона за пътищата;
            # б) на чл. 139, ал. 1, т. 2 за масата …" (ЗАП чл. 2, ал. 5, т. 6а; AI review
            # round 4): a буква names its act in its own words; the act of the one before is
            # no reading of it, and this act never had the unit: of an act not known
            return UNRESOLVED, None
        return named[-1] if named else None

    memo: dict[tuple[str, str], list[Any]] = {}

    def refs_of(text: str, path: Path) -> list[Any]:
        k = (text, path_slug(path))
        if k not in memo:
            memo[k] = extract_refs(text, act=c.slug, src=path, registry=registry)
        return memo[k]

    def text_on(path: Path, date: str) -> str | None:
        u = by_slug.get(path_slug(path))
        if u is None:
            return None
        v = next(
            (x for x in u.versions
             if x.span.from_ <= date and (x.span.to is None or date < x.span.to)),
            None,
        )  # fmt: skip
        return v.text if v is not None else None

    def crimes_lead(path: Path, date: str) -> tuple[str, str | None] | None:
        """The Наказателния кодекс, when the lead-in of the citing point lists crimes
        ("… обвиняем за престъпление по:") and this act is not the НК."""
        if len(path) < 2 or path[-1].t != "item" or names_crimes(path):
            return None
        text = text_on(path[:-1], date)
        if not text or not _CRIMES_LEAD_RE.search(text):
            return None
        nk = registry.resolve("Наказателния кодекс")
        if nk == c.slug:
            return None
        return (nk, None) if nk else ("unresolved", "Наказателния кодекс")

    def lead_act(path: Path, date: str) -> tuple[str, str | None] | None:
        """The one other act the lead-in of the citing point names: "8. … по Закона за
        опазване на околната среда: … в) решение по чл. 116ж, ал. 4"; "… обвиняем за
        престъпление по: … 24. член 337, ал. 1 – 4, …" (the Наказателния кодекс)."""
        for k in (1, 2):
            if len(path) <= k or path[-1].t not in ("item", "letter"):
                return None
            text = text_on(path[:-k], date)
            if not text or not text.rstrip().endswith(":"):
                continue
            if _CRIMES_LEAD_RE.search(text):
                nk = registry.resolve("Наказателния кодекс")
                if nk == c.slug:
                    return None
                return (nk, None) if nk else ("unresolved", "Наказателния кодекс")
            found = refs_of(text, path[:-k])
            if any(m.act == c.slug for m in found):
                return None
            named = {(m.act, m.act_text) for m in found if m.act != c.slug}
            if not named:
                # "8. копия от документите, доказващи съответствие с изискванията на глави шеста
                # и седма от Закона за опазване на околната среда, както следва:"
                # (ЗИККБКЗИСПТПМТУ чл. 11, ал. 1): a law in force outside the corpus
                named = {
                    (slug, None) if slug else ("unresolved", name)
                    for name, slug in registry.find_outside(text)
                    if slug != c.slug
                }
            return named.pop() if len({a for a, _ in named}) == 1 else None
        return None

    def amended_before(path: Path, date: str) -> tuple[str, str | None] | None:
        """The act the § before amends: "§ 14. В Закона за народните читалища (обн., …) се
        правят следните изменения: …" then "§ 15. … в изпълнение на програмата по чл. 26а,
        ал. 2 …" (ЗМДВИПОРНСМГ, ДВ бр. 28/2020): a unit this act never had is that act's."""
        if not path or path[0].t != "sec" or path[0].n < 2:
            return None
        prev = (Segment(t="sec", n=path[0].n - 1, zone=path[0].zone),)
        if path_slug(prev) not in spent or not (text := text_on(prev, date)):
            return None
        m = _CTX_ACT_RE.match(_GLUED_IN_RE.sub(r"\1 ", text))
        if m is None:
            return None
        name = " ".join(m.group("act").split())
        slug = registry.resolve(name)
        if slug is None and (on := registry.match_outside(name, 0)) is not None:
            slug = on[1]
        if slug == c.slug:
            return None
        return (slug, None) if slug else ("unresolved", name)

    def closing_act(path: Path, date: str) -> tuple[str, str | None] | None:
        """The act the last point of the list names at its very end: "1. членове 108а, 109
        …; … 27. член 354а, ал. 1 – 3 от Наказателния кодекс." closes every point's list."""
        if not path or path[-1].t != "item":
            return None
        last = None
        for n in range(path[-1].n + 1, path[-1].n + 80):
            sib = (*path[:-1], Segment(t="item", n=n))
            if path_slug(sib) in by_slug:
                last = sib
        if last is None or not (text := text_on(last, date)):
            return None
        found = refs_of(text, last)
        if not found or found[-1].act == c.slug or not found[-1].path:
            return None
        if text[found[-1].end :].strip(" .;") != "":
            return None
        return found[-1].act, found[-1].act_text

    def writers_own_sec(m: Any, change: Any) -> Any:
        """ "… чл. 192в и § 139 от преходните и заключителните разпоредби на Закона за водите"
        (ЗРВКУ чл. 13, ал. 1, т. 2, б. „в“), written by § 132 of the Закон за изменение и
        допълнение на Закона за водите (ДВ бр. 65/2006): a § of the act it amends numbered
        past the § that writes it is the amending law's own (its ПЗР runs on after its §§
        on that act); not a unit of the act named."""
        if (
            change is None
            or m.act in (c.slug, UNRESOLVED)
            or len(m.path) != 1
            or m.path[0].t != "sec"
            or not change.by
            or change.by[0].t != "sec"
            or change.by[0].n < 50
            or m.path[0].n <= change.by[0].n
        ):
            return m
        src = c.history.sources.get(change.source)
        if src is None or src.seed or src.ks:
            return m
        named = registry.get(m.act)
        forms = {named.title, named.genitive, *named.forms}
        if not any(
            re.search(r"\bизменение(?:\s+и\s+допълнение)?\s+на\s+" + re.escape(f), src.title,
                      re.IGNORECASE)
            for f in forms if f
        ):  # fmt: skip
            return m
        return replace(m, act=UNRESOLVED, act_text=src.title)

    for slug, recs in c.history.versions.items():
        if slug in spent:
            continue
        keyed: dict[tuple[str, str, str, str], list[_Span]] = {}
        meta: dict[tuple[str, str, str, str], tuple[Any, int]] = {}
        for rec in recs:
            if rec.status != "live" or not rec.node.text:
                continue
            for m0 in extract_refs(
                rec.node.text,
                act=c.slug,
                src=rec.node.path,
                registry=registry,
                exists=exists,
                bases=lead_bases(rec.node.path, rec.start),
                sibling=(
                    sibling_act(rec.node.path, rec.start)
                    or lead_act(rec.node.path, rec.start)
                    or closing_act(rec.node.path, rec.start)
                    or amended_before(rec.node.path, rec.start)
                ),
                names_crimes=names_crimes,
                basis_has=law_has(rec.start),
                crimes_of=crimes_lead(rec.node.path, rec.start),
            ):
                m = writers_own_sec(m0, rec.node.change)
                key = (m.act, path_slug(m.path), m.kind, m.quote)
                spans = keyed.setdefault(key, [])
                meta.setdefault(key, (m, m.start))
                if (
                    spans
                    and spans[-1].stop == rec.start
                    and spans[-1].enactment == rec.node.enactment
                ):
                    spans[-1].stop = rec.stop
                    continue
                if spans and spans[-1].start == rec.start:
                    continue  # the same citation twice in one text
                spans.append(_Span(rec.start, rec.stop, rec.node.enactment, rec))
        items = sorted(
            ((sp.start, meta[k][1], k, sp) for k, sps in keyed.items() for sp in sps),
            key=lambda x: (x[0], x[1]),
        )
        src_path = recs[-1].node.path
        for i, (_, _, ikey, sp) in enumerate(items, start=1):
            m, _ = meta[ikey]
            rid = f"{c.slug}-{slug.replace('/', '-')}--r{i}"
            tgt_label_act = (
                c.short
                if m.act == c.slug
                else (m.act_text if m.act == "unresolved" else registry.get(m.act).short)
            )
            intended = None
            if (
                enacted is not None
                and m.act not in (c.slug, "unresolved")
                and m.path
                and not _COMMENCEMENT_RE.match(sp.rec.node.text)
            ):
                enacted[rid] = words_since((sp.rec.node.lineage, sp.rec.node.enactment), m.quote,
                                         sp.start)  # fmt: skip
            if m.act == c.slug and m.path and not _COMMENCEMENT_RE.match(sp.rec.node.text):
                since = words_since((sp.rec.node.lineage, sp.rec.node.enactment), m.quote,
                                    sp.start)  # fmt: skip
                tgt_then = m.path
                was = _slug_at(by_lineage, sp.rec.node.lineage, since)
                if was is not None and was != slug:
                    # "лицата по ал. 1 и 2" in чл. 247б, ал. 3, renumbered as чл. 247в (ДВ бр.
                    # 110/2020): on the day its words were enacted they meant чл. 247б, ал. 1.
                    # So within an article: "… посочени в т. 1" in ЗПФИ чл. 49, ал. 8, т. 4,
                    # which бр. 99/2025 made ал. 9 with its points, meant ал. 8, т. 1. The part
                    # of the cited path the citing unit shares is read where it stood then.
                    wp = parse_slug(was)
                    # only the units around the citing one: its own number, if it moved, is
                    # not the cited one's ("по т. 35" in КЗ ДР § 1, т. 35, which бр. 84/2023
                    # made of т. 34, still means т. 35)
                    nk = 0
                    while nk < min(len(m.path), len(src_path) - 1) and m.path[nk] == src_path[nk]:
                        nk += 1
                    if (
                        nk > 0
                        and len(wp) == len(src_path)
                        and [x.t for x in wp[:nk]] == [x.t for x in src_path[:nk]]
                    ):
                        tgt_then = (*wp[:nk], *m.path[nk:])
                intended = _lineage_at(by_slug, path_slug(tgt_then), since)
                intended = _reaffirmed(by_slug, slug, path_slug(m.path), intended, sp.stop,
                                       since=since,
                                       restated=lambda u, d: _restated(c, u, d))  # fmt: skip
            refs.append(
                Reference.model_validate(
                    {
                        "id": rid,
                        "src": dump(
                            UnitRef(
                                act=c.slug,
                                path=list(src_path),
                                slug=slug,
                                label=unit_label(src_path, c.short),
                            )
                        ),
                        "tgt": dump(
                            UnitRef(
                                act=m.act,
                                path=list(m.path),
                                slug=path_slug(m.path),
                                label=unit_label(m.path, tgt_label_act or m.act),
                            )
                        ),
                        "kind": m.kind,
                        "quote": m.quote,
                        "start": m.start,
                        "end": m.end,
                        "live": {"from": sp.start, **({"to": sp.stop} if sp.stop else {})},
                        **({"intended": intended} if intended is not None else {}),
                    }
                )
            )
            origin[rid] = sp.rec
    return refs, origin


#: "… привлечено като обвиняем за престъпление по:" (ЗОПДНПИ чл. 22, ал. 1 of 2012): the
#: points below list articles of the Наказателния кодекс, the only act that defines crimes
_CRIMES_LEAD_RE = re.compile(r"\bпрестъплени(?:е|я|ето|ята)\b(?:\s+[^\s:;.]+){0,6}?\s+по\s*:\s*$")


#: "Законът влиза в сила от 1 септември 1999 г., с изключение на разпоредбите на чл. 143,
#: ал. 6 …" (ЗДвП, § 13): it names units as numbered when it was enacted and is spent once
#: they are in force, so a later renumbering does not misdirect it.
_COMMENCEMENT_RE = re.compile(
    r"^(?:\(1\)\s*)?(?:Законът|Кодексът|Правилникът|Наредбата|Този закон|Настоящият закон)"
    r"\s+влиза\s+в\s+сила\b"
)


#: "§ 2. В Закона за горите:" / "§ 3. В Закона за защита на растенията от болести и
#: неприятели: В чл. 10, ал. 1 …" (НК, ПР of 1968): an act named without "(обн., …)"
_OTHER_ACT_LEAD_RE = re.compile(
    r"^(?:Във|В)\s+(?:Закона|Кодекса|Указа|Наредбата|Правилника)\s+за\s+[^:;.()]{3,200}:"
    # "§ 3. Член 271 от Наказателния кодекс се изменя, както следва: …" (ЗАНН of 1969)
    r"|^(?:Член|Чл\.)\s+\d+[а-я]?\s+от\s+[А-Я][^():;]{3,120}?\s+се\s+(?:изменя|допълва)"
    # "§ 4. Член 2 от Закона за задълженията и договорите се отменява." (ЗНА of 1973)
    r"|^(?:Член|Чл\.)\s+\d+[а-я]?\s+от\s+[А-Я][^():;]{3,120}?\s+се\s+отменя(?:ва)?\b"
    # "§ 5. В дял III и IV от Кодекса на труда от 1951 г. се правят следните изменения:" (КТ)
    # "§ 11. В чл. 41 от Закона за здравното осигуряване (обн., ДВ, бр. 70 от 1998 г.; изм.,
    # бр. 93 и 153 от 1998 г.) се правят следните изменения и допълнения:" (ЗДСл, ПЗР): the
    # history note may hold ";"
    r"|^(?:Във|В)\s+[^:;()]{0,80}?\s+от\s+(?:Закона|Кодекса)\s+[^:;()]{3,150}?"
    r"(?:\s*\([^()]*\))?\s+се\s+правят\s+следните\s+(?:изменения|допълнения)"
    # "§ 29. В преходните и заключителните разпоредби на Закона за изменение и допълнение на
    # Закона за одобрение и приложение на общия градоустройствен план на София (ДВ, бр. 41 от
    # 1998 г.) се правят следните изменения:" (ЗУТ, ЗР)
    r"|^(?:Във|В)\s+(?:преходните|заключителните|допълнителните)(?:\s+и\s+\w+)?\s+"
    r"разпоредби\s+на\s+(?:Закона|Кодекса)\s+[^:;]{3,300}?\s+се\s+правят\s+следните"
)


#: "§ 4. Настоящият закон влиза в сила от 1 януари 1951 г. и отменява: 1. Закона за
#: задълженията и договорите. 2. Търговския закон, с изключение на чл. 14 – 26, …" (ЗЗД, ПР):
#: its points name the acts it repealed and their articles, never this act's
_REPEALS_ACTS_RE = re.compile(
    r"^(?:Законът|Кодексът|Този закон|Настоящият закон|Този кодекс|Настоящият кодекс)"
    r"\s+влиза\s+в\s+сила\b[^:]{0,200}?\bи\s+отменя(?:ва)?\s*:"
)


_GLUED_IN_RE = re.compile(r"^(Във|В)(?=(?:Закона|Кодекса|Указа|Наредбата|Правилника)\b)")


def _amending_units(c: Consolidated) -> set[str]:
    """§§ of the act that amend *other* acts ("В Закона за … (обн., …) се правят …")
    and everything under them. Their citations point into the amended act and they
    are spent once in force, so they carry no live references of this act. The lead may
    be an алинея of the §: "§ 9. (1) В Закона за застраховането (обн., …) се правят
    следните изменения: …" (ЗКФН, ПЗР, ДВ бр. 8/2003); then that алинея alone."""
    out: set[str] = set()
    for slug, recs in c.history.versions.items():
        n = recs[-1].node
        # "§ 4. ВЗакона за данъците върху доходите …" (ЗНСО, ДВ бр. 61/2015): a space lost
        # in ДВ's own HTML
        text = _GLUED_IN_RE.sub(r"\1 ", n.text or "")
        if (
            n.path[0].t == "sec"
            and (len(n.path) == 1 or (len(n.path) == 2 and n.path[1].t == "para"))
            and (
                _CTX_ACT_RE.match(text)
                or _OTHER_ACT_LEAD_RE.match(text)
                or _REPEALS_ACTS_RE.match(text)
            )
        ):
            out.add(slug)
    return {s for s in c.history.versions if any(s == o or s.startswith(o + "/") for o in out)}


# --------------------------------------------------------------------------- findings

KIND_BG = {
    "dangling": "несъществуваща разпоредба",
    "absent": "липсваща към датата",
    "repealed": "отменена разпоредба",
    "pending": "невлязла в сила",
    "misdirected": "пренасочена",
    "ambiguous": "двусмислена",
    "act-repealed": "отменен акт",
    "ks-voided": "противоконституционна",
    "orphan-delegation": "осиротял подзаконов акт",
}

_UNREVIEWED_BG = (
    "Непрегледано от юрист: до първия кръг човешки преглед проблемът е най-много „Вероятно“."
)
_UNREVIEWED_EN = (
    "Not yet reviewed by a lawyer: capped at Probable until the first human review round."
)


def _fmt_date(iso: str) -> str:
    d = dt.date.fromisoformat(iso)
    return f"{d.day:02d}.{d.month:02d}.{d.year}"


def _dv(src: Source) -> tuple[str, str]:
    return (
        f"ДВ, бр. {src.dv.number} от {src.dv.year} г.",
        f"State Gazette No. {src.dv.number}/{src.dv.year}",
    )


def _where_now(units: list[Unit], lineage: int | None, as_of: str) -> Unit | None:
    if lineage is None:
        return None
    for u in units:
        for v in u.versions:
            if (
                v.lineage == lineage
                and v.status == "live"
                and v.span.from_ <= as_of
                and (v.span.to is None or as_of < v.span.to)
            ):
                return u
    return None


def _references_struck_too(tc: Consolidated, slug: str) -> bool:
    """The law that repealed the unit struck the act's references to it as well: „Член 18
    се отменя, както и срещаните в закона позовавания на него“ (ДВ бр. 8/2003, § 8, ЗППЦК;
    AI review round 2)."""
    recs = tc.history.versions.get(slug) or []
    for rec in recs:
        ch = rec.node.change
        if (
            rec.status == "repealed"
            and ch is not None
            and re.search(r"позовавания(?:та)?\s+на\s+(?:тях|него|нея)", ch.raw or "")
        ):
            return True
    return False


def _lost_dash(r: Reference, units: dict[str, Unit]) -> bool:
    """„по чл. 18, ал. 1, т. 13, 5, 6, 8 и 9 от Закона за юридическите лица с нестопанска цел“
    (ЗЕ чл. 152, ал. 1, as ДВ бр. 107/2003 prints it; AI review round 5): a point number of
    two rising digits the list goes on above, where the unit never had so many points, is
    „т. 1 – 3“ with its dash lost."""
    last = r.tgt.path[-1] if r.tgt.path else None
    if last is None or last.t != "item" or last.s or not 12 <= last.n <= 89:
        return False
    a, b = divmod(last.n, 10)
    m = re.search(rf"т\.\s*{last.n}\s*,\s*(\d+)", r.quote or "")
    if m is None or not a < b < int(m.group(1)):
        return False
    up = path_slug(tuple(r.tgt.path[:-1]))
    points = {
        u.path[-1].n
        for k, u in units.items()
        if k.startswith(up + "/") and k.count("/") == up.count("/") + 1 and u.path[-1].t == "item"
    }
    return bool(points) and max(points) < last.n and all(n in points for n in range(a, b + 1))


def _ambiguous_para(r: Reference, units: dict[str, Unit]) -> bool:
    """„по чл. 143, т. 17 – 19“ (ЗГВ чл. 148, ал. 1): a point cited without its алинея, in
    an article whose алинеи hold no such point directly but more than one of them holds it
    (чл. 143, ал. 1 and ал. 3 both have т. 17). Which one is meant the text does not say, so
    „never existed“ is not settled (sample of scale run 50336235107)."""
    path = tuple(r.tgt.path)
    if len(path) < 2 or path[0].t not in ("art", "sec") or path[1].t != "item":
        return False
    if r.tgt.slug in units:
        return False
    alts = [
        k for k in range(1, 40)
        if path_slug((path[0], Segment(t="para", n=k), *path[1:])) in units
    ]  # fmt: skip
    return len(alts) > 1


def _moved_within_range(r: Reference, tunits: list[Unit], as_of: str) -> bool:
    """A member of a range („ал. 1 – 6“) whose meant text was renumbered but is still
    inside the range: the range still names it (ЗКПО чл. 43, ал. 7; ЗМИП чл. 96, ал. 5;
    ЗОВСРБ чл. 28, ал. 5; ЗДДФЛ чл. 22г, ал. 7, AI review round 2). Only text that left the
    range is misdirected."""
    m = _DESIGNATOR_RE.search(r.quote)
    cm = parse_citation(r.quote, m.start()) if m else None
    now = _where_now(tunits, r.intended, as_of)
    if cm is None or now is None or not r.tgt.path:
        return False
    tgt_last = r.tgt.path[-1]
    here = now.path[-1]
    if len(now.path) != len(r.tgt.path) or here.t != tgt_last.t:
        return False
    if [s.model_dump() for s in now.path[:-1]] != [s.model_dump() for s in r.tgt.path[:-1]]:
        return False
    for t in cm.targets:
        if t.end is None:
            continue
        a, b = t.start[-1], t.end[-1]
        if a.t == b.t == here.t and (a.n, a.s) <= (tgt_last.n, tgt_last.s) <= (b.n, b.s):
            return (a.n, a.s) <= (here.n, here.s) <= (b.n, b.s)
    return False


def _deferred_together(
    r: Reference, src_unit: Unit | None, tgt_unit: Unit | None, holder: Unit | None = None
) -> bool:
    """A citation of a unit not yet in force, both written by the same ДВ issue: the law
    put the cited unit in force later on purpose ("чл. 12 – 23 … влизат в сила 9 месеца след
    обнародването", ЗППИ ПЗР § 8); the citation waits for it. So too when a later law changed
    the cited unit before it came into force (ЗППИ чл. 19, ал. 3, amended by ДВ бр. 55/2026
    while it waited): its article (``holder``) still waits under the issue that wrote both."""
    if src_unit is None or tgt_unit is None:
        return False
    cit = _version_at(src_unit, r.live.from_)
    if cit is None or cit.cause.dv is None:
        return False
    issue = (cit.cause.dv.number, cit.cause.dv.year)
    return any(
        v.status == "pending" and v.cause.dv is not None
        and (v.cause.dv.number, v.cause.dv.year) == issue
        for u in (tgt_unit, holder) if u is not None
        for v in u.versions
    )  # fmt: skip


def _version_at(u: Unit | None, date: str) -> Version | None:
    if u is None:
        return None
    for v in u.versions:
        if v.span.from_ <= date and (v.span.to is None or date < v.span.to):
            return v
    return None


def _by_act(v: Version | None) -> str | None:
    return v.cause.by.act if v is not None and v.cause.by is not None else None


def _enacted(c: Consolidated, r: Reference, by_slug: dict[str, Unit]) -> str:
    """When the citing words were enacted, as far as the data shows: the reference's own
    start, or, in a seeded act, the act's promulgation for a unit the seed prints without
    any change note (ДОПК ПЗР § 6, ал. 1 is the text of 2005, though the seed starts in
    2021)."""
    if c.seed is None or not c.promulgated:
        return r.live.from_
    unit = by_slug.get(r.src.slug)
    if unit is None or any(v.cause.type != "seed" for v in unit.versions):
        return r.live.from_
    noted = {u.slug for u in c.base_act.units if c.seed.notes.get(u.line)}
    chain = [
        r.src.slug,
        *(r.src.slug.rsplit("/", k)[0] for k in range(1, r.src.slug.count("/") + 1)),
    ]
    if any(s in noted for s in chain):
        return r.live.from_
    return c.promulgated.date or r.live.from_


#: "Нов – ДВ, бр. 60 от 2011 г., в сила от 5.08.2011 г." (a seed's note): the unit's creation
_NEW_NOTE_RE = re.compile(r"^(?:Нов|Нова|Ново|Нови)\s*[–-]\s*ДВ,\s*бр\.\s*(\d+)\s+от\s+(\d{4})")


def _break_issue(units: dict[str, Unit], slug: str, broken: str | None) -> str | None:
    """The promulgation of the ДВ issue that repealed or voided the cited unit, or the
    unit holding it, as of ``broken``: "§ 4а … обявен за противоконституционен … – бр. 45
    от 2011 г." on § 4а of КСО, whose ал. 9 the seed shows voided with it."""
    if broken is None:
        return None
    parts = slug.split("/")
    got: list[str] = []
    for k in range(len(parts), 0, -1):
        v = _version_at(units.get("/".join(parts[:k])), broken)
        if v is not None and v.status in ("repealed", "voided") and v.cause.dv is not None:
            got.append(v.cause.dv.date or "")
    return min((d for d in got if d), default=None)


def _words_enacted(c: Consolidated, r: Reference, src_unit: Unit | None) -> str | None:
    """The promulgation of the citing unit, as far as the data shows: its first version
    from ДВ; in a seeded act, the latest "Нов – ДВ, бр. …" note on it or on a unit that
    holds it (none: unknown)."""
    if src_unit is None or not src_unit.versions:
        return None
    first = src_unit.versions[0]
    if c.seed is None or first.cause.type != "seed":
        return first.published or first.span.from_
    ups = range(1, r.src.slug.count("/") + 1)
    chain = {r.src.slug, *(r.src.slug.rsplit("/", k)[0] for k in ups)}
    dates = {(d.year, d.number): d.date for d in c.seed.history}
    got: list[str] = []
    for u in c.base_act.units:
        if u.slug not in chain:
            continue
        for n in c.seed.notes.get(u.line, []):
            if (m := _NEW_NOTE_RE.match(n.raw)) and (d := dates.get((int(m[2]), int(m[1])))):
                got.append(d)
    return max(got) if got else None


#: "по отменения чл. 91", "на отменената ал. 3 на чл. 127", "отменените т. 2 и 3": the
#: text itself names the unit as repealed
#: "Отмяната на членове 45 и 46 … важат и за браковете …" (ЗЛС чл. 159, ал. 1): the repeal
#: itself is what the text speaks of
_REPEALED_ADJ_RE = re.compile(
    r"\bотменен(?:ия|ият|ата|ото|ите|а|о|и)?\s*$|\bотмяната\s+на\s*$", re.IGNORECASE
)


def _named_as_repealed(r: Reference, src_unit: Unit) -> bool:
    """The citing text calls the cited unit repealed ("по отменения чл. 91", КСО ПЗР § 6а):
    it names a repealed unit on purpose, so no kind of finding applies."""
    if r.start is None:
        return False
    for v in src_unit.versions:
        text = v.text or ""
        if r.quote and text[r.start : r.start + len(r.quote)] == r.quote:
            if _REPEALED_ADJ_RE.search(text[max(0, r.start - 30) : r.start]):
                return True
            # "по чл. 76г, ал. 1 (отм. – ДВ, бр. 95 от 2015 г.) от Закона за акцизите …"
            # (ЗВНАУА чл. 3): the citation carries its own repeal note (AI review round 2)
            return bool(_OWN_REPEAL_NOTE_RE.match(text, r.start + len(r.quote))) or bool(
                re.search(r"\((?:отм|отменен)", r.quote)
            )
    return False


_OWN_REPEAL_NOTE_RE = re.compile(r"\s*\((?:отм|отменен\w*)\b")


_LIST_GOES_ON_RE = re.compile(r"(?:\s*(?:,|\bи\b|\bили\b|[–-])?\s*\d+[а-я]?(?![\dа-я]))*")


def _citation_rewritten(quote: str, before: str, after: str) -> bool:
    """The citing words, with the numbers that close the list after them, differ before
    and after an amendment: „по ал. 2, 3, 4, 5, 6 и 7 се определят“ became „по ал. 2, 3, 4, 5,
    6 7, 8 и 9 се определят“ (ДВ бр. 98/2015, § 12, т. 18, б. „з“, ЗЗО чл. 72, ал. 10)."""
    if quote not in after:
        return False
    i = after.index(quote) + len(quote)
    m = _LIST_GOES_ON_RE.match(after, i)
    window = quote + after[i : m.end() if m else i]
    return window not in before


def _kept_on_purpose(
    kind: str,
    r: Reference,
    *,
    broken: str | None,
    as_of: str,
    tgt_unit: Unit | None,
    tgt_v: Version | None,
    src_unit: Unit | None,
    units: list[Unit],
    enacted: str | None = None,
    cut: str | None = None,
) -> DeliberateRule | None:
    """The legislator saw the citation when it broke it, so it is not a defect: the rule
    that says so (``DELIBERATE_REASON``), or None.

    - The text names the cited unit as repealed ("по отменения чл. 91").

    - Enacted after the break, in a transitional zone (ПР, ПЗР, ПДР): words written
      after the cited unit was repealed or voided, to settle what follows from that (КСО
      ПЗР § 4б, ДВ бр. 60/2011, on § 4а, voided by КС Решение № 7/2011, ДВ бр. 45/2011).
      ``enacted`` is the promulgation of the citing words; ``cut`` that of the ДВ issue
      that repealed or voided the cited unit or a unit holding it (a seed's note gives it).

    - Repealed: the act that repeals the cited unit amends the citing unit, effective the
      same day, or wrote the citing unit in the same ДВ issue ("§ 29. … с изключение на:
      1. член 39 …": ДВ бр. 86/2018 repeals чл. 39 in
      § 22 and, in § 127, strikes words of § 29, т. 1 and repeals its т. 2 and 3, ЗОП).
    - Misdirected: the cited unit, voided or repealed, was re-created under its number by
      an act that also amends the citing article (КС Решение № 11/2024 voids ГПК чл. 78а;
      ДВ бр. 55/2025 creates a new чл. 78а on the same costs in § 3 and amends чл. 329,
      ал. 1 in § 11, so чл. 329, ал. 2 cites the successor)."""
    if src_unit is not None and _named_as_repealed(r, src_unit):
        return "named-repealed"
    if (
        kind in ("repealed", "ks-voided")
        and enacted
        and cut
        and enacted > cut
        and r.src.path
        and r.src.path[0].zone in ("pr", "pzr", "pdr")
    ):
        return "transitional-after-break"
    if kind in ("repealed", "absent") and broken and src_unit is not None:
        # absent: tgt_v is the rewrite of an enclosing unit that left the cited unit out
        by = _by_act(tgt_v)
        together = by is not None and any(
            v.span.from_ == broken and _by_act(v) == by for v in src_unit.versions
        )
        # or the same ДВ issue wrote the citing words and repealed the cited unit: "Лицата
        # по чл. 4, т. 38 и 39 от Закона за мерките срещу изпирането на пари … могат да
        # продължат … до 1 юли 2026 г." (ЗПК, ПЗР § 3, ал. 1, ДВ бр. 54/2025, whose § 18
        # repeals those points from that day)
        made = next((v for v in src_unit.versions if v.cause.type in ("enacted", "inserted")), None)
        cut_dv = tgt_v.cause.dv if tgt_v is not None else None
        same_issue = (
            made is not None
            and made.cause.dv is not None
            and cut_dv is not None
            and (made.cause.dv.year, made.cause.dv.number) == (cut_dv.year, cut_dv.number)
        )
        return "repealed-together" if together or same_issue else None
    if kind == "misdirected" and tgt_unit is not None and src_unit is not None:
        # the act that moved the cited number's present text there amends the citing unit the
        # same day: „Досегашната ал. 3 става ал. 6 …“ and „Досегашната ал. 8 става ал. 10 и в
        # нея думите „и 7“ се заменят със „7, 8 и 9““ (ДВ бр. 98/2015, § 12, т. 18, ЗЗО чл. 72):
        # the legislator rewrote the citing list with the new numbers in view
        now = _version_at(tgt_unit, as_of)
        by = _by_act(now)
        same = (
            [v for v in src_unit.versions if v.span.from_ == now.span.from_ and _by_act(v) == by]
            if by is not None and now is not None and broken == now.span.from_
            else []
        )
        # the citing unit's text before that act, wherever it then stood (its lineage)
        lin = same[0].lineage if same else None
        before = [
            v
            for u in units
            for v in u.versions
            if same and lin is not None and v.lineage == lin and _by_act(v) != by
            and v.span.from_ < same[0].span.from_ and v.status == "live"
        ]  # fmt: skip
        before.sort(key=lambda v: v.span.from_)
        # only when that act rewrote the citation's own words: a renumbering that leaves the
        # citing words as they were, while it amends other words of the unit, is a defect
        if (
            same
            and before
            and r.quote
            and _citation_rewritten(r.quote, before[-1].text or "", same[0].text or "")
        ):
            return "moved-together"
    if kind == "misdirected" and tgt_unit is not None:
        now = _version_at(tgt_unit, as_of)
        by = _by_act(now)
        if by is None or now is None or now.cause.type not in ("inserted", "enacted"):
            return None
        if not any(v.status in ("voided", "repealed") for v in tgt_unit.versions):
            return None  # a re-creation of a unit that was gone, not a new unit at its place
        again = any(
            _by_act(v) == by
            for u in units
            if u.path[:1] == r.src.path[:1] and u.slug != r.tgt.slug
            and not u.slug.startswith(r.tgt.slug + "/")
            for v in u.versions
        )  # fmt: skip
        return "recreated-together" if again else None
    return None


#: METHODOLOGY §3a: why each class of deliberate reference is not a defect (bg, en).
DELIBERATE_REASON: dict[str, tuple[str, str]] = {
    "named-repealed": (
        "Текстът сам нарича цитираната разпоредба отменена („по отменения …“): препраща към"
        " нея умишлено, за да уреди последиците от отмяната.",
        "The text itself calls the cited provision repealed („по отменения …“): it cites it on"
        " purpose, to settle what follows from the repeal.",
    ),
    "transitional-after-break": (
        "Преходна разпоредба, приета след като цитираната разпоредба е отменена или обявена"
        " за противоконституционна: написана е, за да уреди последиците от това.",
        "A transitional provision enacted after the cited provision was repealed or declared"
        " unconstitutional: it was written to settle what follows from that.",
    ),
    "repealed-together": (
        "Актът, който отменя цитираната разпоредба, изменя от същия ден цитиращия текст или"
        " го създава: законодателят е видял препратката и я е оставил.",
        "The act that repeals the cited provision amends the citing text from the same day,"
        " or wrote it: the legislator saw the reference and left it.",
    ),
    "recreated-together": (
        "Цитираната разпоредба е създадена отново под същия номер с акт, който изменя и"
        " цитиращия член: препратката сочи новия текст умишлено.",
        "The cited provision was created again under the same number by an act that also"
        " amends the citing article: the reference means the new text on purpose.",
    ),
    "moved-together": (
        "Актът, който е преместил на цитирания номер сегашния му текст, изменя от същия ден"
        " и цитиращия текст: законодателят е написал препратката с новите номера пред себе си.",
        "The act that moved the cited number's present text there amends the citing text from"
        " the same day: the legislator wrote the citation with the new numbers in view.",
    ),
    "predecessor-act": (
        "Цитиращите думи са по-стари от цитирания акт: те назовават акта със същото заглавие,"
        " действал тогава (предшественика му), който не е в корпуса.",
        "The citing words are older than the cited act: they name the act of that title then"
        " in force (its predecessor), which is not in the corpus.",
    ),
    "no-overlap": (
        "Цитиращият текст престава да действа, преди цитираната разпоредба да влезе в сила:"
        " думите никога не са я имали предвид.",
        "The citing text ceases before the cited provision enters into force: the words never"
        " meant it.",
    ),
    "moved-within-range": (
        "Цитираният текст е преномериран, но остава в обхвата на диапазона, който го"
        " цитира: диапазонът продължава да го обхваща.",
        "The cited text was renumbered but stays inside the range that cites it: the range"
        " still covers it.",
    ),
    "deferred-together": (
        "Цитираната разпоредба още не е влязла в сила, но е приета със същия брой на ДВ като"
        " цитиращия текст: законът нарочно я пуска по-късно.",
        "The cited provision is not yet in force, but came with the citing text in the same"
        " ДВ issue: the law puts it in force later on purpose.",
    ),
    "range-gap": (
        "Разпоредбата е вътре в диапазон, написан, когато тя вече не е действала: диапазонът"
        " я прескача умишлено, а другите му разпоредби действат.",
        "The provision lies inside a range written when it had already ceased: the range"
        " spans the gap on purpose, and its other members work.",
    ),
}


def build_findings(
    c: Consolidated,
    *,
    units: list[Unit],
    refs: list[Reference],
    origin: dict[str, VersionRec],
    summary: ActSummary,
    as_of: str,
    corpus: sem.Corpus | None = None,
    targets: dict[str, tuple[Consolidated, list[Unit]]] | None = None,
    deliberate: list[Deliberate] | None = None,
) -> list[Finding]:
    """Judge the act's references against ``corpus``: every act of the export (#112), or
    the act alone. A reference into another act of the corpus is judged like one into
    the act itself; its target is looked up in ``targets``, that act's own units.

    A defective reference the legislator made on purpose is no finding: it goes to
    ``deliberate``, with the rule that keeps it (METHODOLOGY §3a)."""
    kept: list[Deliberate] = deliberate if deliberate is not None else []
    if corpus is None:
        act = Act(summary=summary, timeline=[], units=units, references=refs, findings=[])
        corpus = lean.build_corpus([act])
    targets = targets or {c.slug: (c, units)}
    targets.setdefault(c.slug, (c, units))
    d = sem.day(as_of)
    by_slug = {u.slug: u for u in units}
    target_slugs = {a: {u.slug: u for u in us} for a, (_, us) in targets.items()}
    out: list[Finding] = []
    spent = spent_refs(units, refs, as_of)
    for r in refs:
        if r.tgt.act not in targets or not r.tgt.path:
            continue  # out of the corpus, or the act as a whole ("този закон")
        if r.id in spent:
            continue  # in a spent amending § (export.spent): kept, never judged
        tc, tunits = targets[r.tgt.act]
        prom = (tc.promulgated or tc.base.dv).date
        # "чл. 6а, ал. 1, т. 1 от Закона за данък върху добавената стойност" in ДОПК's ПЗР of
        # 2005: words enacted before the cited act was promulgated (ЗДДС, 2006) name the act
        # of that title then in force, its predecessor; out of the corpus
        predecessor = bool(r.tgt.act != c.slug and prom and _enacted(c, r, by_slug) < prom)
        sr = sem.Ref(
            r.id,
            lean.unit_key(r.src.act, r.src.path),
            lean.unit_key(r.tgt.act, r.tgt.path),
            r.kind,
            # before a seeded act's first record the citation is unknown, not a defect
            sem.checkable(
                corpus,
                r.tgt.act,
                kernel_span(r),
                lean.unit_key(r.tgt.act, r.tgt.path),
            ),
            r.intended,
        )
        verdict = sem.check(corpus, sr, d)
        if not isinstance(verdict, tuple):
            continue
        kind = lean.LEAN_TO_KIND[verdict[1]]
        lexi = LEXIFINA_KIND[kind]
        if r.kind == "delegation":
            kind = "orphan-delegation"
        fb = sem.first_break(corpus, sr)
        broken = None if fb is None else (sem.EPOCH + dt.timedelta(days=fb)).isoformat()
        src_rec = origin[r.id]
        tgt_unit = target_slugs[r.tgt.act].get(r.tgt.slug)
        if predecessor:
            kept.append(_deliberate(r, kind, "predecessor-act", broken))
            continue
        if kind == "pending" and _never_meets(r, tgt_unit):
            kept.append(_deliberate(r, kind, "no-overlap", broken))
            continue
        if kind == "repealed" and _references_struck_too(tc, r.tgt.slug):
            kept.append(_deliberate(r, kind, "repealed-together", broken))
            continue
        if kind == "misdirected" and _moved_within_range(r, tunits, as_of):
            kept.append(_deliberate(r, kind, "moved-within-range", broken))
            continue
        if kind == "pending" and _deferred_together(
            r, by_slug.get(r.src.slug), tgt_unit,
            target_slugs[r.tgt.act].get(r.tgt.slug.split("/")[0]),
        ):  # fmt: skip
            kept.append(_deliberate(r, kind, "deferred-together", broken))
            continue
        tgt_v = _version_at(tgt_unit, broken) if broken else None
        if (
            kind in ("repealed", "ks-voided")
            and tgt_v is not None
            and tgt_v.status == "pending"
            and (cut_v := _version_at(tgt_unit, as_of)) is not None
            and cut_v.status in ("repealed", "voided")
        ):
            # first broken while the cited unit was not yet in force (ЗЗО ПЗР § 19м, of 14.12.2010,
            # cites чл. 55б, in force from 1.01.2011): the repeal that ends it is the cause
            # (ДВ бр. 60/2012, § 9), not the act that created it (AI review round 4)
            tgt_v = cut_v
        if kind == "absent" and tgt_v is None and broken:
            # gone with its parent's old text: the rewrite that left it out is the cause
            gone = _rewritten_with(target_slugs[r.tgt.act], r.tgt.slug, tgt_unit, broken)
            tgt_v, gone_with = gone if gone else (None, None)
        else:
            gone_with = None
        src_unit = by_slug.get(r.src.slug)
        rule = _kept_on_purpose(
            kind, r, broken=broken, as_of=as_of, tgt_unit=tgt_unit, tgt_v=tgt_v,
            src_unit=src_unit, units=units, enacted=_words_enacted(c, r, src_unit),
            cut=_break_issue(target_slugs[r.tgt.act], r.tgt.slug, broken),
        )  # fmt: skip
        if (
            rule is None
            and kind == "misdirected"
            and tgt_unit is not None
            and re.search(r"\d[а-я]?\s*[–-]\s*\d", r.quote or "")
            and (said := text_enacted(c, r, src_unit, as_of)) is not None
            and (was := _version_at(tgt_unit, said)) is not None
            and was.status == "repealed"
        ):
            # "по чл. 56 - 78" (ЗРА чл. 89, ДВ бр. 94/2005, § 110), the law whose § 99
            # repealed чл. 78: the range was written across a unit already gone; the new чл.
            # 78 of бр. 55/2018 is no unit the range meant (AI review round 5)
            rule = "range-gap"
        if rule is not None:
            kept.append(_deliberate(r, kind, rule, broken))
            continue
        facts: list[str | None] = [src_rec.node.consolidation]
        if src_unit is not None:  # every version of the citing text up to asOf
            facts += [
                v.consolidation
                for v in src_unit.versions
                if v.span.from_ <= as_of and (v.span.to is None or v.span.to > r.live.from_)
            ]
        if tgt_unit is not None:
            facts += [
                v.consolidation or "verbatim" for v in tgt_unit.versions if v.span.from_ <= as_of
            ]
        elif kind == "dangling":
            # "never existed" rests on the whole history of the enclosing unit
            facts += [
                v.consolidation for u in tunits if u.path[:1] == r.tgt.path[:1] for v in u.versions
            ]
        if tgt_unit is None and _lead_in_without_list(target_slugs[r.tgt.act], r.tgt.slug, as_of):
            # "… предшестващи датата на издаване на свидетелството:" and no points after it
            # (ЗППК чл. 51, ДВ бр. 27/2016, § 21: the list is a picture in ДВ's HTML): the
            # cited point may well be in the list the text does not hold
            facts.append("partial")
        if (
            kind == "dangling"
            and tc.seed is not None
            and (said := _words_enacted(c, r, src_unit)) is not None
            and said < tc.history.base_in_force
        ):
            # ЗНСО чл. 48, ал. 3 (2015) → ЗДСл чл. 29, ал. 3, rebuilt from a seed of 2020 (ДВ
            # бр. 7/2018 made чл. 29 one paragraph): the cited unit may have stood when the
            # words were written, before the earliest text we hold (AI review, sample 7)
            facts.append("before-seed")
        if kind == "dangling" and _lost_dash(r, target_slugs[r.tgt.act]):
            facts.append("lost-dash")
        if kind == "dangling" and _ambiguous_para(r, target_slugs[r.tgt.act]):
            facts.append("ambiguous-para")
        if (unknown_base(tc) or unknown_base(c)) and "partial" in facts:
            # an act whose earliest text is not available: a partial fact may be a unit
            # whose words we do not hold (#138); the finding is a signal at most
            facts.append("unknown")
        out.append(
            _finding(
                c,
                tc=tc,
                tunits=tunits,
                r=r,
                kind=kind,
                as_of=as_of,
                broken=broken,
                tgt_v=tgt_v,
                src_rec=src_rec,
                units=units,
                facts=facts,
                gone_with=gone_with,
            ).model_copy(
                update={
                    "lexifinaKind": lexi,
                    "timing": timing(c, tc, r, src_unit, broken=broken, as_of=as_of),
                }
            )
        )
    return _range_members_as_signals(out, refs, kept)


#: Lexifina's reference fault kinds (STANDARDS §2), from the kernel's defect kind.
LEXIFINA_KIND: dict[str, LexifinaKind] = {
    "dangling": "danglingRef",
    "absent": "danglingRef",
    "repealed": "refToInactive",
    "ks-voided": "refToInactive",
    "act-repealed": "refToInactive",
    "pending": "refToInactive",
    "misdirected": "wrongReference",
    "ambiguous": "wrongReference",
}


def _deliberate(r: Reference, kind: str, rule: DeliberateRule, broken: str | None) -> Deliberate:
    bg, en = DELIBERATE_REASON[rule]
    return Deliberate.model_validate({
        "reference": r.id, "src": r.src, "tgt": r.tgt, "quote": r.quote, "kind": kind,
        "rule": rule, "brokenSince": broken, "reason": Explanation(bg=bg, en=en),
    })  # fmt: skip


#: A seed's note on a change of the unit's own text: "Нов – ДВ, бр. 60 от 2011 г.", "Изм. и
#: доп. – ДВ, бр. 100 от 2015 г., в сила от 1.01.2016 г."
_TEXT_NOTE_RE = re.compile(r"^\(?\s*(?:Нов|Нова|Ново|Нови|Изм|Доп)", re.IGNORECASE)
_NEW_RE = re.compile(r"^\(?\s*(?:Нов|Нова|Ново|Нови)\b", re.IGNORECASE)


def _note_day(seed: SeedDoc, note: Any) -> str | None:
    """The day a seed's note puts its last change in force: its own "в сила от", else the
    date of its ДВ issue. None for a note whose last change repeals or voids."""
    if getattr(note, "repealed", False) or getattr(note, "voided", False):
        return None
    if getattr(note, "in_force", None):
        return str(note.in_force)
    issue = getattr(note, "issue", None)
    return seed.date_of(*issue) if issue else None


def text_enacted(c: Consolidated, r: Reference, src_unit: Unit | None, as_of: str) -> str | None:
    """When the citing words were enacted: the start of the citing unit's current text.
    For a text the seed gives, the latest "Нов/Изм./Доп. – ДВ, бр. …" note on the unit (or
    a "Нов" note on a unit that holds it); with none, the act's promulgation. None: unknown."""
    v = _version_at(src_unit, as_of)
    if v is None:
        return None
    if v.cause.type != "seed" or c.seed is None:
        # ЗЗНСРПЖ чл. 39, reworded by ДВ бр. 24/2026 (sample 7): the citation's words, „по
        # чл. 35, ал. 2, чл. 38, ал. 4 и 6“, stood in it since 1996; they were enacted with
        # the earliest version of an unbroken run that holds them
        assert src_unit is not None
        vs = src_unit.versions
        k = vs.index(v)
        quote = _fold_ws(r.quote or "")
        # a whole restatement of the unit or one that holds it („Алинея 2 се изменя така:
        # …“) enacts its words anew; a change of other words in it („думите … се
        # заменят“, „добавя се …“) does not (coordinator, 17.12.2026)
        while (
            quote
            and k > 0
            and vs[k - 1].status == "live"
            and vs[k - 1].span.to == vs[k].span.from_
            and quote in _fold_ws(vs[k - 1].text or "")
            and quote in _fold_ws(vs[k].text or "")
            and not _restated(c, r.src.slug, vs[k].span.from_)
        ):
            k -= 1
        if (
            r.carriedFrom is not None
            and vs[k].cause.type == "renumbered"
            and vs[k].span.from_ <= r.live.from_
        ):
            # moved here with its words by a renumbering (ЗТРРЮЛНЦ чл. 15, ал. 5): they stood
            # under the old number from then
            return r.carriedFrom
        return vs[k].span.from_
    ups = range(1, r.src.slug.count("/") + 1)
    holders = {r.src.slug.rsplit("/", k)[0] for k in ups}
    got: list[str] = []
    for u in c.base_act.units:
        if u.slug != r.src.slug and u.slug not in holders:
            continue
        pattern = _TEXT_NOTE_RE if u.slug == r.src.slug else _NEW_RE
        for n in c.seed.notes.get(u.line, []):
            if pattern.match(getattr(n, "raw", str(n))) and (d := _note_day(c.seed, n)):
                got.append(d)
    if got:
        return max(got)
    return c.promulgated.date if c.promulgated is not None else None


def _restated(c: Consolidated, slug: str, day: str) -> bool:
    """A step in force on ``day`` gave ``slug``, or a unit that holds it, a whole new text."""
    for g, st in c.history.steps:
        if (
            st.ok
            and st.op.kind == "replace"
            and g.in_force == day
            and any(slug == t or slug.startswith(t + "/") for t in st.touched)
        ):
            return True
    return False


def timing(
    c: Consolidated,
    tc: Consolidated,
    r: Reference,
    src_unit: Unit | None,
    *,
    broken: str | None,
    as_of: str,
) -> Timing:
    """The VLRS timing case of a finding (METHODOLOGY §2a): whether the target broke after
    the citing words were enacted, on or before that day (born broken), or before the
    cited act's history starts (a seeded act whose seed already shows it gone)."""
    enacted = text_enacted(c, r, src_unit, as_of)
    if broken is None or enacted is None:
        return Timing(case="undetermined", enacted=enacted)
    if tc.seed is not None and broken <= tc.history.base_in_force and enacted < broken:
        return Timing(case="before-coverage", enacted=enacted)
    case: TimingCase = "ended-after-source" if broken > enacted else "born-broken"
    return Timing(case=case, enacted=enacted)


def _never_meets(r: Reference, unit: Unit | None) -> bool:
    """A citation that ends before the cited unit ever enters into force: "чл. 177 – 178"
    in КСО чл. 193, ал. 11 (repealed from 1.01.2027) and чл. 193а, ал. 7 (rewritten that
    day) holds чл. 177б and 177в, created by ДВ бр. 27/2026 in force from 1.01.2027. Those
    words never meant them: no finding."""
    if r.live.to is None or unit is None:
        return False
    starts = [v.span.from_ for v in unit.versions if v.status == "live"]
    return bool(starts) and r.live.to <= min(starts)


def _lead_in_without_list(units: dict[str, Unit], slug: str, as_of: str) -> bool:
    """Whether the nearest unit above a missing ``slug`` that exists is a lead-in whose list
    the rebuilt text lacks: a live version up to ``as_of`` ends in ":" and no unit was ever
    under it. The list was in ДВ (in a picture or a table the HTML has no text for)."""
    parts = slug.split("/")
    for k in range(len(parts) - 1, 0, -1):
        up_slug = "/".join(parts[:k])
        up = units.get(up_slug)
        if up is None:
            continue
        if any(s.startswith(up_slug + "/") for s in units):
            return False
        return any(
            (v.text or "").rstrip().endswith(":")
            for v in up.versions
            if v.status == "live" and v.span.from_ <= as_of
        )
    return False


def _rewritten_with(
    units: dict[str, Unit], slug: str, unit: Unit | None, broken: str
) -> tuple[Version, Unit] | None:
    """The rewrite that left a unit out: its last version ends on ``broken``, the day a
    new text of an enclosing unit starts ("Алинея 1 се изменя така: …", СК чл. 82, ДВ бр.
    106/2023, § 6). That version of the enclosing unit, and the unit."""
    if unit is None or not any(v.span.to == broken for v in unit.versions):
        return None
    parts = slug.split("/")
    for k in range(len(parts) - 1, 0, -1):
        up = units.get("/".join(parts[:k]))
        v = _version_at(up, broken)
        if (
            up is not None
            and v is not None
            and v.span.from_ == broken
            and v.status == "live"
            and v.cause.type in ("amended", "inserted", "renumbered")
        ):
            return v, up
    return None


#: METHODOLOGY §4: a defect in one member of a range whose other members still work.
_RANGE_BG = (
    " Препратката е част от диапазон („{quote}“), чиито други разпоредби действат: читателят"
    " може да я следва, затова е сигнал, а не неработеща препратка."
)
_RANGE_EN = (
    " The reference is one member of a range („{quote}“) whose other members still work: a"
    " reader can follow it, so this is a signal, not a dead reference."
)


_SpanKey = tuple[str, int | None, int | None]
_DESIGNATOR_RE = re.compile(r"(?i)(чл\.|член|ал\.|алине|т\.|точк|букв|б\.|§|параграф)")


def _range_interior(quote: str) -> set[tuple[str, int, int, int]]:
    """The units strictly inside the ranges of a citation, by their last segment."""
    m = _DESIGNATOR_RE.search(quote)
    cm = parse_citation(quote, m.start()) if m else None
    out: set[tuple[str, int, int, int]] = set()
    for t in cm.targets if cm else ():
        if t.is_range:
            for p in t.expand()[1:-1]:
                out.add((p[-1].t, p[-1].n, p[-1].s, p[-1].sup))
    return out


def _between_ends(last: Segment, quote: str) -> bool:
    """Strictly between the ends of a range whose members the text does not list: "по чл.
    163 – 167а" (КТ чл. 167б, ал. 6) holds чл. 165, which ``expand`` leaves out (#33)."""
    m = _DESIGNATOR_RE.search(quote)
    cm = parse_citation(quote, m.start()) if m else None
    for t in cm.targets if cm else ():
        if t.end is None:
            continue
        a, b = t.start[-1], t.end[-1]
        if a.t == b.t == last.t and (a.n, a.s, a.sup) < (last.n, last.s, last.sup) < (
            b.n,
            b.s,
            b.sup,
        ):
            return True
    return False


def _range_members_as_signals(
    findings: list[Finding], refs: list[Reference], kept: list[Deliberate] | None = None
) -> list[Finding]:
    """A range („чл. 164, ал. 1 – 7“) expands to one reference per member, all with the same
    span of the citing text. A defect in a member strictly inside the range (ал. 2–6 here)
    whose range still has a working member is a signal: the text never names that unit, and
    the range still leads somewhere. Endpoints and enumerated units („чл. 78 и 78а“) are named
    explicitly and keep their tier."""
    span: dict[str, _SpanKey] = {r.id: (r.src.slug, r.start, r.end) for r in refs}
    members: dict[_SpanKey, list[str]] = {}
    for r in refs:
        members.setdefault(span[r.id], []).append(r.id)
    bad = {f.reference for f in findings}
    out: list[Finding] = []
    for found in findings:
        f = found
        key = span.get(f.reference)
        group = members.get(key, []) if key is not None and key[1] is not None else []
        q = next(r.quote for r in refs if r.id == f.reference)
        last = f.tgt.path[-1] if f.tgt.path else None
        inside = last is not None and (
            (last.t, last.n, last.s, last.sup) in _range_interior(q) or _between_ends(last, q)
        )
        working = len(group) > 1 and any(m not in bad for m in group)
        if (
            inside
            and working
            and kept is not None
            and f.timing is not None
            and f.timing.case == "born-broken"
        ):
            # "т. 1 – 8" written (ДВ бр. 8/2016, ЗРБ чл. 10, ал. 5) across a т. 2 repealed in
            # 2006: the gap was there when the legislator wrote the range around it
            r = next(r for r in refs if r.id == f.reference)
            since = f.brokenSince.date if f.brokenSince is not None else None
            kept.append(_deliberate(r, f.kind, "range-gap", since))
            continue
        if inside and working and f.tier != "signal":
            f = found.model_copy(
                update={
                    "tier": "signal",
                    "range": f"{key[0]}@{key[1]}-{key[2]}" if key is not None else None,
                    "explanation": Explanation(
                        bg=f.explanation.bg + _RANGE_BG.format(quote=q),
                        en=f.explanation.en + _RANGE_EN.format(quote=q),
                    ),
                }
            )
        out.append(f)
    return out


def _finding(
    c: Consolidated,
    *,
    tc: Consolidated | None = None,
    tunits: list[Unit] | None = None,
    r: Reference,
    kind: str,
    as_of: str,
    broken: str | None,
    tgt_v: Version | None,
    src_rec: VersionRec,
    units: list[Unit],
    facts: list[str | None],
    gone_with: Unit | None = None,
) -> Finding:
    # facts about the target come from the cited act (itself, or another act, #112)
    tc = tc or c
    units = tunits if tunits is not None else units
    srcs = tc.history.sources
    cause_src = None
    if tgt_v is not None:
        # the material that made the change: two laws of one ДВ issue amend the act (ДВ бр.
        # 25/2022: Закон за покритите облигации, § 13, and the ЗИД на ЗПФИ; AI review round 2)
        rec = next((x for x in tc.history.versions.get(r.tgt.slug) or []
                    if x.start == tgt_v.span.from_), None)  # fmt: skip
        ch = rec.node.change if rec is not None else None
        if (
            ch is not None
            and ch.source in srcs
            and tgt_v.cause.dv is not None
            and (srcs[ch.source].dv.number, srcs[ch.source].dv.year)
            == (tgt_v.cause.dv.number, tgt_v.cause.dv.year)
        ):
            cause_src = srcs[ch.source]
    if cause_src is None and tgt_v is not None and tgt_v.cause.dv is not None:
        cause_src = next(
            (
                s
                for s in srcs.values()
                if s.dv.number == tgt_v.cause.dv.number and s.dv.year == tgt_v.cause.dv.year
            ),
            None,
        )
    src_l, tgt_l = r.src.label, r.tgt.label
    src_e, tgt_e = en_label(tuple(r.src.path), c.short), en_label(tuple(r.tgt.path), tc.short)
    bg = en = ""
    if kind == "dangling":
        bg = (
            f"{src_l} препраща към {tgt_l}, но такава разпоредба няма в нито една "
            f"редакция на закона, възстановена от Държавен вестник."
        )
        en = (
            f"{src_e} cites {tgt_e}, but no such provision exists in any version of the act "
            f"rebuilt from the State Gazette."
        )
    elif kind == "absent":
        now = _where_now(units, r.intended, as_of)
        bg = f"{src_l} препраща към {tgt_l}, която към {_fmt_date(as_of)} не съществува."
        en = f"{src_e} cites {tgt_e}, which does not exist on {as_of}."
        if broken and cause_src:
            b, e = _dv(cause_src)
            if gone_with is not None and tgt_v is not None and tgt_v.cause.type == "renumbered":
                # ЗФ чл. 34б, ал. 8 (ДВ бр. 21/2024 created ал. 6 and 7; ал. 8 became ал. 10):
                # another алинея took the number, no new text (AI review, sample 7)
                bg += (
                    f" Не е отменена изрично: отпаднала е от {_fmt_date(broken)}, когато с {b}"
                    f" номерът {gone_with.label} е даден на друг, преномериран текст, в който"
                    " я няма."
                )
                en += (
                    f" It was not repealed as such: it ceased on {broken}, when {e} gave the"
                    f" number {en_label(tuple(gone_with.path), tc.short)} to another,"
                    " renumbered text without it."
                )
            elif gone_with is not None:
                bg += (
                    f" Не е отменена изрично: отпаднала е от {_fmt_date(broken)}, когато {b}"
                    f" дава нов текст на {gone_with.label}, в който я няма."
                )
                en += (
                    f" It was not repealed as such: it ceased on {broken}, when {e} gave"
                    f" {en_label(tuple(gone_with.path), tc.short)} a new text without it."
                )
            else:
                bg += f" Отпаднала е от {_fmt_date(broken)} с {b}."
                en += f" It ceased on {broken} through {e}."
        if now is not None and now.slug != r.tgt.slug:
            bg += f" Текстът, към който препратката е сочела, сега е {now.label}."
            en += (
                f" The text it originally pointed to is now {en_label(tuple(now.path), tc.short)}."
            )
    elif kind == "repealed":
        bg = f"{src_l} препраща към {tgt_l}, която е отменена"
        en = f"{src_e} cites {tgt_e}, which has been repealed"
        if cause_src:
            b, e = _dv(cause_src)
            bg += f" с {b}"
            en += f" by {e}"
        elif tgt_v is not None and tgt_v.cause.dv is not None:
            d = tgt_v.cause.dv
            bg += f" с ДВ, бр. {d.number} от {d.year} г. (по бележка в seed текста)"
            en += f" by State Gazette No. {d.number}/{d.year} (per a note in the seed text)"
        bg += ". Препратката не води до действаща разпоредба."
        en += ". The reference leads to no provision in force."
    elif kind == "ks-voided":
        bg = f"{src_l} препраща към {tgt_l}, която е обявена за противоконституционна"
        en = f"{src_e} cites {tgt_e}, which has been declared unconstitutional"
        if cause_src:
            b, e = _dv(cause_src)
            bg += f" ({cause_src.title}, {b})"
            en += f" ({cause_src.title}, {e})"
        bg += " и не се прилага."
        en += " and does not apply."
    elif kind == "pending":
        bg = f"{src_l} препраща към {tgt_l}, която е обнародвана, но още не е влязла в сила."
        en = f"{src_e} cites {tgt_e}, which is promulgated but not yet in force."
    elif kind == "misdirected":
        now = _where_now(units, r.intended, as_of)
        bg = f"{src_l} препраща към {tgt_l}. Когато препратката е приета, там е стоял друг текст"
        en = f"{src_e} cites {tgt_e}. When the reference was enacted, a different text stood there"
        if now is not None:
            bg += f"; след преномериране той е {now.label}"
            en += f"; after renumbering it is now {en_label(tuple(now.path), tc.short)}"
        if broken and cause_src:
            b, e = _dv(cause_src)
            bg += f" (от {_fmt_date(broken)}, {b})"
            en += f" (since {broken}, {e})"
        bg += ". Препратката вероятно трябва да бъде актуализирана."
        en += ". The reference probably needs updating."
    elif kind == "ambiguous":
        pair = _clash_pair(units, r.tgt.slug, as_of)
        bg = f"{src_l} препраща към {tgt_l}, но в сила са две разпоредби с този номер"
        en = f"{src_e} cites {tgt_e}, but two provisions in force hold that number"
        if pair is not None:
            parts_bg, parts_en = [], []
            for v in pair:
                s = _creator(tc, v)
                b, e = _dv(s) if s is not None else ("обнародвания текст", "the promulgated text")
                t = (v.text or "")[:90]
                parts_bg.append(f"създадената с {b} („{t}…“)")
                parts_en.append(f"the one created by {e} (“{t}…”)")
            bg += ": " + " и ".join(parts_bg)
            en += ": " + " and ".join(parts_en)
        bg += (
            ". Два закона са дали номера на свои разпоредби (колизия в номерацията в ДВ);"
            " препратката не казва коя от двете има предвид."
        )
        en += (
            ". Two laws gave the number to provisions of their own (a numbering clash in ДВ);"
            " the reference does not say which one it means."
        )
    else:
        bg = f"{src_l} → {tgt_l}: {KIND_BG.get(kind, kind)}."
        en = f"{src_e} → {tgt_e}: {kind}."
    # the cited act's seed first: "never existed" and the cited text rest on it
    sc = tc if tc.seed is not None else (c if c.seed is not None else None)
    if sc is not None:
        # Every fact of a seeded act rests on the seed: the citing or cited text, or, for
        # "never existed", the completeness of the seed's history (METHODOLOGY §4).
        when = _fmt_date(sc.history.base_in_force)
        bg += (
            f" Текстът към {when} е взет от официален консолидиран текст ({sc.base.short[5:]},"
            " seed), не от ДВ; измененията след това са приложени от ДВ."
        )
        en += (
            f" The text as of {sc.history.base_in_force} comes from an official consolidated"
            f" text ({sc.base.short[5:]}, seed), not from ДВ; later amendments were applied"
            " from ДВ."
        )
    if sc is not None and "before-seed" in facts:
        bg += (
            f" Цитиращият текст е по-стар от {when}, най-ранния текст на {tc.short}, с който"
            " разполагаме: цитираната разпоредба може да е съществувала тогава. Проблемът е"
            " за проверка."
        )
        en += (
            f" The citing text is older than {sc.history.base_in_force}, the earliest text of"
            f" {tc.short} we hold: the cited provision may have existed then, so this is a"
            " signal."
        )
    if "ambiguous-para" in facts:
        bg += (
            " Точката е цитирана без алинея, а в члена повече от една алинея има такава"
            " точка: не е ясно коя е имана предвид (нееднозначна алинея). Проблемът е за"
            " проверка."
        )
        en += (
            " The point is cited without its алинея, and more than one алинея of the article"
            " has such a point: which one is meant is not clear (ambiguous алинея), so this is"
            " a signal."
        )
    if "lost-dash" in facts:
        bg += (
            " Вероятно номерът е диапазон с изгубено тире (като „т. 13“ вместо „т. 1 – 3“):"
            " разпоредбата няма толкова точки, а списъкът продължава с по-големи номера."
            " Проблемът е за проверка."
        )
        en += (
            " Probably a range with its dash lost (as „т. 13“ for „т. 1 – 3“): the provision has"
            " fewer points and the list goes on with higher numbers, so this is a signal."
        )
    uc = tc if unknown_base(tc) else c if unknown_base(c) else None
    if uc is not None and "unknown" in facts:
        frm = uc.base.dv
        bg += (
            f" Текстът на {uc.short} преди ДВ, бр. {frm.number} от {frm.year} г., не е"
            " публикуван онлайн, затова разпоредбите, които оттогава не са изменяни изцяло,"
            " са възстановени отчасти. Проблемът е за проверка."
        )
        en += (
            f" The text of {uc.short} before ДВ бр. {frm.number}/{frm.year} is not online;"
            " provisions not rewritten whole since then are rebuilt only in part, so this"
            " is a signal."
        )
    if "partial" in facts:
        bg += " Част от фактите са непълни: стъпка от консолидацията не е приложена."
        en += _PARTIAL_EN
    elif "derived" in facts and sc is None:
        bg += " Фактите са получени чрез прилагане на измененията от ДВ."
        en += " The facts were derived by applying the ДВ amendments."
    elif sc is None:
        bg += " Фактите са прочетени дословно от ДВ."
        en += " The facts were read verbatim from ДВ."
    bg += " " + _UNREVIEWED_BG
    en += " " + _UNREVIEWED_EN

    anchors = [
        Anchor(
            source="derived" if src_rec.source.seed else "dv",
            url=src_rec.source.url,
            sha256=src_rec.source.sha256,
            quote=r.quote,
            fact=f"{src_l} препраща към {tgt_l}",
        )
    ]
    if kind == "ambiguous":
        # both units under the number, each with the ДВ step that created it
        for v in _clash_pair(units, r.tgt.slug, as_of) or ():
            s = _creator(tc, v) or tc.base
            anchors.append(
                Anchor(
                    source="derived" if s.seed else "dv",
                    url=s.url,
                    sha256=s.sha256,
                    quote=_raw_for(tc, s, r.tgt.slug),
                    fact=f"{tgt_l}: създадена с {_dv(s)[0]}, в сила от {v.span.from_}: "
                    f"„{(v.text or '')[:120]}“",
                )
            )
    elif (
        cause_src is not None and tgt_v is not None and tgt_v.cause.type not in ("enacted", "seed")
    ):
        raw = _raw_for(tc, cause_src, r.tgt.slug)
        anchors.append(
            Anchor(
                source="derived" if cause_src.seed else "dv",
                url=cause_src.url,
                sha256=cause_src.sha256,
                quote=raw,
                fact=(
                    f"{tgt_l}: отпада с новия текст на {gone_with.label}, {_dv(cause_src)[0]}"
                    if gone_with is not None
                    else f"{tgt_l}: {tgt_v.cause.type}, {_dv(cause_src)[0]}"
                ),
            )
        )
    elif kind == "dangling":
        anchors.append(
            Anchor(
                source="derived" if tc.base.seed else "dv",
                url=tc.base.url,
                sha256=tc.base.sha256,
                fact=f"{tgt_l} не е създадена нито в обнародвания текст, нито с изменение",
            )
        )
    cause = tgt_v.cause if tgt_v is not None else None
    return Finding(
        id=r.id,
        act=c.slug,
        reference=r.id,
        src=r.src,
        tgt=r.tgt,
        kind=kind,
        tier=tier(c, facts),
        asOf=as_of,
        brokenSince=BrokenSince(date=broken, cause=cause) if broken else None,
        anchors=anchors,
        explanation=Explanation(bg=bg, en=en),
    )


def _raw_for(c: Consolidated, src: Source, slug: str) -> str | None:
    for g, s in c.history.steps:
        # a unit kept aside in a numbering clash is named in the step's warnings
        if g.source.id == src.id and (
            slug in s.touched or any(w.startswith(f"numbering clash: {slug} ") for w in s.warnings)
        ):
            return s.op.raw[:400]
    return None


def _clash_pair(units: list[Unit], slug: str, as_of: str) -> list[Version] | None:
    """The two versions in force under ``slug`` on ``as_of`` in a numbering clash: the
    unit's own and the parallel one (``Unit.parallel``)."""
    u = next((x for x in units if x.slug == slug), None)
    if u is None or not u.parallel:
        return None

    def at(vs: list[Version]) -> Version | None:
        return next(
            (v for v in vs if v.span.from_ <= as_of and (v.span.to is None or as_of < v.span.to)
             and v.status == "live"),
            None,
        )  # fmt: skip

    a, b = at(u.versions), at(u.parallel)
    if a is None or b is None:
        return None

    def origin(vs: list[Version], v: Version) -> Version:
        # the first version of that lineage: the unit as created, with its creating step
        return next((x for x in vs if x.lineage == v.lineage), v)

    return [origin(u.versions, a), origin(u.parallel, b)]


def _creator(c: Consolidated, v: Version) -> Source | None:
    """The source whose step created (or last placed) a version's unit; the promulgated
    text for a unit of the base."""
    if v.cause.by is not None and v.cause.by.act in c.history.sources:
        return c.history.sources[v.cause.by.act]
    return c.base if v.cause.type in ("enacted", "seed") else None


# --------------------------------------------------------------------------- assemble


def health(refs_live: int, findings: list[Finding]) -> Health:
    counts = {"proven": 0, "probable": 0, "signal": 0}
    loss = 0.0
    for f in findings:
        counts[f.tier] += 1
        loss += WEIGHT.get(f.kind, 1.0) * TIER_WEIGHT[f.tier]
    score = 100.0 if refs_live == 0 else max(0.0, 100.0 * (1 - loss / refs_live))
    return Health(score=round(score, 1), references=refs_live, findings=FindingCounts(**counts))


def _live_at(r: Reference, as_of: str) -> bool:
    return r.live.from_ <= as_of and (r.live.to is None or as_of < r.live.to)


def timeline(c: Consolidated) -> list[TimelineEntry]:
    out = [TimelineEntry(dv=c.promulgated or c.base.dv, change="Обнародван")]
    if c.seed is not None:
        out.append(
            TimelineEntry(
                dv=c.base.dv,
                change=f"Начален текст (seed): {c.base.title}. Не е прочетен от ДВ; "
                "проблемите са най-много „Вероятно“.",
            )
        )
    seen: dict[str, list[str]] = {}
    fails: dict[str, int] = {}
    for g, s in c.history.steps:
        seen.setdefault(g.source.id, [])
        seen[g.source.id] += [t for t in s.touched if t not in seen[g.source.id]]
        fails[g.source.id] = fails.get(g.source.id, 0) + (0 if s.ok else 1)
    for sid in sorted(seen, key=lambda k: c.history.sources[k].dv.date):
        src = c.history.sources[sid]
        n_ok = sum(1 for g, s in c.history.steps if g.source.id == sid and s.ok)
        change = f"Изменен с {src.short}: {n_ok} приложени промени"
        if fails[sid]:
            change += f", {fails[sid]} неприложени (частична консолидация)"
        out.append(TimelineEntry(dv=src.dv, change=change, units=seen[sid]))
    return out


def tier(c: Consolidated, facts: list[str | None]) -> Literal["proven", "probable", "signal"]:
    """METHODOLOGY §4. Nothing is ``proven`` here: only two lawyers' confirmations make a
    finding so, later in the export (:mod:`murtvi.export.lawyerreview`); a
    seeded act, or a partial fact, can never be (its facts are not all read from ДВ). A
    finding that rests on a unit of an act whose earliest text is not available, partly
    rebuilt, is a signal (``unknown``, #138)."""
    del c  # until review data exists, every other kernel-checked finding is probable
    signal = {"unknown", "before-seed", "lost-dash", "ambiguous-para"}
    return "signal" if signal & set(facts) else "probable"


def unknown_base(c: Consolidated) -> bool:
    """The act starts from its first amendment we hold; its earliest text is not available."""
    return c.recipe is not None and "unknown" in (c.recipe.base or {})


@dataclass
class Prepared:
    """An act's units and references, before its findings (#112: judged on the corpus)."""

    c: Consolidated
    units: list[Unit]
    refs: list[Reference]
    origin: dict[str, VersionRec]
    summary: ActSummary
    #: per reference to another act's unit: the day its words were enacted
    #: (:func:`build_references`, :func:`intend_cross_act`)
    since: dict[str, str] = field(default_factory=dict)

    def act(self) -> Act:
        return Act(summary=self.summary, timeline=[], units=self.units,
                   references=self.refs, findings=[])  # fmt: skip


_DEFERS_RE = re.compile(r"\bвлиза(?:т)?\s+в\s+сила\s+от\b")


def _from_deferral(
    c: Consolidated, refs: list[Reference], origin: dict[str, VersionRec]
) -> list[Reference]:
    """ "7. член 232, който влиза в сила от 1 септември 2016 г." (ЗОП, ПЗР § 29): the clause
    that puts a unit of the base in force later cites it as not yet in force. Until that
    day the citation is the deferral itself, not a citation of a pending unit."""
    later = c.history.base_later
    if not later:
        return refs
    out: list[Reference] = []
    for r in refs:
        day = next((d for x, d in later.items()
                    if r.tgt.act == c.slug and (r.tgt.slug == x or r.tgt.slug.startswith(x + "/"))),
                   None)  # fmt: skip
        rec = origin.get(r.id)
        if (
            day is not None
            and r.live.from_ < day
            and rec is not None
            and _DEFERS_RE.search(rec.node.text or "")
        ):
            if r.live.to is not None and r.live.to <= day:
                continue
            out.append(r.model_copy(update={"live": r.live.model_copy(update={"from_": day})}))
            continue
        out.append(r)
    return out


def prepare_act(
    c: Consolidated, registry: Registry, as_of: str, law: list[Unit] | None = None
) -> Prepared:
    units = build_units(c)
    since: dict[str, str] = {}
    refs, origin = build_references(c, units, registry, law, since)
    refs = _from_deferral(c, refs, origin)
    last = max((s.dv for s in c.history.sources.values()), key=lambda d: d.date)
    status = "in-force" if c.history.base_in_force <= as_of else "pending"
    summary = ActSummary(
        slug=c.slug,
        kind=c.kind,
        title=c.title,
        short=c.short,
        promulgated=c.promulgated or c.base.dv,
        lastAmended=last,
        status=status,
        consolidation="partial" if c.failed else "complete",
        health=health(0, []),
    )
    if c.slug in registry and registry.get(c.slug).curation == "automatic":
        summary.curation = "automatic"
        if unknown_base(c):
            # a law promulgated before ДВ is online (1989), built from its later amendments
            # alone: shown, never judged. Its own citations are not read, and nothing that
            # cites it is checked (semantics.checkable): no verdict rests on words we lack
            summary.partial = True
            refs, origin = [], {}
    return Prepared(c, units, refs, origin, summary, since)


def carry_renumbered(units: list[Unit], refs: list[Reference]) -> list[Reference]:
    """„Когато заявлението не се подава от заявител по ал. 1, т. 1 и 2 …“ (ЗТРРЮЛНЦ чл. 15,
    ал. 4 of 2008, made ал. 5 by ДВ бр. 67/2025 from 1.01.2026): ДВ бр. 34/2011 put a new т. 2
    in ал. 1 from 1.01.2012, so the citation was misdirected since 2012. References are kept
    per citing number, and the one at ал. 5 starts in 2026; a citation whose unit a
    renumbering moved with the same words to the same cited unit, meaning the same one, is
    the reference it was under the old number: the kernel checks it from the day those words
    stood there (``carriedFrom``), and its break is dated then (census R1, sample)."""
    by_slug = {u.slug: u for u in units}
    out = list(refs)
    before: dict[tuple[str, str, str, str], list[int]] = {}
    for i, r in enumerate(out):
        if r.live.to is not None:
            before.setdefault((r.src.slug, r.tgt.act, r.tgt.slug, r.quote), []).append(i)
    for i in sorted(range(len(out)), key=lambda i: out[i].live.from_):
        r = out[i]
        su = by_slug.get(r.src.slug)
        v = None if su is None else _version_at(su, r.live.from_)
        if v is None or v.cause.type != "renumbered" or not v.cause.from_ or v.lineage is None:
            continue
        prev = path_slug(tuple(v.cause.from_))
        pu = by_slug.get(prev)
        if pu is None or su is None:
            continue
        # the day the unit left its old number, and the first day it stood live under the new
        left = [w.span.to for w in pu.versions if w.lineage == v.lineage and w.span.to]
        here = min((w.span.from_ for w in su.versions if w.lineage == v.lineage
                    and w.status == "live"), default=r.live.from_)  # fmt: skip
        for j in before.get((prev, r.tgt.act, r.tgt.slug, r.quote), []):
            p = out[j]
            if (
                p.intended == r.intended
                and p.live.to is not None
                and r.live.from_ <= p.live.to <= max(here, r.live.from_)
                and p.live.to in left
            ):
                out[i] = r.model_copy(update={"carriedFrom": p.carriedFrom or p.live.from_})
                break
    return out


def wait_for_deferred(units: list[Unit], refs: list[Reference], as_of: str) -> list[Reference]:
    """„Разпоредбата на чл. 38, ал. 2 влиза в сила шест месеца след обнародването на закона“
    (ЗДД ПЗР § 6, ДВ бр. 93/2002; чл. 38, ал. 2 repealed by ДВ бр. 43/2016): a citation of a
    unit the same ДВ issue wrote and put in force later waits for it (``deferred-together``);
    the kernel checks it from the day the cited unit enters into force (``waitsFrom``), so a
    later break is dated when it came, not from the citing words (precision round 8: „born
    broken“ in 2002). Only a wait over by ``as_of``; a citation still waiting stays as it
    was, kept as ``deferred-together``."""
    by_slug = {u.slug: u for u in units}
    out = list(refs)
    for i, r in enumerate(out):
        if r.tgt.act != r.src.act or r.carriedFrom is not None:
            continue
        su, tu = by_slug.get(r.src.slug), by_slug.get(r.tgt.slug)
        cit = _version_at(su, r.live.from_)
        pend = _version_at(tu, r.live.from_)
        if (
            cit is None
            or pend is None
            or pend.status != "pending"
            or pend.span.to is None
            or pend.span.to > as_of
            or (r.live.to is not None and pend.span.to >= r.live.to)
            or cit.cause.dv is None
            or pend.cause.dv is None
            or (cit.cause.dv.year, cit.cause.dv.number)
            != (pend.cause.dv.year, pend.cause.dv.number)
        ):
            continue
        out[i] = r.model_copy(update={"waitsFrom": pend.span.to})
    return out


def kernel_span(r: Reference) -> sem.Span:
    """The span the kernel checks a reference over: from the day its words stood in the
    citing unit, under an earlier number too (``carriedFrom``)."""
    return sem.Span(sem.day(r.checked_from), None if r.live.to is None else sem.day(r.live.to))


def finish_act(
    p: Prepared,
    as_of: str,
    *,
    corpus: sem.Corpus | None = None,
    targets: dict[str, tuple[Consolidated, list[Unit]]] | None = None,
) -> Act:
    p.refs = wait_for_deferred(p.units, carry_renumbered(p.units, p.refs), as_of)
    kept: list[Deliberate] = []
    findings = build_findings(
        p.c, units=p.units, refs=p.refs, origin=p.origin, summary=p.summary, as_of=as_of,
        corpus=corpus, targets=targets, deliberate=kept,
    )  # fmt: skip
    p.summary.health = health(sum(1 for r in p.refs if _live_at(r, as_of)), findings)
    in_corpus = set(targets) if targets else {p.c.slug}
    p.summary.coverage = coverage(
        p.c, p.refs, findings, kept, in_corpus, spent=spent_refs(p.units, p.refs, as_of)
    )
    return Act(
        summary=p.summary, timeline=timeline(p.c), units=p.units, references=p.refs,
        findings=findings, deliberate=kept,
    )  # fmt: skip


def coverage(
    c: Consolidated,
    refs: list[Reference],
    findings: list[Finding],
    kept: list[Deliberate],
    in_corpus: set[str],
    *,
    spent: set[str] | None = None,
) -> Coverage:
    """The act's denominators (METHODOLOGY §3b): every reference extracted, where it went,
    the amendment steps and those not applied, the ranges with a Сигнал member (each
    once) and the deliberate references."""
    spent = spent or set()
    outside = sum(1 for r in refs if r.tgt.act not in in_corpus)
    whole = sum(1 for r in refs if r.tgt.act in in_corpus and not r.tgt.path)
    gone = sum(1 for r in refs if r.id in spent and r.tgt.act in in_corpus and r.tgt.path)
    log = c.step_log()
    failed = [s for s in log if not s["ok"]]
    sup = sum(1 for s in failed if s.get("superseded"))
    ai = sum(1 for s in log if s.get("by") == "ai")
    return Coverage(
        extracted=len(refs),
        inScope=len(refs) - outside - whole - gone,
        outside=outside,
        wholeAct=whole,
        steps=len(log),
        failedSteps=len(failed),
        failedAnnexSteps=sum(1 for s in failed if s["scope"] == "annex"),
        signalRanges=len({f.range or f.id for f in findings if f.tier == "signal"}),
        deliberate=len(kept),
        supersededSteps=sup or None,
        aiSteps=ai or None,
        spent=gone or None,
    )


#: "Предишен текст на чл. 325 – ДВ, бр. 7 от 2012 г." (a seed's note on ал. 1, КТ)
_FORMER_TEXT_NOTE_RE = re.compile(r"предишен\s+текст\s+на\s+(?:чл\.|§)\s*\d", re.I)


def _text_moved_to_para1(t: Prepared, para1: Path) -> bool:
    """The article's (§'s) text became ал. 1: a "Досегашният текст става ал. 1" step, or a
    seed's "Предишен текст на чл. N" note on ал. 1."""
    want = path_slug(para1)
    for _, s in t.c.history.steps:
        if (
            s.ok
            and s.op.kind == "renumber"
            and re.search(r"текст", s.op.raw)
            and any(path_slug(x) == want for x in s.op.to)
        ):
            return True
    if t.c.seed is not None:
        for u in t.c.base_act.units:
            if u.slug == want and any(
                _FORMER_TEXT_NOTE_RE.search(n.raw) for n in t.c.seed.notes.get(u.line, [])
            ):
                return True
    return False


def _defines(u: Unit | None) -> bool:
    """Whether a unit is a list of definitions: „По смисъла на този закон:“."""
    return u is not None and any(
        re.match(r"\s*По\s+смисъла\s+на\b", v.text or "") for v in u.versions
    )


def read_through_first_para(prepared: list[Prepared]) -> None:
    """A citation of a point written before its article gained алинеи: "чл. 325, т. 1" КТ
    (КСО чл. 287, ал. 2), when КТ чл. 325 had its points directly; ДВ бр. 7/2012 made its
    text ал. 1. Read it as чл. 325, ал. 1, т. 1 when the article's text became ал. 1 (a
    "досегашният текст става ал. 1" step, or the seed's note on ал. 1), or as the one
    алинея that has that point ("чл. 677, т. 8" ТЗ: only ал. 1 has a т. 8). Otherwise the
    citation stays as written, and so does its finding. Only a cited unit that is not in
    force now is read again."""
    by_act = {p.c.slug: p for p in prepared}
    for p in prepared:
        for i, r in enumerate(p.refs):
            t = by_act.get(r.tgt.act)
            path = tuple(r.tgt.path)
            if t is None or len(path) < 2 or path[0].t not in ("art", "sec"):
                continue
            if path[1].t not in ("item", "letter"):
                continue
            have = {u.slug: u for u in t.units}
            now = have.get(r.tgt.slug)
            if now is not None and any(v.status == "live" and v.span.to is None
                                       for v in now.versions):  # fmt: skip
                continue
            para1 = (path[0], Segment(t="para", n=1))
            to: Path | None = None
            if path_slug((*para1, *path[1:])) in have and (
                _text_moved_to_para1(t, para1)
                # "по смисъла на § 1, т. 6 от допълнителните разпоредби на Закона за
                # кредитните институции" (ЗПО ДР § 1, т. 13): ЗКИ's § 1 has always had
                # алинеи; its ал. 1 is the definitions („По смисъла на …“), so a point
                # never there without its алинея is one of them
                or (now is None and _defines(have.get(path_slug(para1))))
            ):
                to = (*para1, *path[1:])
            else:
                rest = "/" + path_slug(path[1:])
                head = path_slug(path[:1]) + "/al-"
                alts = [u for s, u in have.items() if s.startswith(head) and s.endswith(rest)
                        and s.count("/") == r.tgt.slug.count("/") + 1]  # fmt: skip
                if len(alts) == 1:
                    to = tuple(alts[0].path)
            if to is None:
                continue
            intended = r.intended
            tu = have[path_slug(to)]
            if intended is not None and all(v.lineage != intended for v in tu.versions):
                intended = None
            p.refs[i] = r.model_copy(update={
                "tgt": UnitRef(act=r.tgt.act, path=list(to), slug=path_slug(to),
                               label=unit_label(to, t.c.short)),
                "intended": intended,
            })  # fmt: skip


def intend_cross_act(prepared: list[Prepared]) -> int:
    """Which unit a citation of another act's unit meant: the one that stood at the cited
    number on the day the citing words were enacted (#143), as for a citation within one
    act (:func:`build_references`). „произход от банката“ (ЗКИ чл. 62, ал. 12, т. 4, б. „г“)
    cites ЗБН ДР § 1, т. 6, which бр. 22/2015 moved to т. 7: the reference is misdirected
    when another unit now holds т. 6. A unit the cited act did not have that day (the act
    later than the words, or the unit created since) leaves the reference without an
    intended unit, as before; so does a unit repealed with another later created at its
    number (only a renumbering is read as moving the intent). Returns how many references
    got one."""
    by_act = {p.c.slug: p for p in prepared}
    units = {p.c.slug: {u.slug: u for u in p.units} for p in prepared}
    moved: dict[str, dict[int, list[tuple[str, str]]]] = {}
    for p in prepared:
        m = moved.setdefault(p.c.slug, {})
        for u in p.units:
            for v in u.versions:
                if v.lineage is not None:
                    m.setdefault(v.lineage, []).append((u.slug, v.span.from_))
    n = 0
    for p in prepared:
        for i, r in enumerate(p.refs):
            day = p.since.get(r.id)
            t = by_act.get(r.tgt.act)
            if day is None or t is None or t is p or r.intended is not None or not r.tgt.path:
                continue
            tu = units[t.c.slug]
            if day < (t.c.promulgated or t.c.base.dv).date:
                continue  # words older than the act: they named its predecessor
            intended = _lineage_at(tu, r.tgt.slug, day)
            intended = _reaffirmed(tu, r.src.slug, r.tgt.slug, intended, r.live.to,
                                   src_units=units[p.c.slug], since=day)  # fmt: skip
            # only a unit renumbered since: one repealed and another created at its number
            # is read as before (the later one, or the repeal), the legislator's intent
            # being open
            if intended is None or not any(
                s != r.tgt.slug and a > day for s, a in moved[t.c.slug].get(intended, [])
            ):
                continue
            p.refs[i] = r.model_copy(update={"intended": intended})
            n += 1
    return n


def zone_cross_act_sections(prepared: list[Prepared]) -> None:
    """ "по смисъла на § 1, т. 2 от Закона за счетоводството" (ЗПФИ, ДР § 1, ал. 1, т. 26):
    a § of another act cited without its part. It is the § of the one part of that act
    (ДР, ПР, ЗР, ПЗР) that has it; with none or several, the citation stays out of the
    corpus, its act unresolved."""
    by_act = {p.c.slug: p for p in prepared}
    for p in prepared:
        for i, r in enumerate(p.refs):
            t = by_act.get(r.tgt.act)
            path = tuple(r.tgt.path)
            if t is None or t is p or not path or path[0].t != "sec" or path[0].zone:
                continue
            have = {u.slug for u in t.units}
            zoned = [(path[0].model_copy(update={"zone": z}), *path[1:]) for z in ZONES]
            full = [q for q in zoned if path_slug(q) in have]
            tops = [q for q in zoned if path_slug(q[:1]) in have]
            to = full[0] if len(full) == 1 else tops[0] if len(tops) == 1 else None
            tgt = (
                UnitRef(act=r.tgt.act, path=list(to), slug=path_slug(to),
                        label=unit_label(to, t.c.short))
                if to is not None
                else r.tgt.model_copy(update={"act": "unresolved"})
            )  # fmt: skip
            p.refs[i] = r.model_copy(update={"tgt": tgt, "kernel": None, "intended": None})


def complete_seeded(prepared: list[Prepared]) -> None:
    """A seed prints a repealed or voided unit as one line, without its алинеи and точки
    ("Чл. 271. (Отм. – ДВ, бр. 99 от 1989 г.)", НК). A cited unit under such an ancestor
    is repealed or voided with it, not "never existed" (#113): each one cited is added to
    its act with the ancestor's repealed or voided versions."""
    by_act = {p.c.slug: p for p in prepared}
    read_through_first_para(prepared)
    zone_cross_act_sections(prepared)
    for p in prepared:
        for r in p.refs:
            t = by_act.get(r.tgt.act)
            if t is None or t.c.seed is None or not r.tgt.path:
                continue
            have = {u.slug: u for u in t.units}
            if r.tgt.slug in have:
                continue
            if r.tgt.slug in t.c.voided_before:
                ks, vpath = t.c.voided_before[r.tgt.slug]
                anc = next((have[a] for k in range(len(vpath) - 1, 0, -1)
                            if (a := path_slug(vpath[:k])) in have), None)  # fmt: skip
                t.units.append(Unit(
                    slug=r.tgt.slug, path=list(vpath), label=format_path(vpath),
                    parent=anc.slug if anc else None,
                    versions=[Version.model_validate({
                        "span": {"from": t.c.history.base_in_force}, "published": ks.dv.date,
                        "status": "voided",
                        "cause": {"type": "ks-voided", "dv": dump(ks.dv), "ruling": ks.title},
                        "consolidation": "derived",
                    })],
                ))  # fmt: skip
                continue
            path = list(r.tgt.path)
            anc = next(
                (have[s] for k in range(len(path) - 1, 0, -1)
                 if (s := path_slug(tuple(path[:k]))) in have),
                None,
            )  # fmt: skip
            if anc is None or not anc.versions:
                continue
            first = anc.versions[0]
            if first.status not in ("repealed", "voided") or (
                first.span.from_ != t.c.history.base_in_force
            ):
                continue  # gone after the seed: the seed printed its children
            versions: list[Version] = []
            for v in anc.versions:
                if v.status not in ("repealed", "voided"):
                    break
                versions.append(v.model_copy(update={"text": None, "textSha256": None,
                                                     "lineage": None}))  # fmt: skip
            t.units.append(Unit(slug=r.tgt.slug, path=path, label=format_path(tuple(path)),
                                parent=anc.slug, versions=versions))  # fmt: skip


def exported_secs(out: FsPath) -> Callable[[str], tuple[str, list[Segment]] | None]:
    """The short name and the §§ (each unit's first segment) of an act already in the export
    at ``out`` that this run does not rebuild; None when the export lacks it."""
    cache: dict[str, tuple[str, list[Segment]] | None] = {}

    def get(slug: str) -> tuple[str, list[Segment]] | None:
        if slug not in cache:
            f = out / "acts" / f"{slug}.json"
            if not f.is_file():
                cache[slug] = None
            else:
                d = json.loads(f.read_text(encoding="utf-8"))
                secs = [Segment.model_validate(u["path"][0]) for u in d.get("units") or []
                        if u.get("path") and u["path"][0].get("t") == "sec"]  # fmt: skip
                cache[slug] = (d["summary"].get("short") or slug, secs)
        return cache[slug]

    return get


def place_zoneless_secs(
    prepared: list[Prepared],
    others: Callable[[str], tuple[str, list[Segment]] | None] | None = None,
) -> tuple[int, int]:
    """A § cited without its zone ("по § 4", from an article) is the cited act's § in the
    one zone (ДР, ПР, ЗР, ПЗР, ПДР) that has it, or in the act's only zone. When several
    zones have it, or the act has several zones and none has it, the citation does not say
    which § it means: it is left unresolved, never judged (the kernel, like the law, knows
    a § only in its zone). Returns how many were placed and how many left.

    ``others``: the §§ of an act of the corpus this run does not rebuild (an export of some
    acts only, :func:`exported_secs`), so that a citation of it is placed as in the full
    export ("по смисъла на § 1, т. 12 от Кодекса за застраховането", ЗЗО чл. 95, ал. 2,
    т. 6, exported without КЗ) and never reaches certification without its zone."""
    by_act = {p.c.slug: p for p in prepared}
    placed = left = 0
    for p in prepared:
        for i, r in enumerate(p.refs):
            path = tuple(r.tgt.path)
            if not path or path[0].t != "sec" or path[0].zone is not None:
                continue
            t = by_act.get(r.tgt.act)
            if t is not None:
                short = t.c.short
                secs = [u.path[0] for u in t.units if u.path and u.path[0].t == "sec"]
            elif others is not None and (o := others(r.tgt.act)) is not None:
                short, secs = o
            else:
                continue
            head = path[0]
            num = (head.n, head.s, head.sup)
            zones = sorted({x.zone for x in secs if x.zone and (x.n, x.s, x.sup) == num})
            if not zones and len(every := {x.zone for x in secs if x.zone}) == 1:
                zones = sorted(every)  # the act's one zone, which lacks that §: dangling there
            if len(zones) == 1:
                placed += 1
                to = (head.model_copy(update={"zone": zones[0]}), *path[1:])
                tgt = UnitRef(act=r.tgt.act, path=list(to), slug=path_slug(to),
                              label=unit_label(to, short))  # fmt: skip
            else:
                left += 1
                label = f"{format_path(path)} от {short} (без посочен раздел)"
                tgt = UnitRef(act=UNRESOLVED, path=list(path), slug=path_slug(path), label=label)
            p.refs[i] = r.model_copy(update={"tgt": tgt, "intended": None})
    return placed, left


HOLD_BACK_FAILED = 0.10
"""An automatic act with more than this share of its amendment steps not applied is not
published (docs/SCALE.md)."""


def hold_back(prepared: list[Prepared]) -> tuple[list[Prepared], list[HeldBack]]:
    """The acts to judge and publish, and the automatic acts held back: more than
    ``HOLD_BACK_FAILED`` of their steps not applied, or a § the rebuild left outside any
    zone. A held-back act is left out of the corpus too, so no published act's reference is
    judged against it."""
    keep: list[Prepared] = []
    held: list[HeldBack] = []
    for p in prepared:
        log = p.c.step_log()
        # a failed step a later step superseded does not count (docs/AI-STEPS.md); a step
        # applied from a gated AI proposal counts as applied
        bad = sum(1 for s in log if not s["ok"] and not s.get("superseded"))
        loose = sum(1 for u in p.units for x in u.path if x.t == "sec" and x.zone is None)
        if p.summary.curation == "automatic" and loose:
            held.append(HeldBack(
                slug=p.c.slug, title=p.c.title, short=p.c.short, reason="build-error",
                steps=len(log), failedSteps=bad,
                detail=f"{loose} units under a § outside any zone (ДР, ПР, ЗР, ПЗР, ПДР); "
                       "the kernel knows a § only in its zone",
            ))  # fmt: skip
        elif (
            p.summary.curation == "automatic"
            and not p.summary.partial  # judged by nothing: its failed steps decide nothing
            and log
            and bad / len(log) > HOLD_BACK_FAILED
        ):
            sup = sum(1 for s in log if not s["ok"] and s.get("superseded"))
            ai = sum(1 for s in log if s.get("by") == "ai")
            held.append(HeldBack(
                slug=p.c.slug, title=p.c.title, short=p.c.short, reason="failed-steps",
                steps=len(log), failedSteps=bad,
                supersededSteps=sup or None, aiSteps=ai or None,
                detail=f"{bad} of {len(log)} amendment steps not applied "
                       f"({100 * bad / len(log):.1f} %)"
                       + (f"; {sup} more not applied, superseded by a later step" if sup else "")
                       + (f"; {ai} applied from gated AI proposals" if ai else ""),
            ))  # fmt: skip
        else:
            keep.append(p)
    return keep, held


def _touched_by_failed(c: Consolidated) -> tuple[bool, set[str]]:
    return touched_by_failed_steps(c.step_log())


def touched_by_failed_steps(steps: list[dict[str, Any]]) -> tuple[bool, set[str]]:
    """(a failed step names no unit, so it may have touched any; the units failed steps
    name). ``steps``: an act's step log, as ``consolidation/<act>.json`` holds it."""
    anywhere = False
    slugs: set[str] = set()
    for s in steps:
        if s["ok"]:
            continue
        ts = [t["slug"] for t in s["op"].get("targets") or [] if t.get("slug")]
        if not ts:
            anywhere = True
        slugs.update(ts)
    return anywhere, slugs


#: Whether a finding that involves an automatic act may stay „Вероятно“ at all. Off: the
#: precision samples of docs/SCALE.md (seeds 20261215–20261218: 7, 18, 28 and 35 of 40
#: confirmed against ДВ, the last three under the finer rule) never reached 90 %; every such
#: finding is „За проверка“ until one does.
AUTOMATIC_PROBABLE = False

_AUTOMATIC_BG = (
    "Препратката засяга автоматично сглобен акт, затова проблемът е най-много „За проверка“."
)
_AUTOMATIC_EN = (
    "The reference involves an automatically assembled act, so this is at most a signal."
)


_PARTIAL_EN = " Some facts are partial: a consolidation step could not be applied."


def partial_facts(explanation_en: str) -> bool:
    """A finding whose facts are partial (a step on them was not applied, though it names
    neither unit: "В ал. 1 се създават нови т. 2 и 3", ЗЗНН чл. 18, ДВ бр. 11/2024)."""
    return _PARTIAL_EN in explanation_en


def finer_rule_holds(
    src: tuple[str, str],
    tgt: tuple[str, str],
    touched: dict[str, tuple[bool, set[str]]],
    unresolved: set[str],
) -> bool:
    """The finer rule for a finding that involves an automatic act (docs/SCALE.md): no
    amendment step failed for the citing or the cited unit or a parent of either, and no
    automatic act involved has an unresolved history issue. ``touched``: per automatic act,
    :func:`touched_by_failed_steps`; ``unresolved``: the automatic acts with such an issue."""

    def clean(act: str, slug: str) -> bool:
        if act not in touched:
            return True
        anywhere, slugs = touched[act]
        if anywhere:
            return False
        return not any(slug == t or slug.startswith(f"{t}/") for t in slugs)

    return all(clean(*x) and x[0] not in unresolved for x in (src, tgt))


def cap_automatic(a: Act, by_slug: dict[str, Prepared]) -> int:
    """METHODOLOGY §4 for automatic acts (docs/SCALE.md): a finding that involves an automatic
    act (citing or cited) is at most „За проверка“ (signal). With ``AUTOMATIC_PROBABLE`` it may
    stay „Вероятно“ (probable) when no amendment step failed for the citing or the cited unit
    or a parent of either, and the automatic act's history has no issue left unresolved. It is
    never „Потвърдено от юрист“ (proven). Returns how many findings were lowered."""
    auto = {s for s, p in by_slug.items() if p.summary.curation == "automatic"}
    touched = {s: _touched_by_failed(by_slug[s].c) for s in auto}
    unresolved = {s for s in auto if by_slug[s].c.recipe.complete.get("unresolved")}

    lowered = 0
    for f in a.findings:
        if not {f.src.act, f.tgt.act} & auto:
            continue
        for x in (f.src.act, f.tgt.act):
            if x in by_slug and x not in touched:
                touched[x] = _touched_by_failed(by_slug[x].c)  # a curated act's too
        ok = (
            AUTOMATIC_PROBABLE
            and not partial_facts(f.explanation.en)
            and finer_rule_holds(
                (f.src.act, f.src.slug), (f.tgt.act, f.tgt.slug), touched, unresolved
            )
        )
        tier = f.tier
        if tier == "proven":
            tier = "probable"
        if tier == "probable" and not ok:
            tier = "signal"
        if not AUTOMATIC_PROBABLE:
            f.explanation.bg = f.explanation.bg.replace(_UNREVIEWED_BG, _AUTOMATIC_BG)
            f.explanation.en = f.explanation.en.replace(_UNREVIEWED_EN, _AUTOMATIC_EN)
        if tier != f.tier:
            f.tier = tier
            lowered += 1
    return lowered


def build_act(c: Consolidated, registry: Registry, as_of: str) -> Act:
    """One act judged alone (its references into other acts are not judged)."""
    p = prepare_act(c, registry, as_of)
    complete_seeded([p])
    return finish_act(p, as_of)


def build_graph(acts: list[Act], as_of: str) -> Graph:
    in_corpus = {a.summary.slug for a in acts}
    nodes: dict[str, GraphNode] = {}
    edges: list[GraphEdge] = []
    for a in acts:
        found = {f.reference: f for f in a.findings}
        for r in a.references:
            if r.tgt.act not in in_corpus or not r.tgt.path or not _live_at(r, as_of):
                continue
            s, t = f"{r.src.act}/{r.src.slug}", f"{r.tgt.act}/{r.tgt.slug}"
            nodes.setdefault(s, GraphNode(id=s, act=r.src.act, label=r.src.label, inDegree=0))
            nodes.setdefault(t, GraphNode(id=t, act=r.tgt.act, label=r.tgt.label, inDegree=0))
            nodes[t].inDegree = (nodes[t].inDegree or 0) + 1
            f = found.get(r.id)
            edges.append(
                GraphEdge(
                    source=s,
                    target=t,
                    status="defect" if f else "ok",
                    finding=f.id if f else None,
                    live=r.live,
                )
            )
    return Graph(nodes=list(nodes.values()), edges=edges)


def _now() -> str:
    return dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def totals(summaries: list[ActSummary]) -> Totals:
    """The index's totals: findings by tier, and the denominators summed over the acts
    (``checked`` from each act's kernel, once certified)."""
    tot = {"proven": 0, "probable": 0, "signal": 0}
    for s in summaries:
        for k in tot:
            tot[k] += getattr(s.health.findings, k)
    extra: dict[str, int] = {}
    covs = [s.coverage for s in summaries if s.coverage is not None]
    if covs:
        for k in ("extracted", "inScope", "outside", "wholeAct", "steps", "failedSteps",
                  "signalRanges", "deliberate", "spent"):  # fmt: skip
            extra[k] = sum(getattr(cv, k) or 0 for cv in covs)
        if not extra["spent"]:
            del extra["spent"]
    kernels = [s.kernel for s in summaries if s.kernel is not None]
    if kernels:
        extra["checked"] = sum(k.checked for k in kernels)
    return Totals(
        acts=len(summaries), references=sum(s.health.references for s in summaries), **tot,
        **extra,
    )  # fmt: skip


def split_totals(summaries: list[ActSummary]) -> tuple[Totals, Totals | None]:
    """The headline totals over the curated acts, and the automatic acts' apart (None when
    there are none; docs/SCALE.md)."""
    auto = [s for s in summaries if s.curation == "automatic"]
    cur = [s for s in summaries if s.curation != "automatic"]
    return totals(cur), (totals(auto) if auto else None)


def former_slugs(registry: Registry, live: set[str]) -> dict[str, str]:
    """Each slug a published act had before a rename → its slug now: not a slug of any
    act published now, and claimed by one act only (data/bulk/census-facts.yaml →
    registry ``former[].slug``)."""
    claims: dict[str, set[str]] = {}
    for slug in live:
        if slug not in registry:
            continue
        for old in registry.get(slug).former_slugs:
            if old != slug and old not in live:
                claims.setdefault(old, set()).add(slug)
    return {old: next(iter(to)) for old, to in sorted(claims.items()) if len(to) == 1}


def build_index(acts: list[Act], as_of: str) -> Index:
    head, auto = split_totals([a.summary for a in acts])
    return Index(
        generatedAt=_now(),
        asOf=as_of,
        demo=False,
        acts=[a.summary for a in acts],
        totals=head,
        totalsAutomatic=auto,
    )


# --------------------------------------------------------------------------- validate & write


def _validator(defname: str) -> jsonschema.Draft202012Validator:
    schema = json.loads(config.schema_path().read_text(encoding="utf-8"))
    reg: SchemaRegistry[Any] = SchemaRegistry().with_resource(
        schema["$id"], Resource.from_contents(schema)
    )
    return jsonschema.Draft202012Validator(
        {"$ref": f"{schema['$id']}#/$defs/{defname}"}, registry=reg
    )


def validate(obj: dict[str, Any], defname: str) -> None:
    errors = sorted(_validator(defname).iter_errors(obj), key=lambda e: list(e.path))
    if errors:
        e = errors[0]
        raise ValueError(f"{defname} invalid at {list(e.path)}: {e.message}")


def write_json(path: FsPath, obj: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


@dataclass
class ExportResult:
    acts: list[Act]
    consolidated: list[Consolidated]
    out: FsPath


def prepare_all(
    slugs: list[str],
    *,
    as_of: str,
    fetcher: Fetcher,
    registry: Registry,
    recipes: dict[str, Recipe] | None = None,
    errors: dict[str, str] | None = None,
) -> list[Prepared]:
    """Rebuild each act from ДВ and extract its references (the costly part; one act does
    not need another, except a правилник, which reads its law's units when the law comes
    before it in ``slugs``). With ``errors``, an automatic act that fails is recorded there
    and left out; a curated act that fails always stops the export."""
    recipes = recipes if recipes is not None else load_recipes()
    prepared: list[Prepared] = []
    for slug in slugs:
        if slug not in recipes:
            raise KeyError(f"no consolidation recipe for '{slug}' in consolidation.yaml")
        try:
            c = consolidate(slug, fetcher, registry, on_day(recipes[slug], as_of))
            # a правилник after its law in the list reads its law's units (the full list
            # orders every law before its правилник)
            basis = next((a.basis for a in registry.acts if a.slug == slug), None)
            law = next((p.units for p in prepared if p.c.slug == basis), None)
            prepared.append(prepare_act(c, registry, as_of, law))
        except Exception as exc:
            if errors is None or registry.get(slug).curation != "automatic":
                raise
            errors[slug] = f"{type(exc).__name__}: {exc}"[:400]
    return prepared


def judge_all(
    prepared: list[Prepared],
    *,
    out: FsPath,
    as_of: str,
    extra_held: list[HeldBack] | None = None,
    only: set[str] | None = None,
    write_index: bool = True,
    verdicts: aireview.Verdicts | None = None,
    lawyer_store: lawyerreview.Store | None = None,
) -> ExportResult:
    """Judge every act's references against all the prepared acts (#112) and write the
    export: acts, consolidation logs, index and graph. Automatic acts with too many failed
    steps are held back (``hold_back``); ``extra_held`` lists laws not built at all. With
    ``only``, just those acts are judged and written (one shard of the judging; every act is
    still in the corpus); ``write_index=False`` leaves the index and graph to the last shard.
    ``verdicts``: the AI review's (default: ``data/review/ai``, :mod:`murtvi.export.aireview`);
    ``lawyer_store``: the lawyers' (default: ``data/reviews``, docs/REVIEW-LAWYERS.md)."""
    acts: list[Act] = []
    cons: list[Consolidated] = []
    ai_log = Counter(
        s["ai"]["outcome"] if s.get("ai") else "superseded"
        for p in prepared for s in p.c.step_log() if s.get("ai") or s.get("superseded")
    )  # fmt: skip
    if ai_log:
        print("export: AI step applier (docs/AI-STEPS.md): "
              + ", ".join(f"{k} {v}" for k, v in sorted(ai_log.items())))  # fmt: skip
    prepared, held = hold_back(prepared)
    placed, left = place_zoneless_secs(prepared, exported_secs(out))
    if placed or left:
        print(f"export: a § cited without its zone: {placed} placed, {left} left unresolved")
    complete_seeded(prepared)
    print(f"export: {intend_cross_act(prepared)} citations of another act's unit read as of "
          "the day their words were enacted")  # fmt: skip
    # #112: every act's references are judged against all the acts rebuilt in this run
    corpus = lean.build_corpus([p.act() for p in prepared])
    targets = {p.c.slug: (p.c, p.units) for p in prepared}
    by_slug = {p.c.slug: p for p in prepared}
    verdicts = aireview.load() if verdicts is None else verdicts
    lawyer_store = lawyerreview.load() if lawyer_store is None else lawyer_store
    auto = {s for s, p in by_slug.items() if p.summary.curation == "automatic"}
    # docs/AI-STEPS.md: the units AI-applied steps wrote, per act
    ai_units = {s: u for s in auto if (u := provenance.ai_units(by_slug[s].c.step_log()))}
    unit_maps: dict[str, dict[str, Unit]] = {}

    def units_of(act: str) -> dict[str, Unit] | None:
        if act not in unit_maps and act in by_slug:
            unit_maps[act] = {u.slug: u for u in by_slug[act].units}
        return unit_maps.get(act)

    for p in prepared:
        c = p.c
        slug = c.slug
        if only is not None and slug not in only:
            continue
        a = finish_act(p, as_of, corpus=corpus, targets=targets)
        changed = cap_automatic(a, by_slug)
        changed += provenance.cap(a, ai_units)  # at most „За проверка“, never lifted
        changed += aireview.apply(a, verdicts, units_of, auto)  # docs/REVIEW-AI.md
        changed += lawyerreview.apply(a, lawyer_store, units_of)  # docs/REVIEW-LAWYERS.md
        if changed:
            a.summary.health = health(sum(1 for r in p.refs if _live_at(r, as_of)), a.findings)
            if a.summary.coverage is not None:
                a.summary.coverage = coverage(
                    p.c,
                    p.refs,
                    a.findings,
                    a.deliberate or [],
                    set(targets),
                    spent=spent_refs(p.units, p.refs, as_of),
                )
        doc = dump(a)
        validate(doc, "Act")
        write_json(out / "acts" / f"{slug}.json", doc)
        write_json(
            out / "consolidation" / f"{slug}.json",
            {
                "act": slug,
                "asOf": as_of,
                "complete": c.recipe.complete,
                **({"seed": c.recipe.seed} if c.recipe.seed else {}),
                **({"unknownBase": c.recipe.base["unknown"]} if unknown_base(c) else {}),
                **({"annexes": c.recipe.annexes} if c.recipe.annexes else {}),
                "baseInForce": c.history.base_in_force,
                "steps": c.step_log(),
            },
        )
        acts.append(a)
        cons.append(c)
    if not write_index:
        return ExportResult(acts, cons, out)
    present = sorted((out / "acts").glob("*.json"))
    all_acts = [Act.model_validate_json(p.read_text(encoding="utf-8")) for p in present]
    built = build_index(all_acts, as_of)
    built.heldBack = [*held, *(extra_held or [])] or None
    built.formerSlugs = former_slugs(load_registry(), {a.summary.slug for a in all_acts}) or None
    index, graph = dump(built), dump(build_graph(all_acts, as_of))
    validate(index, "Index")
    validate(graph, "Graph")
    write_json(out / "index.json", index)
    write_json(out / "graph.json", graph)
    return ExportResult(acts, cons, out)


def export(
    slugs: list[str],
    *,
    out: FsPath | None = None,
    as_of: str | None = None,
    fetcher: Fetcher | None = None,
    registry: Registry | None = None,
) -> ExportResult:
    out = out or config.data_dir() / "export"
    as_of = as_of or dt.date.today().isoformat()
    registry = registry or load_registry()
    fetcher = fetcher or Fetcher(RawStore(config.raw_dir()), config.manifests_dir())
    prepared = prepare_all(slugs, as_of=as_of, fetcher=fetcher, registry=registry)
    return judge_all(prepared, out=out, as_of=as_of)


__all__ = [
    "Consolidated",
    "ExportResult",
    "Recipe",
    "build_act",
    "consolidate",
    "export",
    "finish_act",
    "health",
    "judge_all",
    "load_recipes",
    "on_day",
    "prepare_act",
    "prepare_all",
    "validate",
]
