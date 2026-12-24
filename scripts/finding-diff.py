#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""What changed between two exports, as Markdown for a pull request.

Usage: python3 scripts/finding-diff.py OLD_EXPORT NEW_EXPORT [SLUG ...]

Per act: findings that appeared, findings that healed (gone from the new export), findings
whose tier or kind changed, and provisions with a new version."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def load(export: Path, slug: str) -> dict | None:
    p = export / "acts" / f"{slug}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def line(f: dict) -> str:
    return f"`{f['id']}` {f['src']['label']} → {f['tgt']['label']} ({f['kind']}, {f['tier']})"


def diff(old: dict | None, new: dict) -> list[str]:
    out: list[str] = []
    of = {f["id"]: f for f in (old or {}).get("findings", [])}
    nf = {f["id"]: f for f in new["findings"]}
    added = [nf[i] for i in nf if i not in of]
    healed = [of[i] for i in of if i not in nf]
    moved = [(of[i], nf[i]) for i in nf if i in of and (of[i]["tier"], of[i]["kind"]) != (nf[i]["tier"], nf[i]["kind"])]
    ov = {u["slug"]: len(u["versions"]) for u in (old or {}).get("units", [])}
    changed = [u["label"] for u in new["units"] if len(u["versions"]) != ov.get(u["slug"], 0)]
    out.append(f"**{len(added)}** new · **{len(healed)}** healed · **{len(moved)}** changed · "
               f"**{len(changed)}** provisions with a new version")
    for title, items in (("New findings", added), ("Healed", healed)):
        if items:
            out.append(f"\n{title}:\n" + "\n".join(f"- {line(f)}" for f in items))
    if moved:
        out.append("\nChanged:\n" + "\n".join(f"- {line(b)} (was {a['kind']}, {a['tier']})" for a, b in moved))
    if changed:
        shown = ", ".join(changed[:40]) + (f" and {len(changed) - 40} more" if len(changed) > 40 else "")
        out.append(f"\nProvisions with a new version: {shown}")
    return out


def main(old: Path, new: Path, slugs: list[str]) -> str:
    if not slugs:
        slugs = sorted(p.stem for p in (new / "acts").glob("*.json"))
    parts: list[str] = []
    for slug in slugs:
        n = load(new, slug)
        if n is None:
            continue
        parts.append(f"### {n['summary']['short']} (`{slug}`)\n")
        parts.extend(diff(load(old, slug), n))
        parts.append("")
    return "\n".join(parts)


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    print(main(Path(a[0]), Path(a[1]), a[2:]))
