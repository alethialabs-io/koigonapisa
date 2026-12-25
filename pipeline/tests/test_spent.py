# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""References in a spent amending § (decision of 20.12.2026): kept, never judged."""

from __future__ import annotations

from murtvi.certify import lean
from murtvi.export.build import consolidate_sources, finish_act, prepare_act, totals
from murtvi.export.spent import amends_only
from murtvi.refs.registry import Registry
from tests.test_timeline_export import BASE, TITLE, ZID, src

#: a § that amends another act and does nothing else
AMENDING = [
    "ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
    "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен вестник“.",
    "§ 2. В Закона за измислените неща (обн., ДВ, бр. 1 от 2000 г.) се правят следните изменения:",
    "1. В чл. 1, ал. 3 думата „ежегодно“ се заличава.",
    "2. В чл. 2 думите „7 дни“ се заменят с „10 дни“.",
]


#: ЗНЦАН ПЗР § 3 (ДВ бр. 113/1999; precision sample 11, 2 false findings into ЗВО): a change
#: of words whose points name the acts, here the act's own title so that the citations resolve
WORDS = [
    "ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
    "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен вестник“.",
    "§ 2. Думите „Комисията“ се заменят с „Агенцията“:",
    "1. в чл. 1, ал. 3 от Закона за примерните препратки (обн., ДВ, бр. 12 от 2019 г.);",
    "2. в чл. 2 от Закона за примерните препратки (обн., ДВ, бр. 12 от 2019 г.).",
]


def _base(extra: list[str]) -> list[str]:
    k = BASE.index("ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА")
    return [*BASE[:k], *extra, *BASE[k + 2 :]]


def _act(registry: Registry, extra: list[str]):  # type: ignore[no-untyped-def]
    """The act, with the citation of чл. 1, ал. 3 that chl-2 makes also made by every point
    of a § in the ЗР: so ЗНЦАН's points cite ЗВО, an act of the corpus."""
    zid_title = "Закон за изменение и допълнение на Закона за примерните препратки"
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), _base(extra)),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", zid_title), ZID)],
    )  # fmt: skip
    p = prepare_act(c, registry, "2026-12-10")
    model = next(r for r in p.refs if r.src.slug == "chl-2")
    for u in p.units:
        if u.slug.startswith("zr/par-2/"):
            p.refs.append(model.model_copy(update={
                "id": f"zpp-{u.slug.replace('/', '-')}--r1",
                "src": model.src.model_copy(update={"path": u.path, "slug": u.slug}),
            }))  # fmt: skip
    corpus = lean.build_corpus([p.act()])
    return p, finish_act(p, "2026-12-10", corpus=corpus)


def test_an_amending_paragraph_is_recognised():
    assert amends_only(AMENDING[2].removeprefix("§ 2. "))
    assert amends_only(
        "В Закона за измислените неща (обн., ДВ, бр. 1 от 2000 г.) в чл. 5 думите „а“ се "
        "заменят с „б“."
    )
    # a § that governs: a deadline, an entry into force, a transitional rule
    assert not amends_only("Законът влиза в сила от деня на обнародването му.")
    assert not amends_only(
        "В срок до три месеца от влизането в сила на този закон Министерският съвет приема "
        "наредбата по чл. 5 от Закона за измислените неща (обн., ДВ, бр. 1 от 2000 г.)."
    )
    assert not amends_only(
        "Започналите производства по Закона за измислените неща (обн., ДВ, бр. 1 от 2000 г.) "
        "се довършват по досегашния ред."
    )


def test_references_in_a_spent_amending_paragraph_are_not_findings(registry: Registry):
    """The points of a spent amending § cite units as they stood when it took effect; once
    the ЗИД makes ал. 3 ал. 4, chl-2's „по чл. 1, ал. 3“ is misdirected, theirs are not
    judged."""
    for extra in (WORDS, AMENDING):
        _spent_case(registry, extra)


def _spent_case(registry: Registry, extra: list[str]) -> None:
    p, act = _act(registry, extra)
    spent = [r for r in p.refs if r.src.slug.startswith("zr/par-2")]
    assert spent, "the § cites units"
    assert not [f for f in act.findings if f.src.slug.startswith("zr/par-2")]
    # chl-2's own „по чл. 1, ал. 3“ is still judged
    assert [f for f in act.findings if f.src.slug == "chl-2"]
    cov = act.summary.coverage
    assert cov is not None and cov.spent == len([r for r in spent if r.tgt.act == "zpp"])
    assert cov.extracted == cov.inScope + cov.outside + cov.wholeAct + (cov.spent or 0)
    assert totals([act.summary]).spent == cov.spent


def test_a_paragraph_that_governs_stays_checked(registry: Registry):
    governs = [
        "ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
        "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен вестник“.",
        "§ 2. Мерките по чл. 1, ал. 3 се прилагат и за започналите производства.",
    ]
    _, act = _act(registry, governs)
    assert [f for f in act.findings if f.src.slug == "zr/par-2"]
    assert act.summary.coverage is not None and not act.summary.coverage.spent
