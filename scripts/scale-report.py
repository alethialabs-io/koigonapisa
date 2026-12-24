#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Per act of an export: units, references, amendment steps, failed steps, findings by kind
and tier, and whether it is published (docs/SCALE.md). Markdown on stdout, JSON to a file.

    scale-report.py <export dir> <report.json> [--registry data/registry/acts.yaml]
"""

import argparse
import json
from collections import Counter
from pathlib import Path


def curation_of(registry: Path | None) -> dict[str, str]:
    if registry is None or not registry.exists():
        return {}
    import yaml  # noqa: PLC0415

    acts = yaml.safe_load(registry.read_text(encoding="utf-8"))["acts"]
    return {a["slug"]: a.get("curation", "curated") for a in acts}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("export", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--registry", type=Path)
    args = ap.parse_args()
    cur = curation_of(args.registry)
    index = json.loads((args.export / "index.json").read_text(encoding="utf-8"))
    held = {h["slug"]: h for h in index.get("heldBack") or [] if h.get("slug")}
    rows = []
    for p in sorted((args.export / "acts").glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        s = d["summary"]
        cov = s.get("coverage") or {}
        steps, failed = cov.get("steps", 0), cov.get("failedSteps", 0)
        rows.append({
            "slug": s["slug"],
            "short": s["short"],
            "curation": s.get("curation") or cur.get(s["slug"], "curated"),
            "units": len(d["units"]),
            "references": len(d["references"]),
            "inScope": cov.get("inScope"),
            "steps": steps,
            "failedSteps": failed,
            "failedPct": round(100 * failed / steps, 1) if steps else 0.0,
            "findings": dict(Counter(f"{f['kind']}/{f['tier']}" for f in d["findings"])),
            "byTier": dict(Counter(f["tier"] for f in d["findings"])),
            "checked": (s.get("kernel") or {}).get("checked"),
            "heldBack": held.get(s["slug"], {}).get("reason"),
        })  # fmt: skip
    rows.sort(key=lambda r: (r["curation"] != "curated", r["slug"]))
    args.out.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("| act | curation | units | refs | steps | failed % | findings | held back |")
    print("|---|---|---:|---:|---:|---:|---|---|")
    for r in rows:
        f = ", ".join(f"{k} {n}" for k, n in sorted(r["findings"].items())) or "—"
        print(f"| {r['short']} ({r['slug']}) | {r['curation']} | {r['units']} | "
              f"{r['references']} | {r['steps']} | {r['failedPct']} | {f} | "
              f"{r['heldBack'] or ''} |")  # fmt: skip
    tot: Counter[str] = Counter()
    for r in rows:
        tot[r["curation"]] += 1
    print(f"\n{len(rows)} acts published: {dict(tot)}")
    why = Counter(h["reason"] for h in index.get("heldBack") or [])
    print(f"held back or not built: {sum(why.values())} {dict(why)}")
    for h in index.get("heldBack") or []:
        if h.get("slug"):
            print(f"- {h['short']} ({h['slug']}): {h['reason']}: {h.get('detail', '')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
