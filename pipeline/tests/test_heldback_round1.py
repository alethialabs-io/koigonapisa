# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Engine causes of the held-back automatic laws, round 1 (`scale-heldback-1`, docs/SCALE.md).

Each test is one ДВ form a held-back law's failed steps showed; the base and the amending
act are cut down to the units it needs."""

from __future__ import annotations

from typing import Any

from murtvi.amend.engine import ActState, Change, Step, apply_group
from murtvi.amend.instructions import ops_for_act, split_instructions
from murtvi.bulk import census, recipes, scan
from murtvi.bulk import pre2003 as pre
from murtvi.model import Segment
from murtvi.parse.amending import AmendOp
from murtvi.parse.dvpdf import raw_lines, vocabulary
from murtvi.parse.structure import parse_structure

TITLE = "Закон за примерните препратки"


def _run(base: list[str], zid: list[str]) -> tuple[ActState, list[Step]]:
    st = ActState.from_parsed(parse_structure(["ЗАКОН", "за примерните препратки", *base])[0],
                              "base")  # fmt: skip
    head = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки"]
    tops = split_instructions([*head, *zid, "Законът е приет от 99-ото Народно събрание."])
    located, _ = ops_for_act(tops, own=True, target_title=TITLE)
    groups: dict[str, list[AmendOp]] = {}
    for loc in located:
        groups.setdefault(loc.top.label, []).append(loc.op)
    steps: list[Step] = []
    for i, ops in enumerate(groups.values(), start=1):
        ch = Change("amended", "zid", (Segment(t="sec", n=i),), f"§ {i}")
        steps += apply_group(st, [(o, ch) for o in ops])
    return st, steps


def _ok(steps: list[Step]) -> None:
    assert [(s.op.raw, s.reason) for s in steps if not s.ok] == []


def _live(st: ActState) -> dict[str, str]:
    return {n.slug: n.heading or n.text for n in st.ordered() if n.status == "live"}


def test_the_text_to_the_end_of_a_sentence() -> None:
    """ДВ бр. 40/2007, § 1 (ЗВВ (1998) чл. 4, т. 1): „в изречение първо след думата „рецепта“
    се поставя точка и текстът до края се заличава, а изречение второ се изменя така: …“:
    the end of sentence one, not of the point; sentence two is still there to change."""
    st, steps = _run(
        ["Чл. 4. Ветераните имат право на:",
         "1. лекарства по лична рецепта, като заплащат 25 на сто. Останалите 75 на сто са за "
         "сметка на бюджета;"],
        ["§ 1. В чл. 4, т. 1 в изречение първо след думата „рецепта“ се поставя точка и "
         "текстът до края се заличава, а изречение второ се изменя така: „Средствата са за "
         "сметка на държавния бюджет“."],
    )  # fmt: skip
    _ok(steps)
    assert st.nodes["chl-4/t-1"].text.startswith(
        "лекарства по лична рецепта. Средствата са за сметка на държавния бюджет"
    )


def test_na_kraya_for_nakraya() -> None:
    """ДВ бр. 54/2002, § 6 (ЗБДС чл. 60): „В чл. 60 на края се поставя запетая и се добавя
    „…“."""
    st, steps = _run(["Чл. 60. Документите се издават."],
                     ["§ 1. В чл. 60 на края се поставя запетая и се добавя „с изключение на "
                      "тези по чл. 59“."])  # fmt: skip
    _ok(steps)
    assert st.nodes["chl-60"].text == "Документите се издават, с изключение на тези по чл. 59."


def test_the_new_point_on_the_instructions_own_line() -> None:
    """ДВ бр. 103/2004, § 2 (ЗБДС): „В § 1 „Допълнителна разпоредба“ се създава т. 15: „15.
    „Членове на семействата“ са …“ on one line."""
    st, steps = _run(
        ["Чл. 1. Едно.", "ДОПЪЛНИТЕЛНА РАЗПОРЕДБА", "§ 1. По смисъла на този закон:",
         "1. „Едно“ е едно.", "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ", "§ 2. В сила."],
        ["§ 1. В § 1 „Допълнителна разпоредба“ се създава т. 2: „2. „Членове на семействата“ "
         "са съпрузите.“"],
    )  # fmt: skip
    _ok(steps)
    assert st.nodes["dr/par-1/t-2"].text == "„Членове на семействата“ са съпрузите."


def test_a_zone_created_with_its_paragraphs() -> None:
    """ДВ бр. 71/2003, § 5 (ЗСКИ): „След чл. 14 се създават „Допълнителни разпоредби“ с нови
    §1 и 2:“ in a law whose ПЗР has a § 1 and a § 2: the new §§ are the ДР's."""
    st, steps = _run(
        ["Чл. 14. Четиринадесет.", "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ", "§ 1. В сила.",
         "§ 2. Изпълнение."],
        ["§ 5. След чл. 14 се създават „Допълнителни разпоредби“ с нови §1 и 2:",
         "„§ 1. (1) Агенцията за приватизация е органът.", "(2) Друго.",
         "§ 2. Агенцията за приватизация е второ.“",
         "§ 6. В § 1, ал. 1 от допълнителните разпоредби след думите „Агенцията за "
         "приватизация“ се добавя „и следприватизационен контрол“."],
    )  # fmt: skip
    _ok(steps)
    assert st.nodes["dr/par-1/al-1"].text.startswith("Агенцията за приватизация и след")
    assert st.nodes["pzr/par-1"].text == "В сила."


