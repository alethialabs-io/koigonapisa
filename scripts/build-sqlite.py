# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Build a SQLite file of the export (#57): acts, units, versions, references, findings.

Usage: python3 scripts/build-sqlite.py [data/export] [dist/murtvichlenove.sqlite]

Standard library only. Every row keeps the export's own ids and JSON for nested fields, so the
file answers SQL questions without losing anything the JSON export has. Deterministic: the same
export gives the same rows in the same order.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE acts (
  slug TEXT PRIMARY KEY, kind TEXT, title TEXT NOT NULL, short TEXT NOT NULL, status TEXT,
  promulgated_year INTEGER, promulgated_number INTEGER, promulgated_date TEXT,
  last_amended_date TEXT, consolidation TEXT, summary_json TEXT NOT NULL);
CREATE TABLE units (
  act TEXT NOT NULL REFERENCES acts(slug), slug TEXT NOT NULL, label TEXT NOT NULL,
  heading TEXT, parent TEXT, ord INTEGER NOT NULL, path_json TEXT NOT NULL,
  PRIMARY KEY (act, slug));
CREATE TABLE versions (
  act TEXT NOT NULL, unit TEXT NOT NULL, ord INTEGER NOT NULL,
  valid_from TEXT NOT NULL, valid_to TEXT, status TEXT NOT NULL, text TEXT,
  cause_type TEXT, dv_year INTEGER, dv_number INTEGER, dv_date TEXT, by_label TEXT,
  consolidation TEXT, version_json TEXT NOT NULL,
  PRIMARY KEY (act, unit, ord), FOREIGN KEY (act, unit) REFERENCES units(act, slug));
CREATE TABLE refs (
  id TEXT PRIMARY KEY, src_act TEXT NOT NULL, src_unit TEXT NOT NULL, tgt_act TEXT NOT NULL,
  tgt_unit TEXT NOT NULL, tgt_label TEXT, kind TEXT, quote TEXT,
  live_from TEXT, live_to TEXT, reference_json TEXT NOT NULL);
CREATE TABLE findings (
  id TEXT PRIMARY KEY, act TEXT NOT NULL, reference TEXT, kind TEXT NOT NULL, tier TEXT NOT NULL,
  src_unit TEXT, src_label TEXT, tgt_act TEXT, tgt_unit TEXT, tgt_label TEXT,
  broken_since TEXT, explanation_bg TEXT, explanation_en TEXT, finding_json TEXT NOT NULL);
CREATE INDEX versions_by_day ON versions (act, unit, valid_from);
CREATE INDEX refs_by_target ON refs (tgt_act, tgt_unit);
CREATE INDEX findings_by_kind ON findings (kind, tier);
"""


def dump(v: object) -> str:
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def main(src: Path, out: Path) -> None:
    index = json.loads((src / "index.json").read_text("utf-8"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)
    db = sqlite3.connect(out)
    db.executescript(SCHEMA)
    db.executemany(
        "INSERT INTO meta VALUES (?, ?)",
        [("asOf", index["asOf"]), ("generatedAt", index["generatedAt"]), ("demo", str(index["demo"]).lower()),
         ("license", "CC0-1.0"), ("source", "https://github.com/alethialabs-io/murtvichlenove")],
    )
    for summary in index["acts"]:
        act = json.loads((src / "acts" / f"{summary['slug']}.json").read_text("utf-8"))
        s = act["summary"]
        p = s.get("promulgated") or {}
        db.execute(
            "INSERT INTO acts VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (s["slug"], s.get("kind"), s["title"], s["short"], s.get("status"), p.get("year"), p.get("number"),
             p.get("date"), (s.get("lastAmended") or {}).get("date"), s.get("consolidation"), dump(s)),
        )
        for i, u in enumerate(act["units"]):
            db.execute(
                "INSERT INTO units VALUES (?,?,?,?,?,?,?)",
                (s["slug"], u["slug"], u["label"], u.get("heading"), u.get("parent"), i, dump(u["path"])),
            )
            for j, v in enumerate(u["versions"]):
                c = v.get("cause") or {}
                dv = c.get("dv") or {}
                db.execute(
                    "INSERT INTO versions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (s["slug"], u["slug"], j, v["span"]["from"], v["span"].get("to"), v["status"], v.get("text"),
                     c.get("type"), dv.get("year"), dv.get("number"), dv.get("date"), (c.get("by") or {}).get("label"),
                     v.get("consolidation"), dump(v)),
                )
        for r in act["references"]:
            db.execute(
                "INSERT INTO refs VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (r["id"], r["src"]["act"], r["src"]["slug"], r["tgt"]["act"], r["tgt"]["slug"], r["tgt"].get("label"),
                 r.get("kind"), r.get("quote"), (r.get("live") or {}).get("from"), (r.get("live") or {}).get("to"), dump(r)),
            )
        for f in act["findings"]:
            bs = f.get("brokenSince") or {}
            ex = f.get("explanation") or {}
            db.execute(
                "INSERT INTO findings VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (f["id"], f["act"], f.get("reference"), f["kind"], f["tier"], f["src"]["slug"], f["src"]["label"],
                 f["tgt"]["act"], f["tgt"]["slug"], f["tgt"]["label"], bs.get("date"), ex.get("bg"), ex.get("en"), dump(f)),
            )
    db.commit()
    db.execute("VACUUM")
    db.close()


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[0] if args else "data/export"), Path(args[1] if len(args) > 1 else "dist/murtvichlenove.sqlite"))
