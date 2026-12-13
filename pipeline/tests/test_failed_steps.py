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
