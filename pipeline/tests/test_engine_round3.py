# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Engine round 3 (`scale-engine-3`): each rule with the ДВ wording that called for it."""

from __future__ import annotations

from murtvi.amend.engine import ActState, Step
from tests.test_heldback_round1 import _live, _ok, _run


def _failed(steps: list[Step]) -> list[str]:
    return [s.reason or "" for s in steps if not s.ok]


def _apply(st: ActState, zid: list[str], today: str = "2020-01-01") -> list[Step]:
    """``zid``'s §§ applied to ``st`` on ``today``, each § a law of its own."""
    from murtvi.amend.engine import Change, apply_group
    from murtvi.amend.instructions import ops_for_act, split_instructions
    from murtvi.model import Segment
    from tests.test_heldback_round1 import TITLE

    st.today = today
    tops = split_instructions(["ЗАКОН", "за изменение на Закона за примерните препратки", *zid,
                               "Законът е приет от 99-ото Народно събрание."])  # fmt: skip
    located, _ = ops_for_act(tops, own=True, target_title=TITLE)
    steps: list[Step] = []
    for loc in located:
        ch = Change("amended", f"zid-{loc.top.label}", (Segment(t="sec", n=1),), loc.top.label)
        steps += apply_group(st, [(loc.op, ch)])
    return steps


def _state(base: list[str]) -> ActState:
    from murtvi.parse.structure import parse_structure

    return ActState.from_parsed(
        parse_structure(["ЗАКОН", "за примерните препратки", *base])[0], "base"
    )


def test_changed_as_follows() -> None:
    """ДВ бр. 27/1991 on ЗУКТС: „Алинея 1 на чл. 18 се изменя, както следва:“ is „се изменя
    така:“; its new text opens with the article's designator."""
    st, steps = _run(
        ["Чл. 18. (1) Работникът не получава.", "(2) Забранява се."],
        ["Параграф единствен. Алинея 1 на чл. 18 се изменя, както следва:",
         "„Чл. 18. (1) Работникът не получава нищо.“"],
    )  # fmt: skip
    _ok(steps)
    assert _live(st)["chl-18/al-1"] == "Работникът не получава нищо."
    assert _live(st)["chl-18/al-2"] == "Забранява се."


