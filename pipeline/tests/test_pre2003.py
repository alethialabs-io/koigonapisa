# SPDX-FileCopyrightText: 2026 Borislav Borisov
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


def test_an_act_that_names_the_law_next_to_an_amending_verb() -> None:
    """ДВ бр. 19/1994, § 3 of the Закон за акцизите: „Отменят се: … 2. Алинея 2 на чл. 25 от
    Закона за тютюна и тютюневите изделия (ДВ, бр. 101 от 1993 г.)“."""
    keys = {name_key("Закон за тютюна и тютюневите изделия")}
    lines = ["§ 3. Отменят се:", "1. Закона за данък върху оборота (ДВ, бр. 9 от 1991 г.).",
             "2. Алинея 2 на чл. 25 от Закона за тютюна и тютюневите изделия (ДВ, бр. 101 от "
             "1993 г.)."]  # fmt: skip
    assert pre.touches(lines, keys)
    assert not pre.touches(["Тютюнът се изкупува по Закона за тютюна и тютюневите изделия."],
                           keys)  # fmt: skip


def test_quoted_articles_of_another_act_are_not_the_acts_own() -> None:
    """ДВ бр. 104/1996: the ЗННД's ПЗР sets out „Глава дванадесета … Чл. 158.“ of another
    act; its own articles still run 1, 2, 3; „За председател …“ closes it."""
    lines = ["УКАЗ № 1", "Чл. 1. Едно.", "Чл. 2. Две.", "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
             "§ 1. В Закона за съдебната власт се създава глава дванадесета:",
             "„Глава дванадесета", "Чл. 158. (1) В районните съдилища има съдия.",
             "Чл. 159. Действия в района.“", "§ 2. Законът влиза в сила.",
             "За председател на Народното събрание: Иван Куртев"]  # fmt: skip
    assert pre.check(lines, amending=False) == []


def test_the_ocr_of_a_1991_scan() -> None:
    """ДВ бр. 77/1991 (ЗМСМА), read by OCR: „УКАЗ Ж 275“ and the chair of the Великото
    народно събрание."""
    text = "\n".join(["УКАЗ Ж 275", "", "ПОСТАНОВЯВАМ:", "",
                      "Да се обнародва в „Държавен вестник“ Зако-",
                      "нът за местното самоуправление и местната ад-",
                      "министрация, приет от Великото народно съб-", "рание.", "",
                      "Чл. 1. Едно.", "", "Чл. 2. Две.",
                      "Председател на Великото народно събрание: Николай Тодоров"])  # fmt: skip
    raw = raw_lines(text)
    (b,) = pre.blocks(raw)
    assert b.closed and pre.same_act(
        pre.nominative(b.title),
        {name_key("Закон за местното самоуправление и местната администрация")},
    )


def test_a_renamed_law_whose_old_name_starts_its_new_one() -> None:
    """ДВ бр. 27/1993: „Законът за патентите“, now the Закон за патентите и регистрацията на
    полезните модели."""
    bs = [pre.Block(0, 0, 1, "Законът за патентите", True)]
    keys = {name_key("Закон за патентите и регистрацията на полезните модели")}
    assert pre.renamed(bs, keys) is bs[0]


def test_a_quote_left_open_does_not_hide_the_rest_of_the_act() -> None:
    """ДВ бр. 133/1998 (ЗЗТ): a „ never closed in a § must not hide the §§ after it nor the
    chair's line."""
    lines = ["УКАЗ № 1", "Чл. 1. Едно.", "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
             "§ 1. Думите „стоки се заменят.", "§ 2. Законът влиза в сила.",
             "Председател на Народното събрание: Й. Соколов"]  # fmt: skip
    assert pre.check(lines, amending=False) == []


