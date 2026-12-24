#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""One dossier per finding, for the AI review against ДВ (docs/REVIEW-AI.md).

Usage (from pipeline/, for murtvi's fetcher; scale.yml ``job=dossiers`` runs it sharded):
  uv run python ../scripts/dossiers.py --export EXPORT --data WORKDATA --pool unreviewed \\
      --per-file 25 --shard 0 --shards 4 --out OUT

The pool (``--pool``): ``all`` findings of the export; ``automatic``, those that involve an
automatic act (citing or cited); ``curated``, the others; ``unreviewed`` (default), those
without a current verdict in ``data/review/ai`` (``--review``). Sorted by citing act and id,
cut into files of ``--per-file`` (``batch-0001.md`` …, numbered over the whole pool) and the
files cut into ``--shards`` contiguous runs; this shard writes its run, and
``manifest-<shard>.jsonl`` (file, id, act, fingerprint per finding).

Each dossier holds the finding (id, kind, date, Lean verdict, fingerprint), the citing
provision's text, the target unit's rebuilt history, and the verbatim ДВ lines of the target
act's recipe that create, amend, renumber or repeal the target article (precision-sample.py's
search), each under a heading naming its issue („ДВ бр. 86/2023“), so a verdict's quotes can
be checked against them (scripts/ai-review.py). Nothing here judges; the reader does.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

from murtvi.export import aireview
from murtvi.sources.dv import decode_html, material_url, parse_material
from murtvi.sources.fetcher import Fetcher
from murtvi.sources.http import PoliteClient
from murtvi.store import RawStore

_spec = importlib.util.spec_from_file_location("precision_sample", Path(__file__).with_name("precision-sample.py"))
assert _spec and _spec.loader
ps = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ps)

HIT_CAP = 2000  # characters of one ДВ block
EVIDENCE_CAP = 15000  # characters of ДВ blocks per article; later materials by link only

CHECKLIST = (
    "1. Is the cited unit really absent, repealed or misdirected on {day}, as the finding says?",
    "2. Is the citation read as the right act (not another act named before or after it, an EU act, an annex)?",
    "3. Is the right unit meant (article, алинея, точка, буква; a range; a renumbering since the words were written)?",
)


def issue(number: Any, year: Any) -> str:
    return f"ДВ бр. {number}/{year}"


def dv_label(i: dict | None) -> str:
    return issue(i["number"], i["year"]) if i else "без ДВ"


def quote_block(text: str) -> list[str]:
    return [f"> {ln}" if ln.strip() else ">" for ln in text.splitlines()] or [">"]


class Materials:
    """ДВ materials parsed once per run (cached bytes first, then fetched politely)."""

    def __init__(self, fx: Fetcher, data: Path, live: int) -> None:
        self.fx, self.data, self.live = fx, data, live
        self.memo: dict[str, tuple[list[str], str, str, str, str] | str] = {}

    def get(self, e: dict, title: str) -> tuple[list[str], str, str, str, str] | str:
        """(lines, number, date, title, url) of a recipe entry, or why not."""
        key = json.dumps(e.get("pdf") or e.get("idMat"), sort_keys=True, default=str)
        if key in self.memo:
            return self.memo[key]
        res: tuple[list[str], str, str, str, str] | str
        if "pdf" in e:
            lines, number, date, url = ps._pdf_material(self.data, e)
            res = (lines, number, date, str(e.get("act") or title), url)
        else:
            url = material_url(int(e["idMat"]))
            try:
                f = self.fx.cached("GET", url)
                if f is None:
                    if self.live <= 0:
                        res = f"{url}: not cached, live budget spent"
                        self.memo[key] = res
                        return res
                    self.live -= 1
                    f = self.fx.get(url)
                m = parse_material(decode_html(f.content, f.content_type))
                res = (m.lines, str(m.issue_number), str(m.issue_date), m.title, url)
            except Exception as ex:  # noqa: BLE001
                res = f"{url}: {type(ex).__name__}: {ex}"
        self.memo[key] = res
        return res


#: a heading repealed with its articles ("Глава девета с чл. 67 - 86 се отменя")
_HEADING_REPEAL_RE = re.compile(r"(?i)(?:глава|раздел|дял)\b[^.;]{0,240}?се\s+отменя")


