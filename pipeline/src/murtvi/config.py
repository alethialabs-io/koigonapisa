# SPDX-FileCopyrightText: 2026 Alethia Labs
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


def schema_path() -> Path:
    return repo_root() / "packages" / "schema" / "murtvi.schema.json"