def test_changed_thus_by_its_letters() -> None:
    """ДВ бр. 49/1999, § 13, т. 1 (ЗВСГЗГФ): „Параграф 3 се изменя така: а) досегашният текст
    става ал. 1; б) създава се ал. 2: „(2) …““: no new text of its own, the changes are its
    letters."""
    st, steps = _run(
        ["Чл. 1. Едно.", "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ", "§ 2. В сила.",
         "§ 3. Продажбата е свободна."],
        ["§ 13. В преходните и заключителните разпоредби се правят следните изменения и "
         "допълнения:", "1. Параграф 3 се изменя така:", "а) досегашният текст става ал. 1;",
         "б) създава се ал. 2:", "„(2) При продажба се прилага чл. 33.“"],
    )  # fmt: skip
    _ok(steps)
    assert _live(st)["pzr/par-3/al-1"] == "Продажбата е свободна."
    assert _live(st)["pzr/par-3/al-2"] == "При продажба се прилага чл. 33."


_ZEZ = ["Глава първа", "ОБЩИ", "Чл. 1. Едно.", "Глава втора", "ДЕЙНОСТ", "Чл. 2. Две.",
        "Глава трета", "СЪВЕТ", "Чл. 3. Три.", "ДОПЪЛНИТЕЛНА РАЗПОРЕДБА",
        "§ 1. По смисъла на този закон:", "1. „Едно“ означава едно.",
        "2. „Две“ означава две.", "3. „Три“ означава риск.",
        "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ", "§ 2. В сила.", "§ 3. Изпълнение."]  # fmt: skip


def test_the_sole_paragraph_of_a_zone() -> None:
    """ДВ бр. 112/2001, § 22 (ЗЕЗ): „В допълнителната разпоредба …: 1. Досегашният § 1 става
    параграф единствен. 2. Точка 2 се изменя така: …“, and later „В параграф единствен на
    допълнителната разпоредба се създават т. …“ (бр. 92/2004): the zone's one §, § 1."""
    st, steps = _run(_ZEZ, [
        "§ 22. В допълнителната разпоредба се правят следните изменения и допълнения:",
        "1. Досегашният § 1 става параграф единствен.", "2. Точка 2 се изменя така:",
        "„2. „Две“ е друго.“", "3. Създава се нова т. 3:", "„3. „Нова“ е нова.“",
        "4. Досегашната т. 3 става т. 4 и в нея думата „означава“ се заменя с „е“.",
        "§ 24. Параграфи 2 и 3 се отменят.",
        "§ 25. В параграф единствен на допълнителната разпоредба се създава т. 5:",
        "„5. „Пет“ е пет.“"])  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["dr/par-1/t-2"] == "„Две“ е друго."
    assert live["dr/par-1/t-3"] == "„Нова“ е нова."
    assert live["dr/par-1/t-4"] == "„Три“ е риск."
    assert live["dr/par-1/t-5"] == "„Пет“ е пет."


def test_a_chapters_heading_struck_and_a_zones_title_struck() -> None:
    """ДВ бр. 112/2001 (ЗЕЗ): „§ 5. Наименованието „Глава втора Дейност …“ се заличава.“ (the
    articles go on in глава първа), „§ 13. Досегашната глава трета става глава втора.“, „§ 23.
    Заглавието „Преходни и заключителни разпоредби“ се заличава.“ (a zone is no unit)."""
    st, steps = _run(_ZEZ, [
        "§ 5. Наименованието „Глава втора Дейност“ се заличава.",
        "§ 13. Досегашната глава трета става глава втора.",
        "§ 23. Заглавието „Преходни и заключителни разпоредби“ се заличава."])  # fmt: skip
    _ok(steps)
    assert st.nodes["glava-2"].heading == "СЪВЕТ" and st.nodes["glava-2"].status == "live"
    assert st.nodes["chl-2"].parent == "glava-1"
    assert st.nodes["chl-3"].parent == "glava-2"


