# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: AGPL-3.0-only

from murtvi import watch
from murtvi.sources import dv

from .conftest import fixture_bytes

ZDVP = watch.Tracked("zdvp", "ЗДвП", "Закона за движението по пътищата")
GPK = watch.Tracked("gpk", "ГПК", "Гражданския процесуален кодекс")


def test_title_names_the_amended_act() -> None:
    t = "Закон за изменение и допълнение на Закона за движението по пътищата"
    assert watch.title_hits(t, [ZDVP, GPK]) == [ZDVP]
    assert watch.title_hits(
        "Закон за изменение на Гражданския  процесуален кодекс", [ZDVP, GPK]
    ) == [GPK]
    assert watch.title_hits("Закон за местните данъци и такси", [ZDVP, GPK]) == []


ZDDS = watch.Tracked("zdds", "ЗДДС", "Закона за данък върху добавената стойност")
PPZDDS = watch.Tracked(
    "ppzdds", "ППЗДДС", "Правилника за прилагане на Закона за данък върху добавената стойност"
)


def test_a_law_named_inside_its_pravilnik_is_not_amended() -> None:
    # ДВ idObj=12799 (23.12.2026), idMat=248680: amends ППЗДДС; ЗДДС is not amended (#203)
    t = (
        "Правилник за изменение и допълнение на Правилника за прилагане на Закона за данък"
        " върху добавената стойност"
    )
    assert watch.title_hits(t, [ZDDS, PPZDDS]) == [PPZDDS]
    # the правилник not tracked: the law is still only the object of its name
    assert watch.title_hits(t, [ZDDS]) == []
    # the law amended alongside its правилник is still the law's hit
    both = (
        "Закон за изменение на Закона за данък върху добавената стойност и на Правилника за"
        " прилагане на Закона за данък върху добавената стойност"
    )
    assert watch.title_hits(both, [ZDDS, PPZDDS]) == [ZDDS, PPZDDS]


def test_new_issues_leave_out_known_ones() -> None:
    items = dv.parse_rss(fixture_bytes("dv/rss_newspaper.xml"))
    ids = {i.id_obj for i in items if i.id_obj}
    assert ids
    assert watch.new_issues(items, set()).keys() == ids
    assert watch.new_issues(items, ids) == {}


def test_known_issues_reads_every_recipe_shape() -> None:
    recipes = {
        "a": {
            "base": {"idMat": 1, "idObj": 10},
            "amendments": [{"idObj": 11}, {"pdf": {"idObj": 12}}],
        },
        "b": {"base": {"pdf": {"idObj": 13}}, "amendments": []},
    }
    assert watch.known_issues(recipes) == {10, 11, 12, 13}


def test_report_markdown() -> None:
    r = watch.IssueReport(
        12761,
        "2026-12-08",
        30,
        [watch.Hit("zdvp", 12761, 5, "Народно събрание", "Закон за … ", "text")],
    )
    md = watch.report_markdown([r])
    assert "idObj=12761" in md and "**zdvp**" in md and "transitional provisions" in md
    assert watch.report_markdown([]).startswith("No new ДВ issue")
