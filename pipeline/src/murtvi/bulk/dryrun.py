# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""A dry run: export a batch of laws from generated recipes, next to the curated acts.

Nothing is hand-fixed. The batch is chosen by how often the current corpus cites each law
(its references outside the corpus, ``kernel.scope == "outside"``). The run works in a
copy of ``data/`` (``MURTVI_DATA``): the registry and the recipes there get the generated
entries; the repository's files are not touched.
"""

from __future__ import annotations

import json
import re
import shutil
import traceback
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path
from typing import Any

import yaml

from murtvi.bulk.census import Act, InForce
from murtvi.bulk.pre2003 import FIRST_YEAR
from murtvi.bulk.recipes import Generated, generate
from murtvi.bulk.regs import _law_key, material_short, ppz_law, ppz_name
from murtvi.bulk.scan import name_key
from murtvi.legal.alphabet import transliterate
from murtvi.sources import dv
from murtvi.sources.discover import acronym

_CITED_RE = re.compile(r"\sот\s+(.+)$")


def citations(export_acts: Path) -> tuple[Counter[str], dict[str, set[str]]]:
    """How often the corpus cites each act outside it, by title key; and by which acts."""
    count: Counter[str] = Counter()
    by: dict[str, set[str]] = defaultdict(set)
    for p in sorted(export_acts.glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        for r in d["references"]:
            if (r.get("kernel") or {}).get("scope") != "outside":
                continue
            m = _CITED_RE.search(r["tgt"]["label"])
            if not m:
                continue
            key = name_key(m.group(1))
            if key.startswith(("закон ", "кодекс ")) or " закон" in key or " кодекс" in key:
                count[key] += 1
                by[key].add(d["summary"]["slug"])
    return count, by


def pick(
    in_force: list[InForce],
    count: Counter[str],
    *,
    curated_keys: set[str],
    exclude: set[str],
    n: int,
) -> tuple[list[InForce], list[dict[str, Any]]]:
    """The ``n`` most cited laws in force that are not curated and that have a base in ДВ
    HTML; and the more cited ones passed over, with the reason."""
    by_key: dict[str, list[InForce]] = defaultdict(list)
    for a in in_force:
        by_key[name_key(a.title)].append(a)
        for nm in a.names:
            if a not in by_key[name_key(nm)]:
                by_key[name_key(nm)].append(a)
    chosen: list[InForce] = []
    passed: list[dict[str, Any]] = []
    for key, c in count.most_common():
        if len(chosen) >= n:
            break
        if key in curated_keys:
            continue
        cands = by_key.get(key, [])
        if len(cands) != 1:
            why = "not in the census" if not cands else "ambiguous title"
            passed.append({"key": key, "citations": c, "reason": why})
            continue
        a = cands[0]
        if a in chosen:
            continue
        if a.short in exclude or name_key(a.title) in exclude:
            passed.append({"key": key, "citations": c, "reason": "excluded (curated elsewhere)"})
            continue
        if not a.base.get("idMat"):
            passed.append({"key": key, "citations": c, "id": a.id,
                           "reason": f"promulgated {a.base.get('number')}/{a.base.get('year')}, "
                                     "before ДВ HTML: needs a seed or the PDF"})  # fmt: skip
            continue
        chosen.append(a)
    return chosen, passed


def pick_all(
    in_force: list[InForce],
    *,
    curated_keys: set[str],
    exclude: set[str],
    pdf: dict[str, dict[str, Any]] | None = None,
    seeds: dict[str, dict[str, Any]] | None = None,
) -> tuple[list[InForce], list[dict[str, Any]]]:
    """Every law in force that is not curated and has its base in ДВ HTML (docs/SCALE.md),
    or cut from the issue PDF (``pdf``: bulk.pre2003's manifest, by census id); and the rest,
    each with the reason it is not built."""
    pdf = pdf or {}
    chosen: list[InForce] = []
    from_pdf: list[InForce] = []
    partial: list[InForce] = []
    passed: list[dict[str, Any]] = []
    for a in in_force:
        keys = {name_key(a.title), *(name_key(n) for n in a.names)}
        if keys & curated_keys:
            continue
        row = {"id": a.id, "title": a.title, "short": a.short, "status": a.status}
        if keys & {name_key(x) for x in exclude}:  # its title or any name it went by
            passed.append({**row, "reason": "curated on another branch"})
        elif not a.base.get("idMat") and (pdf.get(a.id) or {}).get("status") == "ok":
            from_pdf.append(a)
        elif not a.base.get("idMat") and a.id in (seeds or {}):
            # a starting text its responsible authority publishes (data/bulk/seeds.yaml)
            from_pdf.append(a)
        elif is_partial(a) and a.amended:
            # promulgated before 1989, the oldest ДВ issue online: a partial act from its
            # later amendments, judged by nothing (docs/SCALE.md)
            partial.append(a)
        elif not a.base.get("idMat"):
            year = a.base.get("year")
            why = f"promulgated in ДВ бр. {a.base.get('number')}/{year}, before ДВ HTML"
            if a.id in pdf:
                why = f"{why}: {pdf[a.id].get('reason')}"
            passed.append({**row, "reason": why if year else "promulgation not found in ДВ"})
        else:
            chosen.append(a)
    # the laws cut from the PDFs come last: a short name both share keeps its slug for the
    # law already published from HTML, and the older law gets its year („zpf1996“)
    return [*chosen, *from_pdf, *partial], passed


def is_partial(a: InForce) -> bool:
    """A law promulgated before the oldest ДВ issue online (1989): no source we may use prints
    its text as promulgated, so it is built from its later amendments alone."""
    return not a.base.get("idMat") and (a.base.get("year") or FIRST_YEAR) < FIRST_YEAR


def _issue_of(e: dict[str, Any]) -> tuple[int, int]:
    """(year, number) of a recipe's amending material, from ДВ HTML or an issue PDF."""
    p = e.get("pdf") or e
    return int(p["year"]), int(p["number"])


def unknown_base(g: Generated, records: dict[int, dict[str, Any]]) -> dict[str, Any] | None:
    """The base of a partial act (export.build, ``base.unknown``): it starts from its first
    amendment we hold, in force from that day; ``None`` when it has none."""
    first = min(g.amendments, key=lambda e: e.get("date") or "", default=None)
    if first is None:
        return None
    if first.get("pdf"):
        p = first["pdf"]
        frm = {"year": p["year"], "number": p["number"], "date": p["date"], "idObj": p.get("idObj")}
        url, sha = dv.issue_pdf_url(p["idFileAtt"]), p["sha256"]
    else:
        frm = {"year": first["year"], "number": first["number"], "date": first["date"],
               "idObj": first.get("idObj")}  # fmt: skip
        url = dv.material_url(first["idMat"])
        sha = (records.get(first["idMat"]) or {}).get("sha256") or ""
    return {"unknown": {"from": {k: v for k, v in frm.items() if v is not None}, "url": url,
                        "sha256": sha, "inForce": frm["date"]}}  # fmt: skip


def plain_slug(short: str) -> str:
    """„ЗТР“ → „ztr“: the slug a short name gives an act when no other act has it."""
    return re.sub(r"[^a-z0-9]+", "", transliterate(short).lower()) or "act"


def slug_for(a: InForce, taken: set[str]) -> str:
    s = plain_slug(a.short)
    base = s
    i = 2
    while s in taken:
        s = f"{base}{a.base.get('year') or i}" if s == base else f"{base}{i}"
        i += 1
    taken.add(s)
    return s


def prepare_data(repo_data: Path, work: Path) -> None:
    """A copy of ``data/`` without the export and the raw store (those live in ``work``)."""
    work.mkdir(parents=True, exist_ok=True)
    for sub in ("registry", "manifests", "seeds", "dvpdf", "demo"):
        src = repo_data / sub
        if src.exists() and not (work / sub).exists():
            shutil.copytree(src, work / sub)
    (work / "raw").mkdir(exist_ok=True)


def _former_entry(f: dict[str, Any]) -> dict[str, str]:
    """A former title as the registry keeps it: „renamed by ДВ бр. 74/2016, idMat=107550,
    § 27, т. 1“."""
    by = f["renamedBy"]
    note = f"renamed by ДВ бр. {by['number']}/{by['year']}"
    if by.get("idMat"):
        note += f", idMat={by['idMat']}"
    if by.get("provision"):
        note += f", {by['provision']}"
    return {"title": f["title"], "note": note, "slug": plain_slug(acronym(f["title"]))}


def add_acts(
    work: Path,
    chosen: list[InForce],
    acts_by_id: dict[str, Act],
    records: dict[int, dict[str, Any]],
    ks: list[dict[str, Any]],
    *,
    through: str,
    curation: str | None = None,
    shorts: dict[str, str] | None = None,
    pdf: dict[str, dict[str, Any]] | None = None,
    seeds: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Append registry entries and generated recipes for ``chosen`` to the work copy. With
    ``curation`` each entry says how it was built (``automatic``); ``shorts`` gives an act's
    short name by its census id where a common one is known (``bulk.shorts``)."""
    reg_path = work / "registry" / "acts.yaml"
    rec_path = work / "registry" / "consolidation.yaml"
    reg = yaml.safe_load(reg_path.read_text(encoding="utf-8"))
    rec = yaml.safe_load(rec_path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for a in reg["acts"]:
        names |= {a["title"], a["short"], *(a.get("aliases") or []), *(a.get("forms") or [])}
        for f in a.get("former") or []:
            names.add(f if isinstance(f, str) else f["title"])
    taken = {a["slug"] for a in reg["acts"]}
    added: list[dict[str, Any]] = []
    for a in chosen:
        a_short = (shorts or {}).get(a.id) or a.short
        slug = slug_for(replace(a, short=a_short), taken)
        short = a_short if a_short not in names else f"{a_short} ({a.base.get('year')})"
        forms = [n for n in a.names if n not in names and n != a.title]
        names |= {a.title, short, *forms}
        row = (pdf or {}).get(a.id) if not a.base.get("idMat") else None
        seed = (seeds or {}).get(a.id) if not a.base.get("idMat") else None
        part = is_partial(a) and seed is None
        if seed is not None:
            row = None
            where = f"starting text of {seed['publisher']} ({seed['url']}), data/bulk/seeds.yaml"
        elif part:
            row = row if row and row.get("status") == "partial" else None
            where = "no official text online (dv.parliament.bg from 1989): a partial act"
        elif row is None:
            where = f"ДВ idMat={a.base['idMat']}"
        else:
            where = f"ДВ issue PDF idFileAtt={row['base']['pdf']['idFileAtt']}"
        entry: dict[str, Any] = {
            "slug": slug, "kind": a.kind, "title": a.title, "short": short, "forms": forms,
            "promulgated": {"year": a.base["year"], "number": a.base["number"], "verified": True,
                            "evidence": f"{where} (generated, murtvi.bulk)"},
        }  # fmt: skip
        if a.former:
            # its former titles, each with the ДВ act that renamed it (census facts): a
            # citation by a former title is a citation of this act
            entry["former"] = [_former_entry(f) for f in a.former]
        if curation:
            entry["curation"] = curation
        g = generate(acts_by_id[a.id], records, ks, through=through)
        if row is not None:
            g = g.with_pdf(row.get("base") or {}, row["amendments"])
        if seed is not None:
            # the seed is the text through its last issue; the ДВ amendments after it apply
            t = (seed["through"]["year"], seed["through"]["number"])
            g = replace(g, base={}, amendments=[
                e for e in g.amendments if _issue_of(e) > t
            ], unresolved=[i for i in g.unresolved if (i[1], i[0]) > t])  # fmt: skip
        if part:
            base = unknown_base(g, records)
            if base is None:
                continue
            g = replace(g, base=base)
        reg["acts"].append(entry)
        rec["acts"][slug] = g.recipe()
        if seed is not None:
            rec["acts"][slug]["seed"] = dict(seed)
        if part:
            # the issue's day is not known from any source we may use; the year stands in
            rec["acts"][slug]["promulgated"] = {"year": a.base["year"], "number": a.base["number"],
                                                "date": f"{a.base['year']}-01-01"}  # fmt: skip
        n_ks = sum(1 for x in g.amendments if x.get("ks"))
        n_pdf = {"pdf": len(row["amendments"]) + (0 if part else 1)} if row is not None else {}
        added.append({"slug": slug, "id": a.id, "title": a.title, "short": short,
                      "amendments": len(g.amendments), "ks": n_ks,
                      "zid": len(g.zid), "unresolved": g.unresolved,
                      **n_pdf, **({"partial": True} if part else {})})  # fmt: skip
    reg_path.write_text(yaml.safe_dump(reg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    rec_path.write_text(yaml.safe_dump(rec, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return added


def _reg_forms(
    genitive: str, ams: list[dict[str, Any]], law_names: list[str] | None = None
) -> list[str]:
    """The правилник's genitive and the other names its amending materials give it, so their
    §§ are read as its own: ПМС № 112/2012 (ДВ бр. 47/2012) amends the „Правилника за
    прилагане на Закона за защита от домашно насилие“, the ППЗЗДН being „… от домашното
    насилие“. Case, quotes and spacing aside (as the build compares names)."""

    from difflib import SequenceMatcher  # noqa: PLC0415

    def key(n: str) -> str:
        return " ".join(n.replace("„", "").replace("“", "").split()).lower()

    law = ppz_law(genitive) or ""
    former = {_law_key(n) for n in law_names or []}
    forms, seen = [genitive], {key(genitive)}
    for a in ams:
        # a decree's title may name several acts: „… на Правилника за прилагане на Закона за
        # социално подпомагане и на Правилника за прилагане на Закона за закрила на детето“
        parts = re.split(r"\s+и\s+на\s+(?=Правилника\s)", a.get("title") or "")
        for n in [*(ppz_name(p) for p in parts), *(a.get("names") or [])]:
            if n and key(n) not in seen and re.fullmatch(r"ПП[А-Я]{2,}[а-я]?[А-Я]*", n):
                # the abbreviation a material gives it („ППЗОЗЗ“, ПМС № 254/2006; the regs
                # index, data/bulk/regs-abbrevs.yaml)
                seen.add(key(n))
                forms.append(n)
                continue
            if not n or key(n) in seen or not n.startswith("Правилника"):
                continue
            # the same law's name, as ДВ misspells or shortens it („домашно“ for „домашното“,
            # „Репубика“): never another law's
            got = ppz_law(n) or ""
            # or the law's own name before it was renamed („… на Закона за тютюна и тютюневите
            # изделия“, ПМС № 113/2012, of the ППЗТТСТИ)
            if got and got != law and (SequenceMatcher(None, got, law).ratio() >= 0.93
                                       or got in former):  # fmt: skip
                seen.add(key(n))
                forms.append(n)
    return forms


def add_regs(
    work: Path,
    entries: list[dict[str, Any]],
    *,
    law_slugs: dict[str, str],
    as_of: str | None = None,
    pdf: dict[str, dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Registry entries (``kind: pravilnik``, ``basis`` its law, ``curation: automatic``) and
    recipes for the правилници за прилагане of the regs index (data/bulk/regs-wave1.jsonl,
    wave 0b), after the laws in the work copy; ``law_slugs``: each law's slug by its census
    id; ``pdf``: those promulgated before 2003, cut from the issue PDFs by the decree cutter
    (data/bulk/regs-pre2003.json, :mod:`murtvi.bulk.decrees`), by id. Returns those added and
    those not built, each with the reason."""
    reg_path = work / "registry" / "acts.yaml"
    rec_path = work / "registry" / "consolidation.yaml"
    reg = yaml.safe_load(reg_path.read_text(encoding="utf-8"))
    rec = yaml.safe_load(rec_path.read_text(encoding="utf-8"))
    by_slug = {a["slug"]: a for a in reg["acts"]}
    taken = set(by_slug)
    added: list[dict[str, Any]] = []
    passed: list[dict[str, Any]] = []
    for e in entries:
        row = {"id": e["id"], "title": e["title"], "short": e["short"]}
        law = law_slugs.get(e["basis"])
        why = None
        if e.get("curated"):
            why = f"curated ({e['curated']})"
        elif e.get("hold"):
            # held back after review against ДВ (data/bulk/regs-holds.yaml)
            why = f"held back after review: {e['hold']}"
        elif not e["base"].get("html") and (pdf or {}).get(e["id"], {}).get("status") != "ok":
            row_pdf = (pdf or {}).get(e["id"])
            held = row_pdf["reason"] if row_pdf else "needs the issue PDF"
            why = (f"promulgated in ДВ бр. {e['base']['number']}/{e['base']['year']}, before ДВ "
                   f"HTML: {held}")  # fmt: skip
        elif law is None or law not in by_slug:
            why = "its law is not built"
        elif e.get("repeals"):
            why = "a repeal named in a ДВ text: " + ", ".join(
                f"idMat={x['idMat']}" for x in e["repeals"]
            )
        elif e.get("unresolved"):
            why = "issues of its history notes no material explains: " + ", ".join(e["unresolved"])
        if why:
            passed.append({**row, "reason": why})
            continue
        assert law is not None
        slug = f"pp{law}"
        if slug in taken:
            passed.append({**row, "reason": f"slug {slug} taken"})
            continue
        taken.add(slug)
        title = e["title"]
        genitive = re.sub(r"^Правилник\b", "Правилника", title)
        short = "ПП" + by_slug[law]["short"]
        b = e["base"]
        ams = [a for a in e["amendments"] if not as_of or a["date"] <= as_of]
        cut = (pdf or {}).get(e["id"]) if not b.get("html") else None
        if cut is not None:
            # before 2003: the base and the amending decrees before 2003 cut from the issue
            # PDFs (bulk.decrees); the amendments since, from ДВ HTML
            bp = cut["base"]["pdf"]
            b = {**b, "date": bp["date"]}
            where = f"ДВ issue PDF idFileAtt={bp['idFileAtt']}"
            base_spec: dict[str, Any] = {"pdf": bp}
            pre_ams = [{"short": a["short"], "act": a["act"],
                        **({"ks": True} if a.get("ks") else {}), "pdf": a["pdf"]}
                       for a in cut["amendments"]]  # fmt: skip
        else:
            where = f"ДВ idMat={b['idMat']}"
            base_spec = {"idMat": b["idMat"], "idObj": b["idObj"], "parliament": None}
            pre_ams = []
        names = [
            *ams,
            *(
                {"title": a["act"], "names": a.get("names") or []}
                for a in (cut or {}).get("amendments") or []
            ),
        ]
        reg["acts"].append({
            "slug": slug, "kind": "pravilnik", "title": title, "short": short,
            "forms": _reg_forms(genitive, names, e.get("lawNames")), "basis": law,
            "curation": "automatic",
            "promulgated": {"year": b["year"], "number": b["number"], "verified": True,
                            "evidence": where
                                        + (f", {e['adoptedBy']}" if e.get("adoptedBy") else "")
                                        + " (generated, murtvi.bulk regs wave 1)"},
        })  # fmt: skip
        through = max([b["date"], *(a["date"] for a in ams)])
        blank = "".join(
            f" Issue бр. {x['issue']} ({x['act']}) changes words in every act of the Council "
            "(data/bulk/regs-blanket.yaml), not applied."
            for x in e.get("blanket") or []
        )
        rec["acts"][slug] = {
            "base": base_spec,
            "amendments": [*pre_ams, *(
                {"idMat": a["idMat"], "idObj": a["idObj"], "parliament": None,
                 "short": a.get("short") or material_short(a["title"]), "act": a["title"],
                 **({"ks": True} if a.get("ks") else {})}
                for a in ams
            )],
            "complete": {
                "through": as_of or through,
                "evidence": (
                    "Generated by murtvi.bulk from the ДВ regs index (wave 0b: the issue "
                    "contents, every amending, omnibus and budget decree, correction and ВАС "
                    "ruling read for its history notes), not checked by a person. Issues of "
                    "its history notes: "
                    + (", ".join(f"бр. {n}/{y}" for n, y in e.get("noteIssues") or []) or "none")
                    + "; each explained by a material above or its base."
                    + (" Its base and its amending decrees before 2003 are cut from the issue "
                       "PDFs by the decree cutter (data/bulk/regs-pre2003.json)."
                       if cut is not None else "")
                    + "".join(f" Issue бр. {x['issue']} ({x['material']}): {x['why']}"
                              for x in (cut or {}).get("explained") or [])
                    + blank
                ),
            },
        }  # fmt: skip
        added.append({"slug": slug, "id": e["id"], "title": title, "short": short,
                      "basis": law, "amendments": len(ams),
                      "ks": sum(1 for a in ams if a.get("ks"))})  # fmt: skip
    reg_path.write_text(yaml.safe_dump(reg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    rec_path.write_text(yaml.safe_dump(rec, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return added, passed


def precheck(slugs: list[str]) -> dict[str, str]:
    """Consolidate and prepare each act alone; the error of each that fails."""
    from murtvi import config  # noqa: PLC0415
    from murtvi.export.build import consolidate, load_recipes, prepare_act  # noqa: PLC0415
    from murtvi.refs.registry import load_registry  # noqa: PLC0415
    from murtvi.sources.fetcher import Fetcher  # noqa: PLC0415
    from murtvi.store import RawStore  # noqa: PLC0415

    registry = load_registry()
    recipes = load_recipes()
    fx = Fetcher(RawStore(config.raw_dir()), config.manifests_dir())
    errors: dict[str, str] = {}
    for slug in slugs:
        try:
            c = consolidate(slug, fx, registry, recipes[slug])
            prepare_act(c, registry, "2026-12-15")
        except Exception as exc:
            errors[slug] = f"{type(exc).__name__}: {exc}"[:400]
            traceback.print_exc()
    return errors


def report(export_dir: Path, added: list[dict[str, Any]], errors: dict[str, str]) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for a in added:
        row: dict[str, Any] = dict(a)
        p = export_dir / "acts" / f"{a['slug']}.json"
        if a["slug"] in errors or not p.exists():
            row["error"] = errors.get(a["slug"], "not exported")
            rows.append(row)
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        cov = d["summary"].get("coverage") or {}
        kinds = Counter(f"{f['kind']}/{f['tier']}" for f in d["findings"])
        steps = json.loads((export_dir / "consolidation" / f"{a['slug']}.json").read_text("utf-8"))
        partial_units = sum(
            1
            for u in d["units"]
            if any(v.get("consolidation") == "partial" for v in (u.get("versions") or []))
        )
        row.update(
            units=len(d["units"]),
            partialUnits=partial_units,
            references=len(d["references"]),
            inScope=cov.get("inScope"),
            outside=cov.get("outside"),
            steps=cov.get("steps", len(steps["steps"])),
            failedSteps=cov.get("failedSteps"),
            findings=dict(kinds),
            deliberate=len(d.get("deliberate") or []),
            health=d["summary"]["health"]["score"],
        )
        rows.append(row)
    return {"acts": rows}


def curated_delta(before: Path, after: Path) -> list[dict[str, Any]]:
    """Per curated act: references and findings before (the committed export) and after
    (this run, where the batch is in the corpus)."""
    out = []
    for p in sorted(after.glob("*.json")):
        q = before / p.name
        if not q.exists():
            continue
        a, b = json.loads(q.read_text("utf-8")), json.loads(p.read_text("utf-8"))
        ca, cb = a["summary"].get("coverage") or {}, b["summary"].get("coverage") or {}
        out.append({
            "slug": p.stem,
            "inScope": [ca.get("inScope"), cb.get("inScope")],
            "outside": [ca.get("outside"), cb.get("outside")],
            "findings": [len(a["findings"]), len(b["findings"])],
        })  # fmt: skip
    return out


__all__ = [
    "add_acts",
    "add_regs",
    "citations",
    "curated_delta",
    "pick",
    "pick_all",
    "precheck",
    "prepare_data",
    "report",
]
