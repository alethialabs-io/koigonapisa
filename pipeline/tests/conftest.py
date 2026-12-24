# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from pathlib import Path

import pytest

from murtvi.parse.structure import ParsedAct, parse_structure
from murtvi.refs.registry import Registry, load_registry
from murtvi.sources import dv

FIXTURES = Path(__file__).parent / "fixtures"


def fixture_bytes(rel: str) -> bytes:
    return (FIXTURES / rel).read_bytes()


def material(rel: str) -> dv.Material:
    return dv.parse_material(dv.decode_html(fixture_bytes(rel), "text/html;charset=utf-8"))


def acts_of(rel: str) -> list[ParsedAct]:
    return parse_structure(material(rel).lines)


@pytest.fixture(scope="session")
def registry() -> Registry:
    return load_registry()


@pytest.fixture(scope="session")
def zid_gpk() -> ParsedAct:
    """ЗИД на ГПК, ДВ бр. 92/2026 (idMat 246208)."""
    return acts_of("dv/material-246208.html")[0]


@pytest.fixture(scope="session")
def naredba_iems() -> ParsedAct:
    """Наредба за регистрацията на ИЕПС, ДВ бр. 92/2026 (idMat 246285), 2nd act."""
    return acts_of("dv/material-246285.html")[1]