def article_text(units: dict, top: str, day: str) -> str:
    """The article's own words, else its алинеи, точки and букви on ``day``, one per line
    (an article with алинеи has no text of its own)."""
    art = units.get(top)
    own = (ps.at(art, day) or {}).get("text") if art else None
    if own:
        return own
    lines = []
    for slug, u in units.items():
        if slug.startswith(top + "/") and (v := ps.at(u, day)) and v.get("text"):
            lines.append(f"{u['label']}: {v['text']}")
    return "\n".join(lines) or "(no text)"


def evidence(mats: Materials, recipe: dict, title: str, label: str,
             repealed_in: set[tuple[str, str]] | None = None) -> list[str]:
    """precision-sample.evidence, with each material under a heading naming its issue."""
    pats = ps.art_patterns(label)
    if not pats:
        return ["(no article to search for)"]
    out: list[str] = []
    entries: list[tuple[str, dict]] = []
    if recipe.get("base", {}).get("idMat") or recipe.get("base", {}).get("pdf"):
        entries.append(("base", recipe["base"]))
    entries += [("amend", a) for a in recipe.get("amendments") or []]
    hint = ps.name_hint(title)
    size, rest = 0, []
    for role, e in entries:
        got = mats.get(e, title)
        if isinstance(got, str):
            out.append(f"- (not read: {got})")
            continue
        lines, number, date, m_title, url = got
        own = role == "base" or (title.split(" ", 2)[-1][:30] in (e.get("act") or ""))
        hits = []
        for b in ps.blocks(lines):
            text = "\n".join(b)
            if role == "base":
                if any(p.match(b[0]) or p.match(b[0].replace("Чл.", "чл.")) for p in pats):
                    hits.append(text)
            elif any(p.search(" / ".join(b)) for p in pats) and (own or hint in " / ".join(b)):
                hits.append(text)
            elif (str(number), str(date)[:4]) in (repealed_in or set()) and _HEADING_REPEAL_RE.search(
                " / ".join(b)
            ):
                # the ДВ block that repealed the target with its глава or раздел (AI review)
                hits.append(text)
        if hits:
            year = date[:4]
            if size > EVIDENCE_CAP:  # a long history: the rest by issue and link only
                rest.append(f"{issue(number, year)} <{url}>")
                continue
            out.append(f"#### {issue(number, year)} от {date} ({'обнародване' if role == 'base' else 'изменение'}): {m_title[:110]}")
            out.append(f"<{url}>")
            out.append("")
            for h in hits[:3]:
                out += quote_block(ps.cut(h, HIT_CAP))
                out.append("")
                size += min(len(h), HIT_CAP)
    if rest:
        out.append(f"- {len(rest)} more ДВ materials name this article; open them to quote them: " + "; ".join(rest))
    return out or ["(no ДВ material of the recipe names this article)"]