def test_a_chapter_replaced_whole() -> None:
    """ДВ бр. 95/2005, § 2 and § 33 (ЗИ): „Глава втора се изменя така: „Глава втора …“" and
    „В глава шеста раздел III се изменя така: „Раздел III …“": the heading with every unit
    under it; later laws amend the new articles (чл. 10а, 10е of ЗИ)."""
    st, steps = _run(
        ["Глава първа", "ОБЩИ", "Чл. 1. Едно.", "Глава втора", "УПРАВЛЕНИЕ", "Чл. 8. Осем.",
         "Чл. 9. Девет.", "Глава трета", "ДРУГИ", "Чл. 11. Единадесет.", "Глава шеста",
         "БУТИЛКИ", "Раздел I", "Първи", "Чл. 60. Шестдесет.", "Раздел III", "Трети",
         "Чл. 67. Стар.", "Чл. 68. Стар 68.", "Раздел IV", "Четвърти", "Чл. 70. Седемдесет."],
        ["§ 2. Глава втора се изменя така:", "„Глава втора", "ДЪРЖАВНО УПРАВЛЕНИЕ",
         "Раздел I", "Политика", "Чл. 8. (1) Нов осем.", "(2) Още.", "Раздел II", "Органи",
         "Чл. 10. Нов десет.", "Чл. 10а. Десет а.“",
         "§ 3. В чл. 10а думите „Десет а“ се заменят с „Десет А“.",
         "§ 33. В глава шеста раздел III се изменя така:", "„Раздел III", "Одобряване",
         "Чл. 67. Нов.", "Чл. 69. Уведомяват.“"],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["glava-2"] == "ДЪРЖАВНО УПРАВЛЕНИЕ" and live["chl-10a"] == "Десет А."
    assert "chl-9" not in live and "chl-68" not in live
    assert st.nodes["chl-10"].parent == "glava-2/razdel-2"
    assert live["glava-6/razdel-3"] == "Одобряване" and live["chl-67"] == "Нов."
    assert st.nodes["chl-69"].parent == "glava-6/razdel-3"
    assert st.nodes["chl-70"].parent == "glava-6/razdel-4"


def _rec(id_mat: int, date: str, number: int, title: str, lines: list[str]) -> dict[str, Any]:
    return {
        "id_mat": id_mat, "id_obj": id_mat // 10, "number": number, "year": int(date[:4]),
        "date": date, "issuer": "Народно събрание", "title": title, "kind": "zid",
        "mentions": [vars(m) for m in scan.mentions(lines)], "dispositive": [],
    }  # fmt: skip


def test_a_renamed_law_keeps_the_amendments_made_under_its_former_title() -> None:
    """ЗБЛД, promulgated in 1998 as the „Закон за българските документи за самоличност“ and
    renamed by ДВ бр. 82/2009, was two acts of the census, each with half of the amending
    laws, the former title cited by other laws after the rename; ЗСОЛЛДМ's amendments of
    2004 – 2007, made under its former title, were left out of its recipe."""
    old, new = (
        "Закона за българските документи за самоличност",
        "Закона за българските лични документи",
    )
    recs = [
        _rec(10, "2004-03-01", 30, f"Закон за изменение на {old}",
             ["ЗАКОН", f"за изменение на {old}", "(обн., ДВ, бр. 93 от 1998 г.)",
              "§ 1. В чл. 5 думата „и“ се заличава."]),
        _rec(20, "2009-10-16", 82, f"Закон за изменение и допълнение на {old}",
             ["ЗАКОН", f"за изменение и допълнение на {old}",
              "(обн., ДВ, бр. 93 от 1998 г.; изм., бр. 30 от 2004 г.)",
              "§ 1. Наименованието на закона се изменя така: „Закон за българските лични "
              "документи“."]),
        _rec(30, "2011-05-01", 40, f"Закон за изменение на {new}",
             ["ЗАКОН", f"за изменение на {new}",
              "(обн., ДВ, бр. 93 от 1998 г.; изм., бр. 30 от 2004 г. и бр. 82 от 2009 г.)",
              "§ 1. В чл. 6 думата „и“ се заличава."]),
        *(_rec(40 + k, f"201{3 + k}-02-01", 10 + k, "Закон за публичните финанси",
               ["ЗАКОН", "за публичните финанси", f"§ 9. Документите по {old} (обн., ДВ, бр. "
                "93 от 1998 г.; изм., бр. 82 от 2009 г.) се представят."])
          for k in range(3)),
        # another law of the same issue, seen after the former title's last citation
        _rec(50, "2015-07-28", 60, "Закон за изменение на Закона за зърното",
             ["ЗАКОН", "за изменение на Закона за съхранение и търговия със зърно",
              "(обн., ДВ, бр. 93 от 1998 г.)", "§ 1. Член 3 се отменя."]),
        _rec(60, "2020-01-10", 5, f"Закон за изменение на {new}",
             ["ЗАКОН", f"за изменение на {new}", "(обн., ДВ, бр. 93 от 1998 г.; изм., бр. 30 от "
              "2004 г., бр. 82 от 2009 г. и бр. 40 от 2011 г.)", "§ 1. Член 7 се отменя."]),
    ]  # fmt: skip
    acts = census.build(recs)
    keep, _ = census.in_force(acts, html_from="2005-01-01")
    assert "Закон за българските документи за самоличност" not in {a.title for a in keep}
    a = next(x for x in acts if x.key == "закон за българските лични документи")
    g = recipes.generate(a, {r["id_mat"]: r for r in recs}, [], through="2026-12-15")
    assert [e["idMat"] for e in g.amendments] == [10, 20, 30, 60]
    assert g.unresolved == []
    assert old in a.former and old not in a.names  # a form of its name, never its title
    (k,) = [x for x in keep if x.id == a.id]
    assert k.title == "Закон за българските лични документи" and old in k.names


def test_the_annexes_after_the_chairs_line() -> None:
    """ДВ бр. 45/2002, ЗЗКИ: „Председател на Народното събрание:“ / „Огнян Герджиков“ /
    „Приложение № 1“ / „към чл. 25“ / … / „I. Информация, свързана с отбраната на“ /
    „страната“ / „1. …“ / … / „ПРЕЗИДЕНТ“: the annexes are the law's, in раздели by their
    Roman numbers, as the laws amending them name them („в приложение № 1, раздел II, т. 5“);
    the issue's next section ends them."""
    raw = raw_lines("\n".join([
        "УКАЗ № 138", "На основание чл. 98, т. 4 от Конституцията на Република България",
        "П О С Т А Н О В Я В А М :", "Да се обнародва в „Държавен вестник“ Законът за защита на",
        "класифицираната информация, приет от ХХХIХ Народно събрание на 24 април 2002 г.",
        "Издаден в София на 26 април 2002 г.", "Президент на републиката: Георги Първанов",
        "ЗАКОН", "за защита на класифицираната информация", "Глава първа",
        "ОБЩИ ПОЛОЖЕНИЯ", "Чл. 1. Едно.",
        "Чл. 2. Информацията по приложение № 1 е държавна тайна.",
        "Законът е приет от ХХХIХ Народно събрание на 24 април 2002 г.",
        "Председател на Народното събрание:", "Огнян Герджиков", "", "Приложение № 1",
        "към чл. 25", "", "Списък на категориите информация", "",
        "I. Информация, свързана с отбраната на", "страната", "1. Структура на органите.",
        "2. Местоположение на пунктовете.", "ДЪРЖАВЕН", "ВЕСТНИК", "С Т Р . 37",
        "II. Информация, свързана с външната поли-", "тика", "1. Преговори.",
        "2. Разузнаване.", "", "ПРЕЗИДЕНТ", "НА РЕПУБЛИКАТА", "", "УКАЗ № 120",
        "На основание чл. 98, т. 8 от Конституцията"]))  # fmt: skip
    (b,) = pre.blocks(raw)
    c = pre.cut(raw, b, (45, 2002), vocabulary(raw), amending=False)
    assert c.problems == []
    law = c.lines[c.lines.index("ЗАКОН") :]
    units = {u.slug: u for u in parse_structure(law)[0].units}
    assert units["pril-1/razdel-2"].heading == "Информация, свързана с външната политика"
    assert " ".join(units["pril-1/razdel-2/t-1"].text_lines) == "Преговори."
    assert " ".join(units["pril-1/razdel-1/t-2"].text_lines) == "Местоположение на пунктовете."
    assert c.lines[-1] == "2. Разузнаване." and "ПРЕЗИДЕНТ" not in " ".join(c.lines)
    # an amending act's annexes stay out of its cut, which is another file: one block of an
    # issue is a law and another law's amending act (ДВ бр. 45/2002, ЗЗКИ's ПЗР)
    am = pre.cut(raw, b, (45, 2002), vocabulary(raw), amending=True)
    assert "Приложение № 1" not in am.lines
    assert pre.text_path(c.issue, c.block, c.annexed) != pre.text_path(am.issue, am.block,
                                                                       am.annexed)  # fmt: skip


def test_the_acts_title_changed_and_a_capitals_headings_words() -> None:
    """ДВ бр. 114/2003 (ЗЗВВХВС): „§ 1. Наименованието на закона се изменя така: …“ (the
    title is no unit: nothing to apply), „§ 22. В наименованието на глава шеста запетаята
    след думата „вещества“ се заменя със съюза „и“, а думите „и продукти“ се заличават.“
    (both edits in the heading, set in capitals)."""
    st, steps = _run(
        ["Глава шеста", "ВНОС НА ВЕЩЕСТВА, ПРЕПАРАТИ И ПРОДУКТИ", "Чл. 29. Внос."],
        ["§ 1. Наименованието на закона се изменя така: „Закон за другите препратки“.",
         "§ 22. В наименованието на глава шеста запетаята след думата „вещества“ се заменя "
         "със съюза „и“, а думите „и продукти“ се заличават.",
         "§ 40. В наименованието на закона думата „другите“ се заменя с „третите“."],
    )  # fmt: skip
    _ok(steps)
    assert (st.nodes["glava-6"].heading or "").upper() == "ВНОС НА ВЕЩЕСТВА И ПРЕПАРАТИ"
    assert [s.warnings for s in steps if not s.op.targets] == [
        ["the act's title changed: not a unit, nothing to apply"]] * 2  # fmt: skip


def test_the_old_paragraphs_renumbered_beside_a_zone_just_created() -> None:
    """ДВ бр. 71/2003 (ЗСКИ): „§ 5. … се създават „Допълнителни разпоредби“ с нови §1 и 2“,
    „§ 6. Досегашните §1 и 2 стават съответно §2а и 2б.“: the ПЗР's, which the law found."""
    st, steps = _run(
        ["Чл. 14. Четиринадесет.", "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ", "§ 1. В сила.",
         "§ 2. Изпълнение."],
        ["§ 5. След чл. 14 се създават „Допълнителни разпоредби“ с нови §1 и 2:",
         "„§ 1. Едно ново.", "§ 2. Две нови.“",
         "§ 6. Досегашните §1 и 2 стават съответно §2а и 2б."],
    )  # fmt: skip
    _ok(steps)
    live = _live(st)
    assert live["pzr/par-2a"] == "В сила." and live["pzr/par-2b"] == "Изпълнение."
    assert live["dr/par-1"] == "Едно ново."


def test_two_paragraphs_trade_two_articles_numbers() -> None:
    """ДВ бр. 114/2003 (ЗЗВВХВС): „§ 33. Досегашният чл. 29 става чл. 30 и се изменя така: …
    § 34. Досегашният чл. 30 става чл. 29 и в него … думите „и продукти“ се заличават.“"""
    from murtvi.export.build import consolidate_sources
    from murtvi.model import DvIssue
    from murtvi.timeline import Source

    def src(sid: str, number: int, date: str, title: str = TITLE) -> Source:
        return Source(id=sid, title=title, short="ЗПП", dv=DvIssue(year=int(date[:4]),
                      number=number, date=date), url="u", sha256="0" * 64, id_mat=0)  # fmt: skip

    base = ["ЗАКОН", "за примерните препратки", "Чл. 28. Едно.", "Чл. 29. Двадесет и девет.",
            "Чл. 30. Внос на вещества и продукти.", "Чл. 31. Последен."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "(обн., ДВ, бр. 12 от 2019 г.)",
           "§ 33. Досегашният чл. 29 става чл. 30 и се изменя така:", "„Чл. 30. Нов тридесет.“",
           "§ 34. Досегашният чл. 30 става чл. 29 и в него думите „и продукти“ се заличават.",
           "§ 35. Законът влиза в сила от 1 юли 2023 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), base),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", zid[0].title() + " " + zid[1]), zid)],
    )  # fmt: skip
    assert c.history.steps and all(s.ok for _, s in c.history.steps), [
        s.reason for _, s in c.history.steps
    ]
    text = {s: v[-1].node.text for s, v in c.history.versions.items()}
    assert text["chl-29"] == "Внос на вещества." and text["chl-30"] == "Нов тридесет."