def test_a_law_cut_from_a_pdf_never_takes_a_published_laws_slug() -> None:
    from murtvi.bulk.census import InForce
    from murtvi.bulk.dryrun import pick_all, slug_for

    def law(short: str, year: int, mat: int | None) -> InForce:
        return InForce(id=f"{year}:{short}", title=f"Закон {short} {year}", short=short,
                       kind="zakon", base={"year": year, "number": 1, "idMat": mat}, names=[],
                       first_seen="", last_seen="", amended=False, evidence="",
                       status="in-force")  # fmt: skip

    old, new = law("ЗПФ", 1996, None), law("ЗПФ", 2013, 7)
    chosen, _ = pick_all([old, new], curated_keys=set(), exclude=set(),
                         pdf={old.id: {"status": "ok"}})  # fmt: skip
    taken: set[str] = set()
    assert [slug_for(a, taken) for a in chosen] == ["zpf", "zpf1996"]
    assert chosen[0] is new


def test_the_decrees_of_1990_as_ocr_reads_them() -> None:
    """ДВ бр. 10/1990, by OCR: „УКАЗ“ / „Ж 130“ on two lines, a decree that names the law and
    ends without „приет“; „УКАЗ Фе 68“ (бр. 34/2001)."""
    text = "\n".join(["УКАЗ", "Ж 130", "", "ПОСТАНОВЯВА:", "",
                      "Да се обнародва в Държавен вестник Законът",
                      "за събранията, митингите и манифестациите.", "",
                      "ЗАКОН", "за събранията, митингите и манифестациите",
                      "Чл. 1. Едно.", "Председател на Народното събрание", "Ст. Тодоров", "",
                      "УКАЗ Фе 68", "Да се обнародва в „Държавен вестник“ Законът за",
                      "електронния документ, приет от ХХХVIII Народно събрание",
                      "Чл. 1. Едно.", "Председател на Народното събрание: Й. Соколов"])  # fmt: skip
    bs = pre.blocks(raw_lines(text))
    assert [b.title for b in bs] == ["Законът за събранията, митингите и манифестациите",
                                     "Законът за електронния документ"]  # fmt: skip
    assert all(b.closed for b in bs)


def test_ocr_glued_article_and_misread_digits() -> None:
    """ДВ бр. 56/1993 and 10/1990 by OCR: „Законътза …“ and „Чл. б.“ for „Чл. 6.“."""
    assert pre.nominative("Законътза авторското право и сродните му права") == (
        "Закон за авторското право и сродните му права"
    )
    assert pre.ocr_numbers("Чл. б. Шест.\nЧл. 4З. Едно.\nЧл. 7а. Нищо.\nвж. чл. б.\nЧп. 9. Д.") == (
        "Чл. 6. Шест.\nЧл. 43. Едно.\nЧл. 7а. Нищо.\nвж. чл. б.\nЧл. 9. Д."
    )
    assert pre.nominative("Закокът за Конституционен съд") == "Закон за Конституционен съд"
    assert pre.ocr_numbers("Чл. 6.-(1) Патенти.") == "Чл. 6. (1) Патенти."
    assert pre._CHAIR_RE.search("Председател ка Великото народно събрание: Н. Тодоров")


def test_one_decree_for_several_acts() -> None:
    """ДВ бр. 21/1990: „Да се обнародват в Държавен вестник: … 6. Законът за … 7. …“, then
    each act under its „ЗАКОН“ heading."""
    text = "\n".join(["УКАЗ", "“ 251", "", "ПОСТАНОВЯВА:", "",
                      "Да се обнародват в Държавен вестник:", "", "1. Законът за едно.",
                      "2. Законът за уреждане на колективните трудови спорове.", "",
                      "ЗАКОН", "за уреждане на колективните", "трудови спорове", "",
                      "Чл. 1. Едно.", "Чл. 2. Две.", "Председател на Народното събрание", "",
                      "ЗАКОН", "за едно", "", "Чл. 1. Едно.",
                      "Председател на Народното събрание"])  # fmt: skip
    bs = pre.blocks(raw_lines(text))
    assert [b.title for b in bs] == ["Законът за уреждане на колективните трудови спорове",
                                     "Законът за едно"]  # fmt: skip
    assert all(b.closed for b in bs)