def dossier(
    f: dict, export: Path, cache: dict, recipes: dict, mats: Materials, fp: str, seen: dict | None = None
) -> list[str]:
    """One finding's dossier. ``seen``: per batch file, which finding first showed a citing
    provision or a target article; a later one says „same as `<id>`“ instead (ai-review.py
    reads that line and checks quotes against the first one's blocks)."""
    seen = {} if seen is None else seen
    src_act = ps.load_act(export, f["act"], cache)
    tgt_act = ps.load_act(export, f["tgt"]["act"], cache)
    day = f["asOf"]
    ref = next((r for r in src_act["references"] if r["id"] == f["reference"]), None)
    kernel = (ref or {}).get("kernel") or {}
    md = [f"## `{f['id']}`", ""]
    md.append(f"- kind: **{f['kind']}**; tier: {f['tier']}; date (asOf): {day}; broken since: "
              f"{(f.get('brokenSince') or {}).get('date', '—')}")
    md.append(f"- Lean: verdict `{kernel.get('verdict', '—')}`"
              + (f", theorem `{f['proof']['theorem']}`" if f.get("proof") else ", no proof in this export"))
    md.append(f"- fingerprint: `{fp}`; verdicts go to `data/review/ai/{f['act']}.jsonl`")
    md.append(f"- citation: {f['src']['label']} ({src_act['summary']['short']}) → {f['tgt']['label']}"
              f" ({tgt_act['summary']['short'] if tgt_act else f['tgt']['act'] + ', not in the export'})")
    if ref:
        md.append(f"- quote: „{ref['quote']}“")
    if f.get("range"):
        md.append(f"- range member: {f['range']}")
    md.append(f"- explanation: {f['explanation']['bg']}")
    if f.get("timing"):
        md.append(f"- timing: {f['timing']}")
    for an in f.get("anchors") or []:
        md.append(f"- anchor [{an['source']}] {an.get('fact', '')} {an['url']}")
    md.append("")
    su = next((u for u in src_act["units"] if u["slug"] == f["src"]["slug"]), None)
    v = ps.at(su, day) if su else None
    md.append(f"### Citing provision: {f['src']['label']} {src_act['summary']['short']} "
              f"({dv_label(v['cause'].get('dv')) if v else 'no text on that day'})")
    md.append("")
    key = ("cite", f["act"], f["src"]["slug"], day)
    if key in seen:
        md.append(f"- same as `{seen[key]}` above")
    else:
        seen[key] = f["id"]
        md += quote_block(ps.cut((v or {}).get("text") or "(no text)", 3000))
    md.append("")
    if tgt_act is None:
        md += ["### Target", "", "Target act not in the export.", ""]
    else:
        units = {u["slug"]: u for u in tgt_act["units"]}
        top = f["tgt"]["slug"].split("/")[0]
        tu = units.get(f["tgt"]["slug"])
        md.append(f"### Target as rebuilt: {f['tgt']['label']} in {tgt_act['summary']['short']} "
                  f"({tgt_act['summary'].get('curation', 'curated')}), {tgt_act['summary']['title']}")
        md.append("")
        md.append(f"- target unit {'exists' if tu else 'not in the rebuild'}")
        if tu:
            md += ps.history(tu)
        art = units.get(top)
        if art and art is not tu:
            md.append(f"- article {art['label']}:")
            md += ps.history(art)
        if not art:
            near = [s for s in units if s.split("/")[0].rsplit("-", 1)[0] == top.rsplit("-", 1)[0]]
            md.append(f"- no unit {top}; units of that kind: {len(near)}, last ones: {', '.join(near[-6:])}")
        md.append("")
        key = ("tgt", f["tgt"]["act"], top, day)
        if key in seen:
            md += [f"### Article text and ДВ on {top}", "", f"- same as `{seen[key]}` above", ""]
            art = None
        else:
            seen[key] = f["id"]
        if art and (av := ps.at(art, day)):
            md.append(f"#### Article text on {day}, as rebuilt ({dv_label(av['cause'].get('dv'))})")
            md.append("")
            md += quote_block(ps.cut(article_text(units, top, day)))
            md.append("")
        if seen[key] == f["id"]:
            rec = recipes.get(f["tgt"]["act"])
            lbl = art["label"] if art else f["tgt"]["label"].split(",")[0].split(" от ")[0]
            md.append(f"### ДВ on {lbl} {tgt_act['summary']['short']}"
                      + (f" ({len(rec.get('amendments') or [])} amending materials in the recipe)" if rec else " (no recipe)"))
            md.append("")
            if rec:
                gone = {
                    (str(v["cause"]["dv"]["number"]), str(v["cause"]["dv"]["year"]))
                    for u in (tu, art) if u
                    for v in u["versions"]
                    if v["status"] in ("repealed", "voided") and (v["cause"].get("dv") or {}).get("number")
                }
                md += evidence(mats, rec, tgt_act["summary"]["title"], lbl, gone)
                md.append("")
    md.append("### Checklist")
    md.append("")
    md += [c.format(day=day) for c in CHECKLIST]
    md.append("")
    md.append("### Verdict line (fill in, one line, into your batch's .jsonl)")
    md.append("")
    md.append("```json")
    md.append(json.dumps({"id": f["id"], "fingerprint": fp, "verdict": "holds|false|unsettled",
                          "reason": "", "evidence": [{"dv": "ДВ бр. N/YYYY", "quote": ""}],
                          "reviewer": "claude", "date": "YYYY-MM-DD"}, ensure_ascii=False))
    md.append("```")
    md.append("")
    return md


