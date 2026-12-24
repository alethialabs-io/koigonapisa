# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Live smoke tests against the official sources. Skipped by default; run with
``uv run pytest -m live``. Each test makes at most 2–3 polite requests."""

from __future__ import annotations

import pytest

from murtvi.sources import constcourt, dv, parliament
from murtvi.sources.fetcher import Fetcher
from murtvi.store import RawStore

pytestmark = pytest.mark.live


@pytest.fixture
def fetcher(tmp_path):
    return Fetcher(RawStore(tmp_path / "raw"), tmp_path / "manifests")


def test_parliament_act_join_key(fetcher):
    _, act = parliament.fetch_act(fetcher, 167503)
    assert act.dv_id == 12700


def test_dv_material(fetcher):
    _, mat = dv.fetch_material(fetcher, 246208)
    assert mat.issue_number == 92


def test_constcourt_act(fetcher):
    _, act = constcourt.fetch_act(fetcher, 10473)
    assert act.dispositive and act.dispositive.startswith("ОБЯВЯВА")
