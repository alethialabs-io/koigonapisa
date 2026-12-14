# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Lay out a data release for the Hugging Face Hub (#57).

    python scripts/hf-dataset.py <koigonapisa-TAG.sqlite.gz> <DATASET.md> <tag> <out dir>

Writes <out>/README.md (the dataset card with Hub metadata), <out>/data/<table>.parquet for the
Dataset Viewer, while the workflow puts the release files under <out>/releases/<tag>/. Needs pyarrow.
"""

import gzip
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

TABLES = ["findings", "refs", "units", "versions", "acts"]


def main(sqlite_gz: str, card: str, tag: str, out: str) -> None:
    dest = Path(out)
    (dest / "data").mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "k.sqlite"
        with gzip.open(sqlite_gz, "rb") as src, db.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        con = sqlite3.connect(db)
        meta = dict(con.execute("SELECT key, value FROM meta"))
        for t in TABLES:
            cur = con.execute(f"SELECT * FROM {t}")  # noqa: S608 (fixed table names)
            cols = [d[0] for d in cur.description]
            rows = cur.fetchall()
            table = pa.table({c: [r[i] for r in rows] for i, c in enumerate(cols)})
            pq.write_table(table, dest / "data" / f"{t}.parquet", compression="zstd")
            print(t, len(rows))
        con.close()
    configs = "\n".join(
        f"- config_name: {t}\n  data_files: data/{t}.parquet" + ("\n  default: true" if t == "findings" else "")
        for t in TABLES
    )
    front = f"""---
license: cc0-1.0
language:
- bg
pretty_name: "koigonapisa.bg: Bulgarian law, point in time, with Lean-checked cross-references"
tags:
- legal
- law
- bulgaria
- formal-verification
- lean4
size_categories:
- 100K<n<1M
configs:
{configs}
---

> Release **{tag}**, data as of {meta.get("asOf", "?")}. Source of truth and every earlier release:
> https://github.com/alethialabs-io/koigonapisa/releases. The original release files
> (JSON export, SQLite, sources, SHA256SUMS) are under `releases/{tag}/`.

"""
    body = Path(card).read_text(encoding="utf-8")
    if body.startswith("<!--"):
        body = body.split("-->", 1)[1].lstrip()  # drop the REUSE header
    (dest / "README.md").write_text(front + body, encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:5])
