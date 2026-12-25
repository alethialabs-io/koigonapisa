# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from murtvi.cli import app
from murtvi.sources.fetcher import Fetcher
from murtvi.sources.http import PoliteClient
from murtvi.store import Manifest, ManifestEntry, RawStore, utc_now

from .conftest import FIXTURES, fixture_bytes

runner = CliRunner()


class NoNetwork(PoliteClient):
    def request(self, *a, **kw):  # type: ignore[override]
        raise AssertionError("network access in a test")


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    """A data dir whose manifest already lists the fixture URLs (cache hits only)."""
    monkeypatch.setenv("MURTVI_DATA", str(tmp_path))
    (tmp_path / "registry").mkdir()
    from murtvi.config import repo_root

    (tmp_path / "registry" / "acts.yaml").write_bytes(
        (repo_root() / "data" / "registry" / "acts.yaml").read_bytes()
    )
    store = RawStore(tmp_path / "raw")
    for line in (FIXTURES / "SOURCES.jsonl").read_text().splitlines():
        row = json.loads(line)
        data = fixture_bytes(row["file"])
        digest = store.put(data)
        name = row["file"].split("/")[0]
        body = None
        if row["method"] == "POST":
            from murtvi.store import sha256_hex

            body = sha256_hex(b"{}")
        Manifest(tmp_path / "manifests" / f"{name}.jsonl").append(
            ManifestEntry(
                url=row["url"],
                method=row["method"],
                body_sha256=body,
                fetched_at=utc_now(),
                status=200,
                content_type="text/html;charset=utf-8",
                sha256=digest,
                size=len(data),
            )
        )
    monkeypatch.setattr(Fetcher, "client", property(lambda self: NoNetwork()))
    return tmp_path


def test_fetch_commands_are_served_from_the_manifest(data_dir):
    r = runner.invoke(app, ["fetch", "parliament-acts"])
    assert r.exit_code == 0, r.output
    assert len(json.loads(r.stdout)) == 60
    r = runner.invoke(app, ["fetch", "dv-issue", "12700"])
    assert r.exit_code == 0, r.output
    assert json.loads(r.stdout)["materials"][1]["id_mat"] == 246208
    r = runner.invoke(app, ["fetch", "dv-material", "246208"])
    assert r.exit_code == 0 and json.loads(r.stdout)["issue_number"] == 92
    r = runner.invoke(app, ["fetch", "constcourt-index", "--limit", "2"])
    assert r.exit_code == 0 and len(json.loads(r.stdout)) == 2
    assert "cached" in r.stderr


def test_parse_dv_material_json(data_dir):
    r = runner.invoke(app, ["parse", "dv-material", "246208", "--json"])
    assert r.exit_code == 0, r.output
    out = json.loads(r.stdout)
    (act,) = out["acts"]
    assert out["issue"] == {"number": 92, "date": "2026-10-06",
                            "section": "Официален раздел / НАРОДНО СЪБРАНИЕ"}  # fmt: skip
    assert act["kind"] == "zid" and len(act["operations"]) == 14
    # ДВ 06.10.2026: three days 07–09.10, in force 10.10 (ЗНА чл. 40, ал. 1; #31)
    assert act["schemaUnits"][0]["versions"][0]["span"] == {"from": "2026-10-10"}


def test_refs_on_material_and_text(data_dir, tmp_path):
    r = runner.invoke(app, ["refs", str(FIXTURES / "dv/material-246285.html"), "--act", "x"])
    assert r.exit_code == 0, r.output
    lines = [json.loads(x) for x in r.stdout.splitlines()]
    assert len(lines) > 100 and lines[0]["src"]["act"] == "x"
    txt = tmp_path / "t.txt"
    txt.write_text("по чл. 45, ал. 2 от ЗЗД", encoding="utf-8")
    r = runner.invoke(app, ["refs", str(txt)])
    (ref,) = [json.loads(x) for x in r.stdout.splitlines()]
    assert ref["tgt"] == {"act": "zzd", "path": [{"t": "art", "n": 45, "s": 0, "sup": 0},
                          {"t": "para", "n": 2, "s": 0, "sup": 0}], "label": "чл. 45, ал. 2 от ЗЗД",
                          "slug": "chl-45/al-2"}  # fmt: skip