def pool(export: Path, kind: str, review: Path, cache: dict) -> list[tuple[dict, str]]:
    index = json.loads((export / "index.json").read_text("utf-8"))
    auto = {s["slug"] for s in index["acts"] if s.get("curation") == "automatic"}
    verdicts = aireview.load(review) if kind == "unreviewed" else {}

    def units_of(act: str) -> dict | None:
        a = ps.load_act(export, act, cache)
        if a is None:
            return None
        if "_by_slug" not in a:
            a["_by_slug"] = {u["slug"]: u for u in a["units"]}
        return a["_by_slug"]  # type: ignore[no-any-return]

    out: list[tuple[dict, str]] = []
    for s in sorted(x["slug"] for x in index["acts"]):
        for f in (ps.load_act(export, s, cache) or {}).get("findings", []):
            involves = bool({f["src"]["act"], f["tgt"]["act"]} & auto)
            if (kind == "automatic" and not involves) or (kind == "curated" and involves):
                continue
            fp = aireview.finding_fingerprint(f, units_of)
            if kind == "unreviewed" and aireview.current(verdicts.get(s, {}).get(f["id"]), fp):
                continue
            out.append((f, fp))
    return sorted(out, key=lambda x: (x[0]["act"], x[0]["id"]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", type=Path, required=True)
    ap.add_argument("--data", type=Path, required=True, help="work data dir: registry/, raw/, manifests/")
    ap.add_argument("--review", type=Path, default=aireview.review_dir())
    ap.add_argument("--pool", choices=["all", "automatic", "curated", "unreviewed"], default="unreviewed")
    ap.add_argument("--per-file", type=int, default=25)
    ap.add_argument("--max-bytes", type=int, default=150_000, help="a file closes before this size")
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--shards", type=int, default=1)
    ap.add_argument("--live", type=int, default=100, help="at most this many pages fetched live")
    ap.add_argument("--interval", type=float, default=2.5, help="seconds between live requests")
    ap.add_argument("--release", default="")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    cache: dict[str, Any] = {}
    items = pool(a.export, a.pool, a.review, cache)
    recipes = yaml.safe_load((a.data / "registry" / "consolidation.yaml").read_text("utf-8"))["acts"]
    fx = Fetcher(RawStore(a.data / "raw"), a.data / "manifests", PoliteClient(min_interval=a.interval),
                 refetch_missing=True)
    mats = Materials(fx, a.data, a.live)
    # every shard cuts the whole pool the same way (a file closes at --per-file findings or
    # --max-bytes, whichever comes first) and writes its contiguous run of the files
    files: list[list[tuple[dict, str, list[str]]]] = []
    seen: dict = {}
    size = 0
    for f, fp in items:
        if files and len(files[-1]) < a.per_file:
            md = dossier(f, a.export, cache, recipes, mats, fp, seen)
            n = sum(len(x.encode("utf-8")) + 1 for x in md)
            if size + n <= a.max_bytes:
                files[-1].append((f, fp, md))
                size += n
                continue
        seen = {}
        md = dossier(f, a.export, cache, recipes, mats, fp, seen)
        files.append([(f, fp, md)])
        size = sum(len(x.encode("utf-8")) + 1 for x in md)
    lo, hi = a.shard * len(files) // a.shards, (a.shard + 1) * len(files) // a.shards
    print(f"{len(items)} findings in the pool {a.pool}, {len(files)} files; shard {a.shard}: files {lo + 1}–{hi}",
          file=sys.stderr)
    a.out.mkdir(parents=True, exist_ok=True)
    manifest: list[str] = []
    for k in range(lo, hi):
        name = f"batch-{k + 1:04d}.md"
        out = [f"# Dossiers {k + 1} of {len(files)}: {len(files[k])} findings (pool {a.pool}"
               + (f", export {a.release}" if a.release else "") + ")", "",
               "How to review: docs/REVIEW-AI.md. One verdict line per finding; quotes verbatim from "
               "the ДВ blocks below, at most 200 characters, under the issue they come from.", ""]
        for f, fp, md in files[k]:
            out += md
            manifest.append(json.dumps({"file": name, "id": f["id"], "act": f["act"], "fingerprint": fp},
                                       ensure_ascii=False))
        (a.out / name).write_text("\n".join(out) + "\n", "utf-8")
        print(f"{name}: {len(files[k])} dossiers", file=sys.stderr)
    (a.out / f"manifest-{a.shard:02d}.jsonl").write_text("".join(m + "\n" for m in manifest), "utf-8")
    print(f"{a.live - mats.live} pages fetched live", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
