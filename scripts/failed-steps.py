# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""The amendment steps not applied, per act, from a scale run's prepare pickles.

    uv run python ../scripts/failed-steps.py --prep scalework/prep [--slugs a,b] [--held]

For each act (``--held``: those with more than 10 % of steps not applied, as
``export.build`` holds them back) prints every failed step: the ДВ issue, the
instruction, the op (kind, targets, quoted words) and the engine's reason; then the
reasons counted over all acts, to show which engine fault costs the most steps.
"""

from __future__ import annotations

import argparse
import pickle
import re
from collections import Counter
from pathlib import Path


def _short(x: object, n: int = 160) -> str:
    s = str(x or "").replace("\n", " ")
    return s if len(s) <= n else s[: n - 1] + "…"


def _dump(prep: Path, out: Path) -> None:
    """Per act: its curation, steps, failed steps not superseded (each with its issue, §,
    op, reason and ДВ text) and superseded ones; for comparing two runs (engine round 6)."""
    import json

    acts: dict[str, dict[str, object]] = {}
    for pk in sorted(prep.glob("*.pkl")):
        with pk.open("rb") as fh:
            for p in pickle.load(fh):  # our own pickles, from our own run
                log = p.c.step_log()
                bad = [s for s in log if not s["ok"] and not s.get("superseded")]
                acts[p.c.slug] = {
                    "curation": p.summary.curation, "steps": len(log), "failed": len(bad),
                    "superseded": sum(1 for s in log if not s["ok"] and s.get("superseded")),
                    "failures": [{"dv": s["dv"], "instruction": s["instruction"],
                                  "kind": s["op"].get("kind"), "reason": str(s["reason"]),
                                  "raw": s["op"].get("raw"), "url": s["url"]} for s in bad],
                }  # fmt: skip
    out.write_text(json.dumps(acts, ensure_ascii=False, indent=0), encoding="utf-8")
    for cur in ("automatic", "curated"):
        sel = [v for v in acts.values() if (v["curation"] == "automatic") == (cur == "automatic")]
        print(f"{cur}: {len(sel)} acts, {sum(int(v['steps']) for v in sel)} steps, "
              f"{sum(int(v['failed']) for v in sel)} failed")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prep", type=Path, required=True)
    ap.add_argument("--slugs", default="")
    ap.add_argument("--held", action="store_true")
    ap.add_argument("--automatic", action="store_true",
                    help="every automatic act with a failed step, and a ranking by count and share")
    ap.add_argument("--raw", action="store_true", help="the ДВ text of every failed step")
    ap.add_argument("--unit", default="", help="also every step on units under this slug")
    ap.add_argument("--json", type=Path, default=None,
                    help="every act's steps and failed steps (not superseded), as JSON, only")
    a = ap.parse_args()
    if a.json is not None:
        _dump(a.prep, a.json)
        return
    want = set(filter(None, a.slugs.split(",")))
    reasons: Counter[str] = Counter()
    ranking: list[tuple[int, int, int, str, str]] = []
    for pk in sorted(a.prep.glob("*.pkl")):
        with pk.open("rb") as fh:
            for p in pickle.load(fh):  # our own pickles, from our own run
                c = p.c
                log = c.step_log()
                bad = [s for s in log if not s["ok"]]
                share = len(bad) / len(log) if log else 0.0
                if want and c.slug not in want:
                    continue
                if a.automatic:
                    if p.summary.curation != "automatic" or not bad:
                        continue
                    sup = sum(1 for s in bad if s.get("superseded"))
                    ranking.append((len(bad), sup, len(log), c.slug, c.short))
                if not want and a.held and share <= 0.10:
                    continue
                if not want and not a.held and not bad:
                    continue
                print(f"\n## {c.slug} ({c.short}): {len(bad)} of {len(log)} not applied")
                print(f"base {c.base.dv.number}/{c.base.dv.year} ({c.base.url}); "
                      f"{len(c.base_act.units)} units in the base")  # fmt: skip
                print(f"recipe: {_short((c.recipe.complete or {}).get('evidence'), 400)}")
                per: Counter[str] = Counter(s["dv"] for s in log)
                badper: Counter[str] = Counter(s["dv"] for s in bad)
                print("steps per issue (failed/all): " + ", ".join(
                    f"{k} {badper[k]}/{v}" for k, v in per.items()))  # fmt: skip
                # materials of the recipe that gave the act no step at all: an amendment
                # read as nothing is a silent miss
                stepped = {g.source.id_mat for g, _ in c.history.steps}
                for e in c.recipe.amendments:
                    if e.get("idMat") and int(e["idMat"]) not in stepped and not e.get("ks"):
                        print(f"no step from https://dv.parliament.bg/DVWeb/showMaterialDV.jsp"
                              f"?idMat={e['idMat']} ({_short(e.get('act'), 120)})")  # fmt: skip
                raws = [st.op.raw for _, st in c.history.steps]
                loose = [u for u in p.units if any(x.t == "sec" and x.zone is None
                                                    for x in u.path)]  # fmt: skip
                if loose:
                    print(f"{len(loose)} units under a § outside any zone:")
                    order = [u.slug for u in p.units]
                    k = order.index(loose[0].slug)
                    for u in p.units[max(0, k - 6) : k + 4]:
                        v = u.versions[0] if u.versions else None
                        txt = (v.text or "") if v else ""
                        print(f"    {u.slug}: {_short(txt, 120)}")
                if a.unit:
                    for s, (_, st) in zip(log, c.history.steps, strict=True):
                        ts = [t.get("slug") or "" for t in s["op"].get("targets") or []]
                        if any(t.startswith(a.unit) for t in ts):
                            print(f"  * {s['dv']} {s['instruction']} {s['op'].get('kind')} "
                                  f"{ts} ok={s['ok']}: {_short(st.op.raw, 300)} … {st.op.raw[-220:]} "
                                  f"({s['url']})")  # fmt: skip
                            for line in st.op.payload or []:
                                print(f"      | {_short(line, 200)}")
                seen_raw: set[str] = set()
                for s, raw in zip(log, raws, strict=True):
                    if s["ok"]:
                        continue
                    op = s["op"]
                    targets = ",".join(t.get("slug") or "?" for t in op.get("targets") or [])
                    words = op.get("old") or op.get("anchor") or ""
                    print(f"- {s['dv']} {s['instruction']} {op.get('kind')} [{targets}] "
                          f"„{_short(words, 60)}“: {_short(s['reason'])}")  # fmt: skip
                    if raw not in seen_raw and (op.get("kind") == "unparsed" or not
                                                op.get("targets") or a.raw):  # fmt: skip
                        seen_raw.add(raw)
                        print(f"    > {_short(raw, 700)} ({s['url']})")
                    reasons[re.sub(r"\d+|„[^“]*“|\S+/\S+", "#", str(s["reason"]))[:90]] += 1
    if ranking:
        print(f"\n## ranking: {sum(r[0] for r in ranking)} failed steps "
              f"({sum(r[1] for r in ranking)} superseded) in {len(ranking)} automatic acts")
        print("| act | failed | superseded | steps | share |")
        print("|---|---|---|---|---|")
        for n, sup, tot, slug, short in sorted(ranking, reverse=True):
            print(f"| {short} ({slug}) | {n} | {sup} | {tot} | {100 * n / tot:.1f} % |")
    print("\n## reasons")
    for r, n in reasons.most_common(60):
        print(f"{n:5} {r}")


if __name__ == "__main__":
    main()
