# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Laws promulgated before ДВ HTML, cut from the issue PDFs (bulk.pre2003)."""

from __future__ import annotations

from murtvi.bulk import pre2003 as pre
from murtvi.bulk.recipes import Generated
from murtvi.bulk.scan import name_key
from murtvi.parse.dvpdf import raw_lines, vocabulary

ISSUE = """ДЪРЖАВЕН ВЕСТНИК
БРОЙ 92
УКАЗ № 317
На основание чл. 98, т. 4 от Конституцията на Република България
П О С Т А Н О В Я В А М :
Да се обнародва в „Държавен вестник“ Законът за банковата несъстоя-
телност, приет от ХХХIX Народно събрание на 12 септември 2002 г.
Президент на републиката: Георги Първанов
ЗАКОН
за банковата несъстоятелност
Чл. 1. Този закон урежда производството по несъстоятелност за банка.
Чл. 2. (1) Производството има за цел да осигури справедливо удовлетворяване.
Чл. 2а. Нов член.
Чл. 3. Последен член.
ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ
§ 1. Законът влиза в сила три месеца след обнародването му.
Законът е приет от ХХХIX Народно събрание на 12 септември 2002 г.
Председател на Народното събрание: Огнян Герджиков
УКАЗ № 318
На основание чл. 98, т. 4 от Конституцията на Република България
П О С Т А Н О В Я В А М :
Да се обнародва в „Държавен вестник“ Законът за изменение и допълнение на
Закона за банките, приет от ХХХIX Народно събрание на 12 септември 2002 г.
ЗАКОН
за изменение и допълнение на Закона за банките (обн., ДВ, бр. 52 от 1997 г.)
§ 1. В чл. 1 думите „банка“ се заменят с „кредитна институция“.
§ 3. В чл. 2 се създава ал. 3.
Председател на Народното събрание: Огнян Герджиков
УКАЗ № 319
Да се обнародва в „Държавен вестник“ Законът за мерките, приет от ХХХIX Народно събрание
ЗАКОН
за мерките
Чл. 1. Нещо.
§ 1. В Закона за банковата несъстоятелност (ДВ, бр. 92 от 2002 г.) в чл. 2 се създава ал. 3.
Председател на Народното събрание: Огнян Герджиков
"""


def _issue() -> tuple[list[str], list[pre.Block]]:
    raw = raw_lines(ISSUE)
    return raw, pre.blocks(raw)


def test_blocks_are_the_acts_of_the_issue() -> None:
    _, bs = _issue()
    assert [b.title for b in bs] == [
        "Законът за банковата несъстоятелност",
        "Законът за изменение и допълнение на Закона за банките",
        "Законът за мерките",
    ]
    assert all(b.closed for b in bs)
    assert pre.names_issue(ISSUE, 92) and not pre.names_issue(ISSUE, 93)


def test_cut_and_checks() -> None:
    raw, bs = _issue()
    c = pre.cut(raw, bs[0], (92, 2002), vocabulary(raw), amending=False)
    assert c.title == "Закон за банковата несъстоятелност"
    assert c.lines[0].startswith("УКАЗ № 317")
    assert "Чл. 2а. Нов член." in c.lines
    assert c.problems == []
    # a § missing in an amending act
    c2 = pre.cut(raw, bs[1], (92, 2002), vocabulary(raw), amending=True)
    assert c2.problems == ["§ 3 after § 1"]


def test_amends_by_title_or_by_provision() -> None:
    raw, bs = _issue()
    vocab = vocabulary(raw)
    keys = {name_key("Закон за банковата несъстоятелност")}
    banks = {name_key("Закон за банките")}
    assert pre.amends(bs[1], pre.cut(raw, bs[1], (92, 2002), vocab, amending=True).lines, banks)
    assert pre.amends(bs[2], pre.cut(raw, bs[2], (92, 2002), vocab, amending=True).lines, keys)
    assert not pre.amends(bs[2], pre.cut(raw, bs[2], (92, 2002), vocab, amending=True).lines, banks)


def test_text_layer_and_links() -> None:
    assert not pre.has_text_layer("ÇÀÊÎÍ " * 1000)
    assert pre.has_text_layer("Закон за банките " * 300)
    html = '<a href="fileUploadShowing.jsp?idFileAtt=138024&amp;x">Изтегли</a> idFileAtt=138024'
    assert pre.pdf_links(html) == [138024]


def test_generated_recipe_with_pdf() -> None:
    g = Generated(
        act="2002-92:закон за банковата несъстоятелност",
        base=None,
        amendments=[{"idMat": 1, "short": "ЗИД", "act": "X", "date": "2005-01-01"}],
        unresolved=[(5, 2001), (7, 2004)],
        through="2026-12-15",
    )
    pdf = {"idFileAtt": 9, "year": 2001, "number": 5, "date": "2001-01-12"}
    h = g.with_pdf({"pdf": {"idFileAtt": 8}}, [{"short": "ЗИД", "act": "Y", "pdf": pdf}])
    r = h.recipe()
    assert r["base"] == {"pdf": {"idFileAtt": 8}}
    assert [a.get("pdf", {}).get("idFileAtt") for a in r["amendments"]] == [9, None]
    assert r["complete"]["unresolved"] == ["7/2004"]


def test_a_law_renamed_since_is_its_base_issues_one_new_law() -> None:
    """ДВ бр. 104/1996: „Законът за нотариусите“ is the Закон за нотариусите и нотариалната
    дейност; an amending law of the same issue is not it."""
    bs = [pre.Block(0, 0, 1, "Законът за нотариусите", True),
          pre.Block(1, 2, 3, "Законът за изменение и допълнение на Закона за таксите", True),
          pre.Block(2, 4, 5, "Законът за ратифициране на Споразумението", True)]  # fmt: skip
    keys = {name_key("Закон за нотариусите и нотариалната дейност")}
    assert pre.renamed(bs, keys) is bs[0]
    assert pre.renamed(bs[1:], keys) is None
    assert pre._CHAIR_RE.search("… с официалния печат. Председател на Народното събрание: Й. С.")
