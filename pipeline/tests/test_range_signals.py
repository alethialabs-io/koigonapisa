# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""A defect strictly inside a range whose other members still work is a signal (METHODOLOGY §4).
Endpoints and enumerated units are named in the text and keep their tier."""

from murtvi.config import repo_root
from murtvi.export.build import _range_interior, _range_members_as_signals
from murtvi.model import Act


def _act(slug: str) -> Act:
    p = repo_root() / "data" / "export" / "acts" / f"{slug}.json"
    return Act.model_validate_json(p.read_text(encoding="utf-8"))


def _tiers(slug: str) -> dict[str, str]:
    a = _act(slug)
    probable = [f.model_copy(update={"tier": "probable"}) for f in a.findings]
    return {f.id: f.tier for f in _range_members_as_signals(probable, a.references)}


def test_interior_of_a_range() -> None:
    assert ("para", 2, 0, 0) in _range_interior("по чл. 164, ал. 1 – 7")
    assert ("para", 1, 0, 0) not in _range_interior("по чл. 164, ал. 1 – 7")
    assert ("para", 7, 0, 0) not in _range_interior("по чл. 164, ал. 1 – 7")
    assert ("letter", 5, 0, 0) in _range_interior("по букви „а“ – „ж“")
    assert _range_interior("по реда на чл. 78 и 78а") == set()
    assert ("para", 13, 0, 0) not in _range_interior("чл. 189, ал. 1 – 3 и ал. 13 – 16")


def test_real_findings() -> None:
    zdvp, gpk, sk, zsv = _tiers("zdvp"), _tiers("gpk"), _tiers("sk"), _tiers("zsv")
    assert zdvp["zdvp-chl-171-t-1-b-z--r5"] == "signal"  # б. „д“ inside „а“ – „ж“
    assert zdvp["zdvp-chl-189e-al-13--r4"] == "probable"  # ал. 13 begins „ал. 13 – 16“
    assert gpk["gpk-chl-329-al-2--r3"] == "probable"  # „чл. 78 и 78а“: enumerated
    assert sk["sk-chl-106-al-1-t-1--r7"] == "probable"  # named in an enumeration
    assert zsv["zsv-chl-175b-al-2-t-2--r5"] == "signal"  # т. 5 inside „т. 3 – 6“
    assert zsv["zsv-chl-175b-al-2-t-2--r6"] == "probable"  # т. 6 is the endpoint
