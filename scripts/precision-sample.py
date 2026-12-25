#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""A precision sample of the automatic acts' „Вероятно“ findings, for a reader (docs/SCALE.md).

Usage (from pipeline/, for murtvi's fetcher):
  uv run python ../scripts/precision-sample.py --export EXPORT --data WORKDATA \\
      --seed 20261215 --n 40 --out sample.md --ids sample.json

The sample (``--pool``): ``probable``, every finding with tier "probable" whose citing act is
automatic (the sample of seed 20261215); ``finer``, every finding that involves an automatic act
(citing or cited) and would be „Вероятно“ under the finer rule (``build.finer_rule_holds``),
computed from the export's step logs whether or not ``AUTOMATIC_PROBABLE`` is on; ``signal``,
the other findings that involve an automatic act („За проверка“ either way). Sorted by id, then
``random.Random(seed).sample(…, n)``. For each it writes what a reader needs to say
whether the cited unit is really gone, absent or misdirected on the finding's date: the
finding, the citing provision's text, the target article as rebuilt and its history, and,
from the official ДВ materials of the target act's recipe (the promulgated text and every
amending law; cached bytes first, otherwise fetched politely), the lines that create, amend,
renumber or repeal that article. Nothing here judges; the reader does.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path
from typing import Any

import yaml

from murtvi.export.build import finer_rule_holds, partial_facts, touched_by_failed_steps
from murtvi.sources.dv import decode_html, material_url, parse_material
from murtvi.sources.fetcher import Fetcher
from murtvi.sources.http import PoliteClient
from murtvi.store import RawStore

CAP = 5000  # an article text in full, mostly: a cut one left round 2 four times unsettled


def load_act(export: Path, slug: str, cache: dict[str, Any]) -> dict | None:
    if slug not in cache:
        p = export / "acts" / f"{slug}.json"
        cache[slug] = json.loads(p.read_text("utf-8")) if p.exists() else None
    return cache[slug]


def at(unit: dict, day: str) -> dict | None:
    for v in unit["versions"]:
        if v["span"]["from"] <= day and (v["span"].get("to") is None or day < v["span"]["to"]):
            return v
    return None


def dv(i: dict | None) -> str:
    return f"ДВ бр. {i['number']}/{i['year']}" if i else "—"


def cut(s: str, n: int = CAP) -> str:
    return s if len(s) <= n else s[:n] + " […]"


def history(unit: dict) -> list[str]:
    out = []
    for v in unit["versions"]:
        c = v["cause"]
        by = (c.get("by") or {}).get("label", "")
        out.append(f"  - {v['span']['from']} → {v['span'].get('to') or '…'}: {v['status']}, "
                   f"{c['type']} {dv(c.get('dv'))} {by}".rstrip())
    return out


def art_patterns(label: str) -> list[re.Pattern[str]]:
    """„чл. 25а“ → the forms an amending law uses for that article; „§ 4“ likewise."""
    m = re.match(r"(чл\.|§)\s*(\d+)([а-я]?)", label)
    if not m:
        return []
    n, suf = m.group(2), m.group(3)
    end = r"(?![0-9а-я])"
    if m.group(1) == "§":
        return [re.compile(rf"§\s*{n}{suf}{end}")]
    return [re.compile(rf"(?:чл\.|[Чч]лен|[Чч]л\.)\s*{n}\s*{suf}{end}"),
            re.compile(rf"[Чч]ленове\s+[^.]*?\b{n}{suf}{end}")]


def blocks(lines: list[str], *, articles: bool = True) -> list[list[str]]:
    """Lines grouped by § of an amending law (or by article of a promulgated one). In an
    amending law an article opens no block: „Чл. 105. …“ is the new text a § gives (ДВ бр.
    87/2025, § 14 on ЗНФЛ), and the § goes on after it."""
    out: list[list[str]] = []
    head = r"(§\s*\d+[а-я]?\.|Чл\.\s*\d+[а-я]?\.)" if articles else r"§\s*\d+[а-я]?\."
    for ln in lines:
        if re.match(head, ln) or not out:
            out.append([ln])
        else:
            out[-1].append(ln)
    return out