def test_a_new_paragraph_where_the_act_has_one() -> None:
    """ДВ бр. 123/1997, § 50 on ЗБАН: „В чл. 11 … се създава нова ал. 3:“ where ал. 3 has stood
    since 1991 and nothing renumbers it: the new ал. 3 goes in, the old one is ал. 4, as бр.
    103/2018 then reads them („Досегашната ал. 3 става ал. 7, а досегашната ал. 4 става ал.
    6“)."""
    st, steps = _run(
        ["Чл. 11. (1) Има бюджет.", "(2) Приходи:", "1. субсидии;", "(3) Средствата се харчат."],
        ["§ 50. В чл. 11 се създава нова ал. 3:", "„(3) Бюджетът се приема.“",
         "§ 51. В чл. 11 досегашната ал. 3 става ал. 7, а досегашната ал. 4 става ал. 6."],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["chl-11/al-6"] == "Средствата се харчат."
    assert live["chl-11/al-7"] == "Бюджетът се приема."
    assert "chl-11/al-3" not in live and live["chl-11/al-2/t-1"] == "субсидии;"


def test_a_new_paragraph_where_a_law_put_one_still_clashes() -> None:
    """Not when a law put the unit at that number: a numbering clash (ЗКФН, ДВ бр. 63/2025),
    kept aside as before; nor in a seed, whose text may hold the new unit already."""
    st = _state(["Чл. 11. (1) Има бюджет."])
    _apply(st, ["§ 1. В чл. 11 се създава ал. 2:", "„(2) Първа втора.“"], "2019-01-01")
    _apply(st, ["§ 2. В чл. 11 се създава нова ал. 2:", "„(2) Друга втора.“"])
    assert _live(st)["chl-11/al-2"] == "Първа втора." and "chl-11/al-3" not in _live(st)
    seed = _state(["Чл. 11. (1) Едно.", "(2) Две."])
    seed.seeded = True
    steps = _apply(seed, ["§ 1. В чл. 11 се създава нова ал. 2:", "„(2) Две.“"])
    assert _failed(steps) == ["chl-11/al-2 already exists"]
    assert "chl-11/al-3" not in _live(seed)


def test_a_paragraph_of_a_section_named_after_it() -> None:
    """ДВ бр. 66/2002, § 40 on ЗПРПМ: „Алинея 7 на § 2 от преходните и заключителните
    разпоредби се отменя.“ is ПЗР § 2, ал. 7."""
    st, steps = _run(
        ["Чл. 1. Едно.", "Преходни и заключителни разпоредби", "§ 2. (1) Първа.", "(7) Седма.",
         "§ 3. Три."],
        ["§ 40. Алинея 7 на § 2 от преходните и заключителните разпоредби се отменя."],
    )  # fmt: skip
    _ok(steps)
    assert "pzr/par-2/al-7" not in _live(st) and _live(st)["pzr/par-2/al-1"] == "Първа."


def test_a_new_chapters_spaced_heading_on_the_instructions_line() -> None:
    """ДВ бр. 66/2002, § 39 on ЗПРПМ: „Създава се глава шеста „а“. „Г л а в а ш е с т а „а ““
    and the chapter's text on the lines below."""
    st, steps = _run(
        ["Глава шеста", "МЕЖДУНАРОДНИ ЗАЯВКИ", "Чл. 71. Такса.", "Глава седма", "СПОРОВЕ",
         "Чл. 73. Съд."],
        ["§ 39. Създава се глава шеста „а“. „Г л а в а ш е с т а „а “",
         "ЗАЯВКИ ЗА ЕВРОПЕЙСКИ ПАТЕНТ", "Подаване на заявки", "Чл. 72а. (1) Заявките.",
         "(2) Заявители.", "Чл. 72б. Еквивалентност.“"],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert (
        live["glava-6a"] == "ЗАЯВКИ ЗА ЕВРОПЕЙСКИ ПАТЕНТ" and live["chl-72b"] == "Еквивалентност."
    )
    assert st.nodes["chl-72a"].parent == "glava-6a" and st.nodes["chl-73"].parent == "glava-7"


def test_the_zls_seed_of_1949() -> None:
    """ЗЛС (ДВ бр. 182/1949) from the Ministry of Justice's text (data/bulk/seeds.yaml): its
    articles „Чл. N.“ (the export numbers them bare), its алинеи counted, its chapters, its
    1949 amendments of other acts left out, its ПР § 1 of 1994; „Изв.“ notes read."""
    import yaml

    from murtvi.config import repo_root
    from murtvi.parse.seed import read_seed
    from murtvi.parse.structure import parse_structure

    data = repo_root() / "data"
    spec = yaml.safe_load((data / "bulk" / "seeds.yaml").read_text("utf-8"))[
        "1949-182:закон за лицата и семейството"
    ]
    doc = read_seed((data / spec["text"]).read_text("utf-8"), type_word="ЗАКОН", layout="1949")
    (act,) = parse_structure(doc.lines)
    units = {u.slug: u for u in act.units}
    assert [s for s in units if s.startswith("glava")] == [f"glava-{i}" for i in range(1, 5)]
    assert units["chl-3/al-2"].text_lines[0].startswith("Вместо тях")
    assert [s for s in units if s.startswith("chl-18/")] == [
        "chl-18/al-1", "chl-18/al-1/b-a", "chl-18/al-1/b-b", "chl-18/al-1/b-v", "chl-18/al-2"
    ]  # fmt: skip
    assert "chl-165" in units and "chl-212a" not in units and "chl-924" not in units
    assert [s for s in units if s.startswith("pr/")] == ["pr/par-1", "pr/par-1/al-1",
                                                         "pr/par-1/al-2"]  # fmt: skip
    # „(Изм. - Изв., бр. 89 от 1953 г.)“ is a note, not words of чл. 5
    assert units["chl-5/al-1"].text_lines[0].startswith("Непълнолетните")
    assert units["chl-134"].heading == "ЮРИДИЧЕСКИ ЛИЦА С НЕСТОПАНСКА ЦЕЛ Сдружения"


def test_bare_article_numbers_in_an_apis_export() -> None:
    from murtvi.parse.seed import apis_html_text

    raw = (
        '<html><body><div class="Heading">I. ЛИЦА</div>'
        '<div class="Article"><div>1. Всяко лице.</div><div>2. точка?</div></div>'
        '<div class="Article"><div>Чл. 2. Вече с чл.</div></div>'
        '<div class="FinalEdictsArticle"><div>§ 1. Нов.</div></div></body></html>'
    ).encode()
    assert apis_html_text(raw, bare_articles=True).splitlines() == [
        "I. ЛИЦА", "Чл. 1. Всяко лице.", "2. точка?", "Чл. 2. Вече с чл.", "§ 1. Нов."
    ]  # fmt: skip
    assert apis_html_text(raw).splitlines()[1] == "1. Всяко лице."


# ---------------------------------------------------------------- pre-2003 cuts


def test_new_sections_set_out_in_a_quote_that_closes() -> None:
    """A quote set on lines of its own that closes before the act ends holds §§ of the act
    it amends: a new zone's („§ 27. Създават се преходни и заключителни разпоредби:“ /
    „„ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ“ / „§ 3. …“ / „§ 4. … .““, ДВ бр. 35/1999 on ЗАЗ),
    new §§ („Създават се параграфи 2, 3 и 4:“, бр. 51/1996 on ЗВСВОНИ)."""
    from murtvi.bulk import pre2003 as pre

    zaz = ["§ 26. Навсякъде думите „имот“ се заменят.",
           "§ 27. Създават се преходни и заключителни разпоредби:",
           "„ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ", "§ 3. Министърът одобрява методика.",
           "§ 4. Изпълнението се възлага на министъра.“",
           "Законът е приет от ХХХVIII Народно събрание на 2 април 1999 г.",
           "Председател на Народното събрание: Йордан Соколов"]  # fmt: skip
    assert pre.check(["§ 1. Член 1 се изменя.", *[f"§ {i}. Нещо." for i in range(2, 26)], *zaz],
                     amending=True) == []  # fmt: skip
    zvsvoni = ["§ 1. В чл. 7 се добавя „х“.", "§ 2. В раздел „Допълнителна разпоредба“:",
               "2. Създават се параграфи 2, 3 и 4:", "„§ 2. (1) На лицата.", "§ 3. На лицата.",
               "§ 4. „Нарушение“ е нарушение.“", "§ 3. Досегашният § 2 става § 5.",
               "Законът е приет от 37-о Народно събрание на 30 май 1996 г.",
               "Председател на Народното събрание: Благовест Сендов"]  # fmt: skip
    assert pre.check(zvsvoni, amending=True) == []
    # new articles whose quote OCR spoiled end at the act's next § (бр. 45/1995 on ЗСПЗЗ)
    zspzz = ["§ 3. Създават се нови членове 9 и 9а:", "„Чл. 9. (1) Собственикът „продава.",
             "Чл. 9а. Нещо.“", "§ 4. В чл. 10 се правят изменения:", "„(1) Ново.“",
             "§ 5. Нещо друго „със „кавички“.",
             "Законът е приет от 37-о Народно събрание на 6 май 1995 г.",
             "Председател на Народното събрание: Благовест Сендов"]  # fmt: skip
    assert pre.check(["§ 1. Едно.", "§ 2. Две.", *zspzz], amending=True) == []
    # a quote left open by a misprint still ends at the act's next §
    assert pre.own_lines(["§ 1. В чл. 5 думите „събрания се заличават.", "§ 2. Член 6 се отменя."]
                         )[-1] == "§ 2. Член 6 се отменя."  # fmt: skip


def test_a_law_named_with_its_compound_word_closed_up() -> None:
    """„… жилищно-спестовни влогове“ is also written „жилищноспестовни“ (ДВ бр. 33/1998, § 4,
    т. 2 of the Закон за общинските бюджети repeals ЗУПГМЖСВ чл. 6, ал. 1, т. 1)."""
    from murtvi.bulk.pre2003 import touches
    from murtvi.bulk.scan import name_key

    keys = {name_key("Закона за уреждане на жилищните въпроси на граждани с многогодишни "
                     "жилищно-спестовни влогове")}  # fmt: skip
    lines = ["§ 4. Този закон отменя:",
             "1. Член 51 от Закона за местното самоуправление и местната администрация.",
             "2. Член 6, ал. 1, т. 1 от Закона за уреждане на жилищните въпроси на граждани с "
             "многогодишни жилищноспестовни влогове (обн., ДВ, бр. 82 от 1991 г.)."]  # fmt: skip
    assert touches(lines, keys)


def test_a_chapter_renumbered_and_rewritten_beside_a_new_one_of_its_number() -> None:
    """ДВ бр. 102/2022 on ЗПЗП: § 28 „Създават се нова глава пета с нови чл. 48 – 53 и …“
    while the old глава пета stands, § 29 „Досегашната глава пета с чл. 49а – 53 става глава
    седма с чл. 85 – 87 и се изменя така: „Глава седма …““. The old chapter and the articles
    it names give way to глава седма; the new глава пета takes its numbers, whichever §
    runs first (one § at a time: the new units wait aside, then take their places)."""
    st = _state(["Глава четвърта", "ДРУГО", "Чл. 47. Четиридесет и седем."])
    first = ["§ 1. Създава се глава пета с чл. 49а и 50:", "„Глава пета", "НАКАЗАНИЯ",
             "Чл. 49а. Стар 49а.", "Чл. 50. (1) Стар 50.", "(2) Две.“"]  # fmt: skip
    _apply(st, first, "2006-01-01")
    _apply(st, ["§ 2. В чл. 50, ал. 2 думата „Две“ се заменя с „Втора“."], "2010-01-01")
    from murtvi.amend.engine import Change, apply_group
    from murtvi.amend.instructions import ops_for_act, split_instructions
    from murtvi.model import Segment
    from tests.test_heldback_round1 import TITLE

    st.today = "2022-12-23"
    tops = split_instructions([
        "ЗАКОН", "за изменение на Закона за примерните препратки",
        "§ 28. Създават се нова глава пета с нови чл. 48 – 50 и глава шеста с чл. 84:",
        "„Глава пета", "СТРАТЕГИЧЕСКИ ПЛАН", "Чл. 48. Нов 48.", "Чл. 49. Нов 49.",
        "Чл. 50. Нов 50.", "Глава шеста", "ДРУГИ", "Чл. 84. Нов 84.“",
        "§ 29. Досегашната глава пета с чл. 49а – 50 става глава седма с чл. 85 – 87 и се "
        "изменя така:", "„Глава седма", "АДМИНИСТРАТИВНОНАКАЗАТЕЛНИ РАЗПОРЕДБИ",
        "Чл. 85. Нов 85.", "Чл. 87. Нов 87.“",
        "Законът е приет от 99-ото Народно събрание."])  # fmt: skip
    located, _ = ops_for_act(tops, own=True, target_title=TITLE)
    steps = []
    for loc in located:  # each § a group of its own: § 28 first
        ch = Change("amended", "zid-2022", (Segment(t="sec", n=1),), loc.top.label)
        steps += apply_group(st, [(loc.op, ch)])
    st.unplaced()
    assert _failed(steps) == []
    live = _live(st)
    assert live["glava-5"] == "СТРАТЕГИЧЕСКИ ПЛАН" and live["chl-50"] == "Нов 50."
    assert (
        live["glava-7"] == "АДМИНИСТРАТИВНОНАКАЗАТЕЛНИ РАЗПОРЕДБИ" and live["chl-85"] == "Нов 85."
    )
    assert "chl-49a" not in live and "chl-50/al-2" not in live


def test_the_title_the_text_added_and_the_end_of_the_sentence() -> None:
    """ДВ бр. 123/1997 on the Закон за нотариусите (ЗННД since): „Заглавието на закона се
    изменя така:“ is the act's title, no unit; „след думата „избира“ се добавя текстът „…““;
    „накрая на изречението се поставя запетая и се добавя „…““."""
    st, steps = _run(
        ["Чл. 57. Общото събрание:", "1. приема устава;", "2. избира съвета;",
         "Чл. 73. (1) Таксата е пропорционална.", "(2) Друго."],
        ["§ 1. Заглавието на закона се изменя така:",
         "„Закон за нотариусите и нотариалната дейност“.",
         "§ 9. В чл. 57, т. 2 след думата „избира“ се добавя текстът „за срок от 3 години“.",
         "§ 14. В чл. 73, ал. 1 накрая на изречението се поставя запетая и се добавя „но не "
         "повече от удостоверения материален интерес“."],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["chl-57/t-2"] == "избира за срок от 3 години съвета;"
    assert live["chl-73/al-1"] == (
        "Таксата е пропорционална, но не повече от удостоверения материален интерес."
    )


def test_the_next_section_run_into_the_line() -> None:
    """ДВ бр. 18/2003 on ЗННД: „§ 34. В чл. 74 ал. 2 се отменя. § 35. Член 75 се изменя
    така:“ is two §§."""
    st, steps = _run(
        ["Чл. 74. (1) Едно.", "(2) Две.", "Чл. 75. Старо."],
        ["§ 34. В чл. 74 ал. 2 се отменя. § 35. Член 75 се изменя така:", "„Чл. 75. Ново.“"],
    )
    _ok(steps)
    assert _live(st)["chl-75"] == "Ново." and "chl-74/al-2" not in _live(st)


def test_a_new_chapters_heading_spaced_over_lines() -> None:
    """ДВ бр. 28/2000, § 35 on ЗАПСМП: „Създава се глава десета „а“: “ Г л а в а“ / „десета“ /
    „„а ““ and the chapter's title and articles below (also § 41, бр. 77/2002, § 26)."""
    st, steps = _run(
        ["Глава десета", "ДРУГО", "Чл. 90. Такса.", "Глава единадесета", "СПОРОВЕ",
         "Чл. 91. Съд."],
        ["§ 35. Създава се глава десета „а“: “ Г л а в а", "десета", "„а “",
         "ПРАВА НА ФИЛМОВИТЕ ПРОДУЦЕНТИ", "Съдържание на правото", "Чл. 90а. (1) Правото.",
         "(2) Друго.“"],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["glava-10a"] == "ПРАВА НА ФИЛМОВИТЕ ПРОДУЦЕНТИ"
    assert live["chl-90a/al-2"] == "Друго." and st.nodes["chl-91"].parent == "glava-11"


def test_an_annex_replaced_or_created_whole() -> None:
    """ДВ бр. 94/2007 on ЗБР: „Приложение № 2 към чл. 6, ал. 1, т. 2 и 3 се изменя така:“
    (§ 61), „Създава се приложение № 2а към чл. 35а:“ (§ 62), „Създава сеприложение № 4a …“
    (§ 65, the word glued, a Latin a): the annex with its units, read as a base act's are."""
    st, steps = _run(
        ["Чл. 1. Едно.", "Приложение № 2 към чл. 1", "1. Вид А;", "2. Вид Б.",
         "Приложение № 3 към чл. 1", "Таблица."],
        ["§ 61. Приложение № 2 към чл. 1 се изменя така:", "„Приложение № 2 към чл. 1",
         "1. Вид В;", "2. Вид Г;", "3. Вид Д.“",
         "§ 62. Създава се приложение № 2а към чл. 1:", "„Приложение № 2а към чл. 1",
         "1. Нов.“", "§ 65. Създава сеприложение № 4a към чл. 1:", "„Приложение № 4а", "Друг.“"],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["pril-2/t-3"] == "Вид Д." and live["pril-2/t-1"] == "Вид В;"
    assert live["pril-2a/t-1"] == "Нов." and st.nodes["pril-4a"].text == "Друг."
    assert [n.slug for n in st.ordered() if n.slug.startswith("pril-") and "/" not in n.slug] == [
        "pril-2", "pril-2a", "pril-3", "pril-4a"
    ]  # fmt: skip


def test_a_chapter_renumbered_with_its_changes_and_new_articles_named_in_a_chapter() -> None:
    """ДВ бр. 27/2000 on ЗЧАВ: „§ 18. Досегашната глава шеста става глава седма и в нея се
    правят следните изменения и допълнения: 1. Досегашният чл. 31 става чл. 34 …“, then „§
    19. Създава се глава шеста“ with чл. 31 – 33; бр. 6/2009, § 15: „В глава седма се
    създават чл. 33а – 33г“ go in глава седма, not in глава шеста beside чл. 33."""
    st, steps = _run(
        ["Глава пета", "ДРУГО", "Чл. 30. Х.", "Глава шеста", "НАКАЗАНИЯ", "Чл. 31. Едно.",
         "Чл. 32. Две.", "Чл. 33. Три."],
        ["§ 18. Досегашната глава шеста става глава седма и в нея се правят следните "
         "изменения и допълнения:", "1. Досегашният чл. 31 става чл. 34.",
         "2. Досегашният чл. 32 става чл. 35.", "3. Член 33 се отменя.",
         "§ 19. Създава се глава шеста: “ Г л а в а ш е с т а", "ТАКСИ", "Чл. 31. Такси.",
         "Чл. 33. Още.“", "§ 20. В глава седма се създават чл. 33а и 33б:",
         "„Чл. 33а. Нов а.", "Чл. 33б. Нов б.“"],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["glava-6"] == "ТАКСИ" and live["glava-7"] == "НАКАЗАНИЯ"
    assert st.nodes["chl-34"].parent == "glava-7" and st.nodes["chl-31"].parent == "glava-6"
    assert st.nodes["chl-33a"].parent == "glava-7"


def test_sentences_added_to_an_annex_point_and_an_image_to_redraw() -> None:
    """ДВ бр. 33/1999 on ЗДПНЗРБ: „§ 1. В приложение № 1 … в т. 1 се добавя следният текст:“
    + „Текстът е разположен … .“ (sentences after the point's last); „§ 2. Графичното
    изображение … да се приведе в съответствие с изискванията по § 1.“ changes no words."""
    st, steps = _run(
        ["Чл. 1. Едно.", "Приложение № 1 към чл. 1",
         "1. Държавният печат има кръгла форма и шрифт „В И О Л“.",
         "2. Графичното изображение е, както следва:"],
        ["§ 1. В приложение № 1 към чл. 1 в т. 1 се добавя следният текст:",
         "„Текстът е разположен концентрично. Гербът е вписан.“",
         "§ 2. Графичното изображение на държавния печат на Република България в приложение "
         "№ 1 към чл. 1 в т. 2 да се приведе в съответствие с изискванията по § 1."],
    )  # fmt: skip
    _ok(steps)
    assert _live(st)["pril-1/t-1"] == (
        "Държавният печат има кръгла форма и шрифт „В И О Л“. Текстът е разположен "
        "концентрично. Гербът е вписан."
    )


def test_a_pdf_amending_law_named_a_word_apart_and_the_price_in_its_text() -> None:
    """ДВ бр. 20/1995: „Закон са изменение и допълнение на Закона за възстановяване на
    собствеността върху одържавени недвижими имоти“ amends the Закон за възстановяване
    собствеността … (OCR's „са“; „на“ more); бр. 40/1995: „… или чрез Цена 10 лв. злоупотреба
    с власт“, the issue's price run into the quote; бр. 15/1992: „Допълнителна разпоредба“ /
    „81. …“ is § 1."""
    from murtvi.amend.ocr import repair_line
    from murtvi.export.build import pdf_zid_of
    from murtvi.parse.dvpdf import sections_read_as_digits

    names = ["Закона за възстановяване собствеността върху одържавени недвижими имоти"]
    assert pdf_zid_of("Закон са изменение и допълнение на Закона за възстановяване на "
                      "собствеността върху одържавени недвижими имоти", names)  # fmt: skip
    assert not pdf_zid_of("Закон за изменение и допълнение на Закона за собствеността и "
                          "ползуването на земеделските земи", names)  # fmt: skip
    assert repair_line("или чрез Цена 10 лв. злоупотреба с власт“") == (
        "или чрез злоупотреба с власт“"
    )
    assert repair_line("в „Държавен вестник“. Цена 10 лв.") == "в „Държавен вестник“."
    assert sections_read_as_digits(
        ["Чл. 10. Десет.", "Допълнителна разпоредба", "81. Общинските съвети.",
         "Заключителна разпоредба", "82. (1) Министерският съвет."]
    )[2:] == ["§ 1. Общинските съвети.", "Заключителна разпоредба",
              "§ 2. (1) Министерският съвет."]  # fmt: skip


def test_an_annex_list_by_ministry() -> None:
    """ЗПСК's annex, a list of companies by ministry (ДВ бр. 28/2002), its раздели named by
    their quoted headings: „в „IХ. Министерство на икономиката“ се създава т. 7“ (бр. 78/2002),
    „Заглавието „Приложение към чл. 3, ал. 1“ се заменя с „Приложение № 1 към чл. 3, ал. 1“ и
    в „I Министерство …“ се създава т. 39“ (бр. 20/2003, § 4), „Във „II. …“ се създават …“
    (бр. 42/2009), „„II. Министерство на транспорта“ се изменя така:“ (бр. 65/2008, § 24, the
    раздел whole), „В р. V …“ (бр. 68/2013); „Х.“ after „IХ.“ is раздел X, not „Х“."""
    st, steps = _run(
        ["Чл. 3. (1) Списъка-приложение.",
         "Приложение към чл. 3, ал. 1 Списък на дружествата",
         "I. Министерство на регионалното развитие", "1. „А“ – ЕООД, София",
         "II. Министерство на транспорта", "1. „В“ – ЕАД, София",
         "IХ. Министерство на икономиката", "1. „И“ – АД",
         "Х. Министерство на финансите", "1. „Ф“ – АД"],
        ["§ 1. В приложението към чл. 3, ал. 1 „Списък на дружествата“ в „IХ. Министерство на "
         "икономиката“ се създава т. 2:", "„2. „Д“ – ЕООД, Русе“.",
         "§ 4. Заглавието „Приложение към чл. 3, ал. 1“ се заменя с „Приложение № 1 към чл. 3, "
         "ал. 1“ и в „I Министерство на регионалното развитие“ се създава т. 2:",
         "„2. „Г“ – ЕООД, Варна“.",
         "§ 20. В приложение № 1 към чл. 3, ал. 1 се правят следните изменения:",
         "1. Във „II. Министерство на транспорта“ се създава т. 2:", "„2. „Е“ – АД, Ямбол“.",
         "2. „Х. Министерство на финансите“ се изменя така:",
         "„Х. Министерство на финансите и икономиката", "1. „Ф2“ – АД“."],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["pril-1/razdel-9/t-2"] == "„Д“ – ЕООД, Русе"
    assert live["pril-1/razdel-1/t-2"] == "„Г“ – ЕООД, Варна"
    assert live["pril-1/razdel-2/t-2"] == "„Е“ – АД, Ямбол"
    assert live["pril-1/razdel-10"] == "Министерство на финансите и икономиката"
    assert live["pril-1/razdel-10/t-1"] == "„Ф2“ – АД" and "pril" not in live


def test_a_zone_retitled_and_a_new_zone_beside_it() -> None:
    """ДВ бр. 33/2000 on the Закон за тютюна: „§ 40. Създава се нов § 1 като „Допълнителна
    разпоредба“:“ (a new ДР § 1 beside the ДЗР's § 1), „§ 41. Досегашните „Допълнителни и
    заключителни разпоредби“ стават „Преходни и заключителни разпоредби“ и в тях се правят
    следните изменения:“; бр. 87/1995 on ЗВСВОНИ: „Заглавието „Заключителна разпоредба“ се
    изменя така: „Преходни и заключителни разпоредби““, „Досегашният § 1 става § 4, като ал. 4
    се отменя.“"""
    st, steps = _run(
        ["Чл. 44. Нещо.", "ДОПЪЛНИТЕЛНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
         "§ 1. По смисъла на този закон: 1. едно; 2. две.", "§ 2. Законът отменя.",
         "§ 3. Изпълнението се възлага."],
        ["§ 40. Създава се нов § 1 като „Допълнителна разпоредба“:",
         "„ДОПЪЛНИТЕЛНА РАЗПОРЕДБА", "§ 1. По смисъла на този закон:", "1. „Тютюн“ е нещо.“",
         "§ 41. Досегашните „Допълнителни и заключителни разпоредби“ стават „Преходни и "
         "заключителни разпоредби“ и в тях се правят следните изменения:",
         "1. Параграф 1 се отменя.", "2. В § 3 думата „възлага“ се заменя с „поверява“."],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["dr/par-1/t-1"] == "„Тютюн“ е нещо." and "pzr/par-1" not in live
    assert live["pzr/par-3"] == "Изпълнението се поверява." and "dzr/par-2" not in live
    st, steps = _run(
        ["Чл. 7. Иск.", "Заключителна разпоредба", "§ 1. (1) Министерският съвет.",
         "(2) Още.", "(4) Четвърта."],
        ["§ 3. В раздела „Заключителна разпоредба“ се правят следните изменения:",
         "1. Заглавието „Заключителна разпоредба“ се изменя така: „Преходни и заключителни "
         "разпоредби“.", "2. Създават се нови § 2 и 3:", "„§ 2. Висящите се прекратяват.",
         "§ 3. На лицата се възстановява.“",
         "3. Досегашният § 1 става § 4, като ал. 4 се отменя."],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["pzr/par-2"] == "Висящите се прекратяват." and live["pzr/par-4/al-2"] == "Още."
    assert "pzr/par-4/al-4" not in live


def test_a_chapter_repealed_named_after_the_act() -> None:
    """ДВ бр. 74/2002, § 106: „В Закона за статистиката (обн., …) глава осма се отменя.“"""
    st, steps = _run(
        ["Глава седма", "РЕГИСТРИ", "Чл. 27. Х.", "Глава осма", "НАКАЗАНИЯ", "Чл. 32. Глоба."],
        ["§ 106. В Закона за примерните препратки (обн., ДВ, бр. 57 от 1999 г.; изм., бр. 42 "
         "от 2001 г.) глава осма се отменя."],
    )  # fmt: skip
    _ok(steps)
    assert "chl-32" not in _live(st) and "glava-8" not in _live(st)


def test_a_zone_named_by_its_heading_and_its_heading_within_its_kind() -> None:
    """ДВ бр. 51/1996 on ЗВСВОНИ: „В раздел „Допълнителна разпоредба“ се правят следните
    изменения и допълнения: 1. Заглавието „Допълнителна разпоредба“ става „Допълнителни
    разпоредби“. 2. Създават се параграфи 2, 3 и 4: …“, the ЗР keeping its own § 2; бр.
    107/1997: „накрая точката се заличава и се добавя текстът „… .““."""
    st, steps = _run(
        ["Чл. 3. (1) Собствеността се възстановява на наследниците.", "(2) Друга.",
         "Допълнителна разпоредба", "§ 1. Общинските съвети.", "Заключителна разпоредба",
         "§ 2. (1) МС."],
        ["§ 1. В чл. 3, ал. 1 накрая точката се заличава и се добавя текстът „или други "
         "правоприемници. Правото се установява.“",
         "§ 2. В раздел „Допълнителна разпоредба“ се правят следните изменения и допълнения:",
         "1. Заглавието „Допълнителна разпоредба“ става „Допълнителни разпоредби“.",
         "2. Създават се параграфи 2 и 3:", "„§ 2. Две.", "§ 3. Три.“",
         "§ 3. Досегашният § 2 става § 5."],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["chl-3/al-1"] == (
        "Собствеността се възстановява на наследниците или други правоприемници. Правото се "
        "установява."
    )
    assert live["dr/par-3"] == "Три." and live["zr/par-5/al-1"] == "МС."


def test_a_ruling_voids_a_law_that_renumbered_and_retitled_a_zone() -> None:
    """КС Решение № 20/1995 (ДВ бр. 94/1995) voids the whole ЗИД на ЗВСВОНИ of бр. 87/1995,
    which retitled its „Заключителна разпоредба“, put in new §§ and renumbered § 1 as § 4;
    no other law changed the act in between: its text of the day before, whole."""
    from dataclasses import replace as dc_replace

    from murtvi.export.build import consolidate_sources
    from tests.test_sample_round5 import _src

    title = "Закон за примерните препратки"
    zid = "Закон за изменение и допълнение на Закона за примерните препратки"
    base = ["ЗАКОН", "за примерните препратки", "Чл. 7. Иск.", "Заключителна разпоредба",
            "§ 1. (1) Министерският съвет.", "(2) Още."]  # fmt: skip
    voided = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
              "§ 1. Член 7 се отменя.",
              "§ 2. В раздела „Заключителна разпоредба“ се правят следните изменения:",
              "1. Заглавието „Заключителна разпоредба“ се изменя така: „Преходни и "
              "заключителни разпоредби“.", "2. Създава се нов § 2:", "„§ 2. Висящите.“",
              "3. Досегашният § 1 става § 4.",
              "Законът е приет от 37-о Народно събрание."]  # fmt: skip
    ruling = ["Р Е Ш Е Н И Е № 20", "Конституционният съд РЕШИ:",
              "Обявява за противоконституционен Закона за изменение и допълнение на Закона за"
              " примерните препратки (обн., ДВ, бр. 87 от 1995 г.).",
              "Председател: Асен Манов"]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=title, kind="zakon",
        base=(_src("zpp", 15, "1992-02-21", title), base),
        amendments=[(_src("zid87", 87, "1995-10-03", zid), voided),
                    (dc_replace(_src("ks94", 94, "1995-10-27", "Решение № 20 от 1995 г."),
                                ks=True), ruling)],
    )  # fmt: skip
    assert c.failed == []
    v = c.history.versions
    assert v["chl-7"][-1].status == "live" and v["zr/par-1"][-1].status == "live"
    assert v["pzr/par-4"][-1].status == "voided" and v["pzr/par-2"][-1].status == "voided"


def test_a_new_chapter_takes_numbers_the_next_paragraphs_free() -> None:
    """ДВ бр. 33/2000 on ЗТТИ: „§ 27. Създава се глава единадесета:“ with new чл. 36 – 37,
    „§ 28. Досегашният чл. 36 става чл. 44 …“ … „§ 32. Членове 39 и 40 се отменят.“ … „§ 39.
    Досегашният чл. 44 става чл. 53.“: one cascade, the repeal inside it too."""
    from tests.test_sample_round5 import ZID_HEAD, ZID_TAIL, _consolidate

    base = ["ЗАКОН", "за примерните препратки", "Глава десета", "НАКАЗАНИЯ",
            "Чл. 36. Стар 36.", "Чл. 37. Стар 37.", "Чл. 38. Стар 38.", "Чл. 39. Стар 39.",
            "Заключителни разпоредби", "§ 1. Законът влиза в сила."]  # fmt: skip
    zid = [*ZID_HEAD, "§ 27. Създава се глава единадесета:", "„Глава единадесета",
           "РАЗРЕШЕНИЯ", "Чл. 36. Нов 36.", "Чл. 37. Нов 37.“",
           "§ 28. Досегашният чл. 36 става чл. 44 и се изменя така:", "„Чл. 44. Изм.“",
           "§ 29. Досегашният чл. 37 става чл. 45.", "§ 30. Член 38 се отменя.",
           "§ 31. Досегашният чл. 39 става чл. 46.", *ZID_TAIL]  # fmt: skip
    c = _consolidate(base, (33, "2000-04-25", zid))
    assert c.failed == []
    v = c.history.versions
    assert v["chl-36"][-1].node.text == "Нов 36." and v["chl-44"][-1].node.text == "Изм."
    assert v["chl-46"][-1].node.text == "Стар 39."


def test_a_capitals_heading_cites_as_lower_case() -> None:
    """ППЗОП, приложение № 3 (ДВ бр. 29/2020): „… ЗА ПОКУПКИ ПО ЧЛ. 96, АЛ. 2 И 3 ОТ ЗАКОНА ЗА
    ОБЩЕСТВЕНИТЕ ПОРЪЧКИ“ cites the ЗОП, not the правилник's own repealed чл. 96."""
    from murtvi.legal.paths import parse_path, path_slug
    from murtvi.refs.extract import extract_refs
    from murtvi.refs.registry import load_registry

    t = ("ЧАСТ Ж ИНФОРМАЦИЯ, КОЯТО ПРЕДОСТАВЯТ ЦЕНТРАЛНИТЕ ОРГАНИ ЗА ПОКУПКИ ПО ЧЛ. 96, АЛ. 2 И "
         "3 ОТ ЗАКОНА ЗА ОБЩЕСТВЕНИТЕ ПОРЪЧКИ 1. Мерки")  # fmt: skip
    rs = extract_refs(t, act="ppzop", src=parse_path("приложение № 3"), registry=load_registry(),
                      exists=lambda p: True)  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in rs] == [
        ("zop", "chl-96/al-2"),
        ("zop", "chl-96/al-3"),
    ]


def test_two_articles_joined_by_a_comma_and() -> None:
    """НК чл. 174а, ал. 2: „в нарушение на чл. 12, ал. 3, и 13, ал. 1 от Закона за
    събранията, митингите и манифестациите“ — чл. 13, ал. 1, not an „ал. 1“ alone."""
    from murtvi.legal.paths import parse_path, path_slug
    from murtvi.refs.extract import extract_refs
    from murtvi.refs.registry import load_registry

    t = "в нарушение на чл. 12, ал. 3, и 13, ал. 1 от Закона за нещо проведе"
    rs = extract_refs(t, act="nk", src=parse_path("чл. 174а, ал. 2"), registry=load_registry(),
                      exists=lambda p: True)  # fmt: skip
    assert [path_slug(r.path) for r in rs] == ["chl-12/al-3", "chl-13/al-1"]
