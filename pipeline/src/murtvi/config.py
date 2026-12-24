# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Locations of repo-level data directories.

``MURTVI_DATA`` overrides the data directory (default: ``<repo>/data``).
"""

from __future__ import annotations

import os
from pathlib import Path


def repo_root() -> Path:
    """The monorepo root: the nearest ancestor holding ``pipeline/`` and ``data/``."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "pipeline").is_dir() and (parent / "data").is_dir():
            return parent
    return Path.cwd()


def data_dir() -> Path:
    env = os.environ.get("MURTVI_DATA")
    return Path(env) if env else repo_root() / "data"


def raw_dir() -> Path:
    return data_dir() / "raw"


def manifests_dir() -> Path:
    return data_dir() / "manifests"


def registry_path() -> Path:
    return data_dir() / "registry" / "acts.yaml"


def pinned_as_of() -> str | None:
    """The day the published export judges on (``asOf`` of ``data/export.json``, the pointer
    to the certified export): the default day of every new export. The day moves only when a
    run is given another one (docs/SCALE.md, „as_of move (runbook)“); a run that names no day
    keeps the published one, never today's. ``None`` without a pointer."""
    import json  # noqa: PLC0415

    for d in (data_dir(), repo_root() / "data"):
        f = d / "export.json"
        if f.is_file():
            day = json.loads(f.read_text(encoding="utf-8")).get("asOf")
            if day:
                return str(day)
    return None


def default_as_of() -> str:
    """:func:`pinned_as_of`, else today (a checkout with no published export)."""
    import datetime as dt  # noqa: PLC0415

    return pinned_as_of() or dt.date.today().isoformat()


def schema_path() -> Path:
    return repo_root() / "packages" / "schema" / "murtvi.schema.json"
