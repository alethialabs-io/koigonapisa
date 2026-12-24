# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Lettered ranges („чл. 388с – 388ч“) resolved against the act's units (#33)."""

from __future__ import annotations

from murtvi.export.build import consolidate_sources
from murtvi.legal.paths import parse_slug, path_slug
from murtvi.model import DvIssue
from murtvi.refs.extract import extract_refs
from murtvi.refs.registry import Registry
from murtvi.timeline import Source

TITLE = "Закон за примерните препратки"
ZID = "Закон за изменение и допълнение на Закона за примерните препратки"


def src(sid: str, number: int, date: str, title: str = TITLE) -> Source:
    return Source(id=sid, title=title, short="ЗПП", dv=DvIssue(year=int(date[:4]),
                  number=number, date=date), url="u", sha256="0" * 64, id_mat=0)  # fmt: skip


def test_a_lettered_range_repeals_every_unit_between_its_ends() -> None:
    base = ["ЗАКОН", "за примерните препратки", "Чл. 5. Пет.", "Чл. 5а. А.", "Чл. 5б. Б.",
            "Чл. 5в. В.", "Чл. 5г. Г.", "Чл. 6. Шест.", "Чл. 6а. Шест а.", "Чл. 7. Седем.",
            "Чл. 8. Осем.", "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен "
            "вестник“."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "(обн., ДВ, бр. 12 от 2019 г.)",
           "§ 1. Членове 5а – 5в се отменят.",  # within one number
           "§ 2. Членове 6а – 7 се отменят.",  # across numbers
           "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 3. Законът влиза в сила от 1 юли 2023 г.",
           "Законът е приет от 49-ото Народно събрание на 1 юни 2023 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), base),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", ZID), zid)],
    )  # fmt: skip
    status = {s: v[-1].status for s, v in c.history.versions.items() if s.startswith("chl-")}
    assert [s for s, st in status.items() if st == "repealed"] == [
        "chl-5a", "chl-5b", "chl-5v", "chl-6a", "chl-7"]  # fmt: skip


def test_a_lettered_range_in_a_reference_names_the_acts_units(registry: Registry) -> None:
    units = {"chl-5", "chl-5a", "chl-5b", "chl-5v", "chl-6", "chl-6a", "chl-7"}
    refs = extract_refs("по чл. 5а – 5в и чл. 5б – 6а", act="zpp", src=parse_slug("chl-9"),
                        registry=registry, exists=lambda p: path_slug(p) in units)  # fmt: skip
    assert [path_slug(r.path) for r in refs] == [
        "chl-5a", "chl-5b", "chl-5v", "chl-5b", "chl-5v", "chl-6", "chl-6a"]  # fmt: skip
    # without the act's units: the ends only, never letters made up from the alphabet
    refs = extract_refs("по чл. 5а – 5в", act="zpp", src=parse_slug("chl-9"), registry=registry)
    assert [path_slug(r.path) for r in refs] == ["chl-5a", "chl-5v"]


def test_a_lettered_range_leaves_out_units_already_repealed() -> None:
    # НПК: ДВ бр. 42/2015 repeals чл. 411г; бр. 32/2022 repeals „глава тридесет и първа
    # „а“ с чл. 411а – чл. 411е“
    base = ["ЗАКОН", "за примерните препратки", "Чл. 5. Пет.", "Чл. 5а. А.", "Чл. 5б. Б.",
            "Чл. 5в. В.", "Чл. 6. Шест.", "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен "
            "вестник“."]  # fmt: skip
    zid1 = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
            "(обн., ДВ, бр. 12 от 2019 г.)", "§ 1. Член 5б се отменя.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 2. Законът влиза в сила от 1 юли 2021 г.",
            "Законът е приет от 49-ото Народно събрание на 1 юни 2021 г."]  # fmt: skip
    zid2 = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
            "(обн., ДВ, бр. 12 от 2019 г.)", "§ 1. Членове 5а – 5в се отменят.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 2. Законът влиза в сила от 1 юли 2023 г.",
            "Законът е приет от 49-ото Народно събрание на 1 юни 2023 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), base),
        amendments=[(src("zid-zpp-2021-40", 40, "2021-06-20", ZID), zid1),
                    (src("zid-zpp-2023-50", 50, "2023-06-20", ZID), zid2)],
    )  # fmt: skip
    assert all(s.ok for _, s in c.history.steps), [s.reason for _, s in c.history.steps]
    assert c.history.versions["chl-5v"][-1].status == "repealed"
