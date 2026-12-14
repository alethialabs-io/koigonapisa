# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Failed ЗДвП steps from the decree-check review (#118)."""

from __future__ import annotations

from murtvi.export.build import consolidate_sources
from murtvi.model import DvIssue
from murtvi.timeline import Source

TITLE = "Закон за примерните препратки"
ZID = "Закон за изменение и допълнение на Закона за примерните препратки"


def src(sid: str, number: int, date: str, title: str = TITLE) -> Source:
    return Source(id=sid, title=title, short="ЗПП", dv=DvIssue(year=int(date[:4]),
                  number=number, date=date), url="u", sha256="0" * 64, id_mat=0)  # fmt: skip


def test_an_articled_anchor_and_quotes_placed_otherwise() -> None:
    base = ["ЗАКОН", "за примерните препратки",
            # ЗДвП чл. 190, ал. 3 and чл. 183, ал. 1, т. 1
            "Чл. 1. Глобата се заплаща от влизането в сила на наказателното постановление или "
            "съдебното решение.",
            "Чл. 2. (1) Глоба се налага на водач, който:",
            "1. не носи документите – свидетелство за управление, документ за сключена "
            "застраховка „Гражданска отговорност на автомобилистите“;",
            "2. друго.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен "
            "вестник“."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "(обн., ДВ, бр. 12 от 2019 г.)",
           # ДВ бр. 101/2016, § 38: the anchor without the article
           "§ 1. В чл. 1 след думите „наказателно постановление“ се поставя запетая и се "
           "добавя „електронен фиш“.",
           # ДВ бр. 51/2007, § 56, т. 1, б. „а“: the inner quote closes elsewhere
           "§ 2. В чл. 2, ал. 1, т. 1 думите „, документ за сключена застраховка „Гражданска "
           "отговорност“ на автомобилистите“ се заличават.",
           "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 3. Законът влиза в сила от 1 юли 2023 г.",
           "Законът е приет от 49-ото Народно събрание на 1 юни 2023 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), base),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", ZID), zid)],
    )  # fmt: skip
    assert all(s.ok for _, s in c.history.steps), [s.reason for _, s in c.history.steps]
    text = {s: v[-1].node.text for s, v in c.history.versions.items()}
    assert text["chl-1"] == ("Глобата се заплаща от влизането в сила на наказателното "
                             "постановление, електронен фиш или съдебното решение.")  # fmt: skip
    assert text["chl-2/al-1/t-1"] == "не носи документите – свидетелство за управление;"


def test_unit_symbols_after_a_number_and_a_list_item_after_its_comma() -> None:
    base = ["ЗАКОН", "за примерните препратки",
            "Чл. 1. (1) Скоростта е 50 км/ч, а обемът – 350 куб. см.",
            "(2) Глоба се налага по т. 1 на водач с товар над 3 т.",
            # ЗДвП чл. 183, ал. 1, т. 1
            "Чл. 2. Водач не носи документите – свидетелство за управление, свидетелство за "
            "регистрация.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен "
            "вестник“."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "(обн., ДВ, бр. 12 от 2019 г.)",
           # ДВ бр. 54/2010, § 34
           "§ 1. Навсякъде в закона означенията на единиците за измерване „км/ч“, „куб. см“ и "
           "„т“ се заменят съответно с „km/h“, „cm3“ и „t“.",
           # ДВ бр. 51/2007, § 56: words ending with "и" join the next item
           "§ 2. В чл. 2 след думите „свидетелство за управление“ се добавя „контролен талон "
           "и“.",
           "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 3. Законът влиза в сила от 1 юли 2023 г.",
           "Законът е приет от 49-ото Народно събрание на 1 юни 2023 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), base),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", ZID), zid)],
    )  # fmt: skip
    text = {s: v[-1].node.text for s, v in c.history.versions.items()}
    assert text["chl-1/al-1"] == "Скоростта е 50 km/h, а обемът – 350 cm3."
    assert text["chl-1/al-2"] == "Глоба се налага по т. 1 на водач с товар над 3 t."
    assert text["chl-2"] == ("Водач не носи документите – свидетелство за управление, контролен "
                             "талон и свидетелство за регистрация.")  # fmt: skip


def test_an_articles_heading_goes_with_it_when_an_insertion_is_split() -> None:
    # ДВ бр. 66/2023, § 14, т. 10 (ДОПК глава 21а): the heading of чл. 182а
    from murtvi.amend.instructions import ops_for_act, split_instructions
    from murtvi.export.build import split_by_clauses

    lines = ["ЗАКОН", "за държавния бюджет за 2023 г.", "Преходни и заключителни разпоредби",
             "§ 14. В Закона за проба (обн., ДВ, бр. 1 от 2000 г.) се правят следните "
             "изменения:",
             "1. Създава се глава втора „а“ с чл. 10а и 10б:", "„Глава втора „а“", "ПЛАЩАНИЯ",
             "Уведомление за договор", "Чл. 10а. Първи.", "Уведомление за плащане",
             "Чл. 10б. Втори.“",
             "§ 46. Законът влиза в сила от 1 януари 2023 г., с изключение на:",
             "1. параграф 14, т. 1 относно чл. 10б, който влиза в сила от 1 юли "
             "2023 г."]  # fmt: skip
    located, clauses = ops_for_act(split_instructions(lines), own=False, target_title="Закон "
                                   "за проба", target_genitive="Закона за проба")  # fmt: skip
    got = split_by_clauses(located, [c.op for c in clauses], "2023-01-01")
    pieces = {tuple(t[-1].n for t in x.op.targets): x.op.payload for x in got}
    b = next(p for p in pieces.values() if any("Чл. 10б." in x for x in p))
    assert b[0] == "Уведомление за плащане"
    rest = next(p for p in pieces.values() if any("Чл. 10а." in x for x in p))
    assert "Уведомление за плащане" not in rest and "Уведомление за договор" in rest