def test_the_chair_over_two_lines_and_an_article_with_a_dash() -> None:
    """ДВ бр. 67/1991 by OCR: „За председател на Великото“ / „народно събрание: Гиньо Ганев“;
    ДВ бр. 27/1993: „Чл. 6.-(1) …“."""
    text = "\n".join(["УКАЗ № 1", "Да се обнародва в „Държавен вестник“ Законът за",
                      "Конституционен съд, приет от Великото народно събрание", "",
                      "Чл. 1. Едно.", "Чл. 2.-(1) Две.", "За председател на Великото",
                      "народно събрание: Гиньо Ганев", "", "УКАЗ № 2", "друго"])  # fmt: skip
    raw = raw_lines(text)
    (b,) = pre.blocks(raw)
    assert b.closed
    assert pre.cut(raw, b, (67, 1991), vocabulary(raw), amending=False).problems == []


def test_a_decree_names_the_law_with_priet_before_a_bare_ending() -> None:
    """ДВ бр. 58/1998 in column order: another act's „Член единствен.“ falls inside the
    decree; the title runs to „приет“, not to that period."""
    text = " ".join(["Да се обнародва в „Държавен вестник“", "Законът за подпомагане на",
                     "Член единствен. Ратифицира",
                     "земеделските производители, приет от"])  # fmt: skip
    m = pre._promulgates(text)
    assert m is not None and m["t"].endswith("производители")
    m = pre._promulgates("Да се обнародва в „Държавен вестник“ Законът за събранията.")
    assert m is not None and m["t"] == "Законът за събранията"


def test_a_pdf_cut_law_never_takes_a_curated_slug() -> None:
    """„ЗЗ“ of 2001 (ДВ бр. 42/2001), cut from the PDF, must not take ``zz``, the curated
    Закон за здравето: it gets its year (``zz2001``). The same for every curated slug."""
    from pathlib import Path

    import yaml

    from murtvi.bulk.census import InForce
    from murtvi.bulk.dryrun import slug_for

    reg = Path(__file__).resolve().parents[2] / "data" / "registry" / "acts.yaml"
    curated = {a["slug"] for a in yaml.safe_load(reg.read_text("utf-8"))["acts"]}
    assert "zz" in curated
    zz = InForce(id="2001-42:закон за занаятите", title="Закон за занаятите",
                 short="ЗЗ", kind="закон", base={"year": 2001, "number": 42}, names=[],
                 first_seen="", last_seen="", amended=False, evidence="", status="")  # fmt: skip
    taken = set(curated)
    assert slug_for(zz, taken) == "zz2001"
    for s in sorted(curated):
        t = set(curated)
        a = InForce(id="x", title="x", short=s.upper(), kind="закон", base={"year": 1999},
                    names=[], first_seen="", last_seen="", amended=False, evidence="",
                    status="")  # fmt: skip
        assert slug_for(a, t) not in curated


def test_a_decree_further_down_than_16_lines() -> None:
    """ДВ бр. 153/1998, УКАЗ № 428 (ЗЧРБ): the page's running head and another column's
    lines stand between the УКАЗ and „Да се обнародва …“."""
    text = "\n".join(["УКАЗ № 428", "", "СТР. 43", *[f"ред {k}" for k in range(12)],
                      "П О С Т А Н О В Я В А М :",
                      "Да се обнародва в „Държавен вестник“ Зако-",
                      "нът за чужденците в Република България, приет",
                      "от XXXVIII Народно събрание",
                      "Чл. 1. Текст.",
                      "Председател на Народното събрание: Й. Соколов"])  # fmt: skip
    (b,) = pre.blocks(raw_lines(text))
    assert pre.nominative(b.title) == "Закон за чужденците в Република България"


def test_a_conjunction_glued_between_numbers() -> None:
    """„ал. 1и2“ (ЗЗЛД, ДВ бр. 1/2002) and „чл. 19и 19а“ (ЗИСС) as the text layer sets them;
    a real „чл. 19и, ал. 2“ stays."""
    fix = lambda x: pre._GLUED_AND_RE.sub(r"\1 и \2", x)  # noqa: E731
    assert fix("по ал. 1и2 от") == "по ал. 1 и 2 от"
    assert fix("чл. 19и 19а от Закона") == "чл. 19 и 19а от Закона"
    assert fix("чл. 19и, ал. 2") == "чл. 19и, ал. 2"