def name_hint(title: str) -> str:
    """„Закон за горите“ → „Закона за горите“, as another act's ПЗР names it."""
    t = re.sub(r"^(Закон|Кодекс) ", r"\1а ", title)
    return t[:40]


def _pdf_material(data: Path, spec: dict) -> tuple[list[str], str, str, str]:
    """(lines, issue number, date, where) of an act cut from a ДВ issue PDF (bulk.pre2003)."""
    pdf = spec["pdf"]
    lines = (data / str(pdf["text"])).read_text(encoding="utf-8").splitlines()
    url = f"ДВ бр. {pdf['number']}/{pdf['year']} issue PDF idFileAtt={pdf['idFileAtt']}"
    return lines, str(pdf["number"]), str(pdf["date"]), url


def evidence(
    fx: Fetcher, recipe: dict, title: str, label: str, live: list[int], data: Path | None = None
) -> list[str]:
    pats = art_patterns(label)
    if not pats:
        return ["  (no article to search for)"]
    out: list[str] = []
    mats: list[tuple[str, dict]] = []
    if recipe.get("base", {}).get("idMat") or recipe.get("base", {}).get("pdf"):
        mats.append(("base", recipe["base"]))
    mats += [("amend", a) for a in recipe.get("amendments") or []]
    hint = name_hint(title)
    for role, e in mats:
        if "pdf" in e:
            if data is None:
                continue
            lines, number, date, url = _pdf_material(data, e)
            m_title = str(e.get("act") or title)
        else:
            url = material_url(int(e["idMat"]))
            try:
                f = fx.cached("GET", url)
                if f is None:
                    if live[0] <= 0:
                        out.append(f"  - {url}: not cached, live budget spent")
                        continue
                    live[0] -= 1
                    f = fx.get(url)
                m = parse_material(decode_html(f.content, f.content_type))
            except Exception as ex:  # noqa: BLE001
                out.append(f"  - {url}: {type(ex).__name__}: {ex}")
                continue
            lines, number, date, m_title = m.lines, str(m.issue_number), str(m.issue_date), m.title
        own = role == "base" or (title.split(" ", 2)[-1][:30] in (e.get("act") or ""))
        hits = []
        for b in blocks(lines, articles=role == "base"):
            text = " / ".join(b)
            if role == "base":
                if any(p.match(b[0]) or p.match(b[0].replace("Чл.", "чл.")) for p in pats):
                    hits.append(text)
            elif any(p.search(text) for p in pats) and (own or hint in text):
                hits.append(text)
        if hits:
            out.append(f"  - **{role}** ДВ бр. {number} от {date}, {m_title[:90]} ({url})")
            out += [f"    > {cut(h, 4000)}" for h in hits[:4]]
    return out or ["  (no ДВ material of the recipe names this article)"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", type=Path, required=True)
    ap.add_argument("--data", type=Path, required=True, help="work data dir: registry/, raw/, manifests/")
    ap.add_argument("--seed", type=int, default=20261215)
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--live", type=int, default=300, help="at most this many pages fetched live")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--ids", type=Path, required=True)
    ap.add_argument("--pool", choices=["probable", "finer", "signal"], default="probable")
    ap.add_argument("--acts", default="", help="only findings that involve these automatic acts "
                    "(slugs, space-separated; „kind:pravilnik“: every automatic act of that kind)")
    a = ap.parse_args()

    index = json.loads((a.export / "index.json").read_text("utf-8"))
    auto = [s["slug"] for s in index["acts"] if s.get("curation") == "automatic"]
    if a.acts.strip():
        want = set(a.acts.split())
        kinds = {w.split(":", 1)[1] for w in want if w.startswith("kind:")}
        auto = [s["slug"] for s in index["acts"] if s.get("curation") == "automatic"
                and (s["slug"] in want or s.get("kind") in kinds)]
    cache: dict[str, Any] = {}
    if a.pool == "probable":
        cands = sorted((f for s in auto for f in (load_act(a.export, s, cache) or {}).get("findings", [])
                        if f["tier"] == "probable"), key=lambda f: f["id"])
    else:
        touched: dict[str, tuple[bool, set[str]]] = {}
        unresolved: set[str] = set()
        for p in sorted((a.export / "consolidation").glob("*.json")):
            doc = json.loads(p.read_text("utf-8"))
            touched[doc["act"]] = touched_by_failed_steps(doc.get("steps") or [])
            if doc["act"] in auto and (doc.get("complete") or {}).get("unresolved"):
                unresolved.add(doc["act"])
        autos = set(auto)
        every = [f for s in index["acts"] for f in (load_act(a.export, s["slug"], cache) or {}).get("findings", [])
                 if {f["src"]["act"], f["tgt"]["act"]} & autos]

        def finer(f: dict) -> bool:
            # „Вероятно“ before the cap: a finding on a partly rebuilt act (no ДВ text before its
            # first amendment held) is „За проверка“ anyway (build.tier)
            # and a defect inside a range that still leads somewhere is one too (build: range)
            # (build.tier): no ДВ text before its first amendment held, a citation older than
            # the seed, a range with its dash lost, a point cited without its ambiguous алинея
            en = f["explanation"]["en"]
            signals = (" is not online;", "the earliest text of", "with its dash lost", "(ambiguous алинея)")
            if any(s in en for s in signals) or f.get("range"):
                return False
            if partial_facts(f["explanation"]["en"]):
                return False  # the finer rule: no fact left partial by a step not applied
            return finer_rule_holds((f["src"]["act"], f["src"]["slug"]), (f["tgt"]["act"], f["tgt"]["slug"]),
                                    touched, unresolved)

        cands = sorted((f for f in every if finer(f) == (a.pool == "finer")), key=lambda f: f["id"])
    sample = random.Random(a.seed).sample(cands, min(a.n, len(cands)))
    recipes = yaml.safe_load((a.data / "registry" / "consolidation.yaml").read_text("utf-8"))["acts"]
    fx = Fetcher(RawStore(a.data / "raw"), a.data / "manifests", PoliteClient(min_interval=2.5),
                 refetch_missing=True)
    live = [a.live]

    what = {"probable": "„Вероятно“", "finer": "„Вероятно“ under the finer rule",
            "signal": "„За проверка“ under the finer rule"}[a.pool]
    md = [f"# Precision sample: seed {a.seed}, {len(sample)} of {len(cands)} {what} findings of "
          f"{len(auto)} automatic acts\n"]
    for k, f in enumerate(sample, 1):
        src_act = load_act(a.export, f["act"], cache)
        tgt_act = load_act(a.export, f["tgt"]["act"], cache)
        day = f["asOf"]
        md.append(f"## {k}. `{f['id']}` — {f['kind']}\n")
        md.append(f"- {f['src']['label']} → {f['tgt']['label']} (as of {day}; broken since "
                  f"{(f.get('brokenSince') or {}).get('date', '—')})")
        md.append(f"- explanation: {f['explanation']['bg']}")
        if f.get("range"):
            # a member inside a range whose other members still work: „За проверка“ by
            # design, not a dead reference; the reader judges only whether this member is
            # gone (coordinator, 19.12.2026)
            md.append("- range-interior: a member inside a range whose other members still "
                      "work; „За проверка“ by design — judge only whether this member itself "
                      "is gone, not whether the range as a whole is broken")
        if f.get("timing"):
            md.append(f"- timing: {f['timing']}")
        ref = next((r for r in src_act["references"] if r["id"] == f["reference"]), None)
        if ref:
            md.append(f"- quote: „{ref['quote']}“")
        su = next((u for u in src_act["units"] if u["slug"] == f["src"]["slug"]), None)
        if su and (v := at(su, day)):
            # the ДВ issue that last changed the citing unit is not always the one that wrote
            # the citing words: a renumbering or a change of other words keeps them (ЗА (1998)
            # ДР § 1, т. 5; ЗЗНСРПЖ чл. 39, read as re-enacted by sample 12's reader)
            words = (f.get("timing") or {}).get("enacted")
            md.append(f"- citing text ({f['src']['label']}, as last changed: {v['cause']['type']} "
                      f"{dv(v['cause'].get('dv'))}; the citing words stand since {words or '—'}): "
                      f"{cut(v.get('text') or '', 1500)}")
            md.append("- citing unit (its number's history; a renumbering moves the words, "
                      "it does not write them):")
            md += history(su)
        for an in f.get("anchors") or []:
            md.append(f"- anchor [{an['source']}] {an.get('fact', '')} „{cut(an.get('quote') or '', 300)}“ {an['url']}")
        if tgt_act is None:
            md.append("- target act not in the export\n")
            continue
        md.append(f"- target act: {tgt_act['summary']['short']} ({tgt_act['summary'].get('curation', 'curated')}), "
                  f"{tgt_act['summary']['title']}")
        units = {u["slug"]: u for u in tgt_act["units"]}
        top = f["tgt"]["slug"].split("/")[0]
        tu = units.get(f["tgt"]["slug"])
        md.append(f"- target unit {'exists' if tu else 'not in the rebuild'}")
        if tu:
            md += history(tu)
        art = units.get(top)
        if art and art is not tu:
            md.append(f"- article {art['label']}:")
            md += history(art)
        if art and (v := at(art, day)):
            md.append(f"- article text on {day}: {cut(v.get('text') or '(no text)')}")
        elif not art:
            near = [s for s in units if s.split("/")[0].rsplit("-", 1)[0] == top.rsplit("-", 1)[0]]
            md.append(f"- no unit {top}; units of that kind: {len(near)}, last ones: {', '.join(near[-6:])}")
        if f["kind"] == "pending":
            # the clause that defers the target: the target act's own entry-into-force
            # provisions ("Член 7, ал. 4, чл. 8, ал. 5, чл. 9 и чл. 12 – 23 влизат в сила 9
            # месеца от обнародването …", ЗППИ ПЗР § 8), as they read on the day
            clauses = [
                (u["label"], at(u, day) or (u.get("versions") or [{}])[-1])
                for u in tgt_act["units"]
                if any(re.search(r"влиза(?:т)?\s+в\s+сила", x.get("text") or "")
                       for x in u.get("versions") or [])
            ]  # fmt: skip
            md.append(f"- entry into force in {tgt_act['summary']['short']}:"
                      + ("" if clauses else " (no provision of the act says when)"))
            for label, v in clauses[:4]:
                md.append(f"  - {label}: {cut(v.get('text') or '', 800)}")
        rec = recipes.get(f["tgt"]["act"])
        lbl = art["label"] if art else f["tgt"]["label"].split(",")[0].split(" от ")[0]
        if rec:
            md.append(f"- ДВ on {lbl} (recipe of {tgt_act['summary']['short']}: "
                      f"{len(rec.get('amendments') or [])} amending materials):")
            md += evidence(fx, rec, tgt_act["summary"]["title"], lbl, live, a.data)
        md.append("")
        print(f"{k}/{len(sample)} {f['id']}", file=sys.stderr)
    a.out.write_text("\n".join(md) + "\n", "utf-8")
    a.ids.write_text(json.dumps({"seed": a.seed, "pool": a.pool, "candidates": len(cands),
                                 "ids": [f["id"] for f in sample],
                                 "rangeInterior": [f["id"] for f in sample if f.get("range")]},
                                ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(f"{len(cands)} candidates, {len(sample)} sampled, {a.live - live[0]} pages fetched live", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
