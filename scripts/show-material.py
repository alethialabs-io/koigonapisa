# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Print the lines of stored ДВ materials (no fetching): ``--data`` with raw/ and manifests/.

    uv run python ../scripts/show-material.py --data DIR 2971 18126:ПРЕХОДНИ
    
``IDMAT:REGEX`` prints only the lines around those matching REGEX (±4)."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from murtvi.sources import dv
from murtvi.sources.fetcher import Fetcher
from murtvi.store import RawStore


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("mats", nargs="+")
    ap.add_argument("--units", action="store_true", help="Also the parsed units and their quotes.")
    a = ap.parse_args()
    fx = Fetcher(RawStore(a.data / "raw"), a.data / "manifests")
    for spec in a.mats:
        mat, _, pat = spec.partition(":")
        got = fx.cached("GET", dv.material_url(int(mat)))
        print(f"\n## idMat {mat}")
        if got is None:
            print("not stored")
            continue
        lines = dv.parse_material(dv.decode_html(got.content, got.content_type)).lines
        keep = set(range(len(lines)))
        if pat:
            hits = [i for i, x in enumerate(lines) if re.search(pat, x, re.IGNORECASE)]
            keep = {j for i in hits for j in range(i - 4, i + 5)}
        for i, x in enumerate(lines):
            if i in keep:
                print(f"{i:4} {x[:300] if not pat else repr(x[:1500])}")
        if a.units:
            from murtvi.parse.structure import parse_structure  # noqa: PLC0415

            for act in parse_structure(lines):
                for u in act.units:
                    if u.quoted:
                        print(f"  {u.slug}: {len(u.quoted)} quoted, last {u.quoted[-1][:60]!r}")


if __name__ == "__main__":
    main()
