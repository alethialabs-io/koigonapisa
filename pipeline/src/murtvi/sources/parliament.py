# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""parliament.bg JSON API (adopted laws).

Verified 2026-12-10:

* ``POST /api/v1/fn-acts/1`` with ``{}`` returns the adopted acts of the
  *current* Народно събрание only (60 acts of the 52nd NS); with
  ``{"A_ns_id":{"id":N},"search":1}`` it returns assembly N (335 acts for the
  51st). List items carry ``L_Act_dv_iss``/``L_Act_dv_year`` but **not**
  ``L_Act_dv_ID``; the ДВ join key is only in the detail endpoint.
* ``GET /api/v1/act/{id}`` returns one object with ``L_Act_dv_ID`` (= ДВ issue
  ``idObj``) and the adopted Word-HTML in ``L_ActL_final_body``. ``L_ActL_title``
  is the *bill* title and can differ from the promulgated title.
* ``GET /api/v1/fn-assembly/bg`` lists assemblies (``A_ns_id``, ``A_nsL_value``).
* Responses are ``application/json`` (UTF-8, \\u-escaped).
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from murtvi.sources.fetcher import Fetched, Fetcher

BASE = "https://www.parliament.bg/api/v1"
ACTS_URL = f"{BASE}/fn-acts/1"
ASSEMBLIES_URL = f"{BASE}/fn-assembly/bg"


def act_url(act_id: int) -> str:
    return f"{BASE}/act/{act_id}"


class _Api(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)


def _int_or_none(v: Any) -> Any:
    if isinstance(v, str):
        v = v.strip()
        return int(v) if v.isdigit() else None
    return v


class Assembly(_Api):
    id: int = Field(alias="A_ns_id")
    name: str = Field(alias="A_nsL_value")


class ActListItem(_Api):
    id: int = Field(alias="L_Act_id")
    title: str = Field(alias="L_ActL_final")
    date: str | None = Field(default=None, alias="L_Act_date")
    date2: str | None = Field(default=None, alias="L_Act_date2")
    dv_number: int | None = Field(default=None, alias="L_Act_dv_iss")
    dv_year: int | None = Field(default=None, alias="L_Act_dv_year")
    sign: str | None = Field(default=None, alias="L_Act_sign")

    _norm = field_validator("dv_number", "dv_year", mode="before")(_int_or_none)


class ActDetail(ActListItem):
    dv_id: int | None = Field(default=None, alias="L_Act_dv_ID")
    bill_title: str | None = Field(default=None, alias="L_ActL_title")
    final_body: str | None = Field(default=None, alias="L_ActL_final_body")
    assembly_folder: str | None = Field(default=None, alias="A_ns_folder")

    _norm2 = field_validator("dv_id", mode="before")(_int_or_none)


def acts_request_body(assembly: int | None = None) -> dict[str, Any]:
    return {} if assembly is None else {"A_ns_id": {"id": assembly}, "search": 1}


def parse_assemblies(raw: bytes) -> list[Assembly]:
    return [Assembly.model_validate(x) for x in json.loads(raw)]


def parse_acts(raw: bytes) -> list[ActListItem]:
    data = json.loads(raw)
    if not isinstance(data, list):
        raise ValueError("fn-acts: expected a JSON list")
    return [ActListItem.model_validate(x) for x in data]


def parse_act(raw: bytes) -> ActDetail:
    data = json.loads(raw)
    if isinstance(data, list):  # defensive: some endpoints wrap single objects
        data = data[0]
    return ActDetail.model_validate(data)


def fetch_assemblies(fetcher: Fetcher) -> tuple[Fetched, list[Assembly]]:
    f = fetcher.get(ASSEMBLIES_URL)
    return f, parse_assemblies(f.content)


def fetch_acts(fetcher: Fetcher, assembly: int | None = None) -> tuple[Fetched, list[ActListItem]]:
    f = fetcher.post_json(ACTS_URL, acts_request_body(assembly))
    return f, parse_acts(f.content)


def fetch_act(fetcher: Fetcher, act_id: int) -> tuple[Fetched, ActDetail]:
    f = fetcher.get(act_url(act_id))
    return f, parse_act(f.content)
