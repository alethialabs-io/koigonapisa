# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""ЗДДС against НАП's consolidated text (#107): each difference settled by its ДВ op."""

from __future__ import annotations

from murtvi.amend.engine import ActState
from murtvi.export.build import consolidate_sources
from murtvi.legal.paths import parse_slug, path_slug
from murtvi.parse.amending import AmendOp, _Ctx, classify_text
from murtvi.timeline import Source

TITLE = "Закон за примерните препратки"
ZID = "Закон за изменение и допълнение на Закона за примерните препратки"


def src(sid: str, number: int, date: str, title: str = TITLE) -> Source:
    from murtvi.model import DvIssue

    return Source(id=sid, title=title, short="ЗПП", dv=DvIssue(year=int(date[:4]),
                  number=number, date=date), url="u", sha256="", id_mat=0)  # fmt: skip


def ops(text: str, ctx: str = "") -> list[tuple[str, list[str], bool, str | None]]:
    got, _ = classify_text(text, _Ctx(None, parse_slug(ctx) if ctx else (), None))
    return [(o.kind, [path_slug(t) for t in o.targets], o.everywhere, o.note) for o in got]


def test_the_remaining_texts_of_the_law_is_everywhere() -> None:
    # ДВ бр. 94/2010, § 29: "В останалите текстове от закона думата „Общността“ се заменя с
    # „Европейския съюз“"
    got = ops("В останалите текстове от закона думата „Общността“ се заменя с „Европейския съюз“.")
    assert got and all(everywhere for _, _, everywhere, _ in got)


def test_the_remaining_texts_in_the_amending_acts_own_supplementary_provision() -> None:
    from murtvi.amend.instructions import ops_for_act, split_instructions

    # ДВ бр. 94/2010: "Допълнителна разпоредба / § 29. В останалите текстове от закона
    # думата „Общността“ се заменя с „Европейския съюз“"
    lines = ["ЗАКОН", "за изменение и допълнение на Закона за проба",
             "§ 1. В чл. 1 думата „а“ се заменя с „б“.", "Допълнителна разпоредба",
             "§ 2. В останалите текстове от закона думата „Общността“ се заменя с "
             "„Европейския съюз“, а думите „в рамките на Общността или извън нея“ се заменят "
             "с „в рамките на Европейския съюз или извън него“.",
             "Преходни и заключителни разпоредби",
             "§ 3. Законът влиза в сила от 1 януари 2011 г."]  # fmt: skip
    located, _ = ops_for_act(split_instructions(lines), own=True, target_title="Закон за "
                             "проба", target_genitive="Закона за проба")  # fmt: skip
    got = [(x.op.old, x.op.everywhere) for x in located]
    assert got == [
        ("а", False),
        ("в рамките на Общността или извън нея", True),
        ("Общността", True),
    ]


def test_everywhere_inside_a_list_of_units() -> None:
    # ДВ бр. 105/2014, § 26: "В чл. 60, ал. 1 и 3, чл. 88, ал. 4 навсякъде, чл. 89, ал. 1, …"
    got = ops("В чл. 60, ал. 1 и 3, чл. 88, ал. 4 навсякъде, чл. 89, ал. 1 и чл. 168, ал. 5, "
              "т. 2 думите „републиканския бюджет“ се заменят с „държавния бюджет“.")  # fmt: skip
    assert got == [("replace-words", ["chl-60/al-1", "chl-60/al-3", "chl-88/al-4",
                    "chl-89/al-1", "chl-168/al-5/t-2"], True, None)]  # fmt: skip


def test_the_lead_in_and_the_points_are_one_op_each() -> None:
    # ЗВЕРБ (ДВ бр. 70/2024), § 37, т. 16: "В чл. 152, ал. 5 в текста преди т. 1 и в т. 1 и
    # 2 думите „левовата равностойност на“ се заличават"
    got = ops("В чл. 152, ал. 5 в текста преди т. 1 и в т. 1 и 2 думите „левовата "
              "равностойност на“ се заличават.")  # fmt: skip
    assert got == [
        ("delete-words", ["chl-152/al-5/t-1"], False, "lead text"),
        ("delete-words", ["chl-152/al-5/t-1", "chl-152/al-5/t-2"], False, None),
    ]


def test_before_point_one_inside_point_one_is_its_own_lead_in() -> None:
    # ДВ бр. 104/2020, § 60: "1. В т. 1: а) в текста преди т. 1 думите „спази реда или
    # начина за“ се заличават" (ЗДДС чл. 186, ал. 1, т. 1)
    got = ops("в текста преди т. 1 думите „спази реда или начина за“ се заличават;",
              "chl-186/al-1/t-1")  # fmt: skip
    assert got == [("delete-words", ["chl-186/al-1/t-1/b-a"], False, "lead text")]


def test_quoted_terms_of_a_list() -> None:
    edit = ActState._edit
    # ДВ бр. 58/2016, § 97 (ЗДДС § 1, т. 36 ДР)
    t = "„Свободна зона“, „свободен склад“, „митнически режим“ са понятията"
    i = t.index("свободен склад")
    op = AmendOp(kind="delete-words", unit="", raw="", old="свободен склад")
    assert edit(t, i, "свободен склад", op) == "„Свободна зона“, „митнически режим“ са понятията"
    # ДВ бр. 99/2011, § 21 (т. 37): "думите „Турист“, „хотелиер“, „туроператор“ се заменят с
    # „Туроператор“"
    u = "„Турист“, „хотелиер“, „туроператор“, „туристически агент“ са"
    for w in ("Турист", "хотелиер", "туроператор"):
        op = AmendOp(kind="replace-words", unit="", raw="", old=w, new="Туроператор")
        u = edit(u, u.index(f"„{w}“") + 1, w, op)
    assert u == "„Туроператор“, „туристически агент“ са"


def test_a_change_of_the_next_unit_creates_it_and_a_sentence_opening_with_a_term() -> None:
    base = ["ЗАКОН", "за примерните препратки",
            "Чл. 1. (1) Първа.", "(2) Втора. Друго второ.",
            "Чл. 2. (1) Ако:", "1. не спази реда за:", "а) едно;", "б) друго.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен "
            "вестник“."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "(обн., ДВ, бр. 12 от 2019 г.)",
           # ДВ бр. 104/2020, § 5: "В чл. 17 ал. 5 се изменя така:" (чл. 17 had ал. 1 – 4)
           "§ 1. В чл. 1 ал. 3 се изменя така:", "„(3) Трета.“",
           # ДВ бр. 115/2025, § 61 (§ 1, т. 11 ДР): the outer quote dropped
           "§ 2. В чл. 1, ал. 2 изречение първо се изменя така: „Лице“ е лице, което живее.“",
           "§ 3. В чл. 2, ал. 1:", "1. В т. 1:",
           "а) в текста преди т. 1 думите „спази реда за“ се заличават;",
           "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 4. Законът влиза в сила от 1 юли 2023 г.",
           "Законът е приет от 49-ото Народно събрание на 1 юни 2023 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), base),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", ZID), zid)],
    )  # fmt: skip
    text = {s: v[-1].node.text for s, v in c.history.versions.items()}
    assert text["chl-1/al-3"] == "Трета."
    assert text["chl-1/al-2"] == "„Лице“ е лице, което живее. Друго второ."
    assert text["chl-2/al-1/t-1"] == "не:"
    assert all(s.ok for _, s in c.history.steps)


def test_without_everywhere_the_first_occurrence_or_the_one_after_the_anchor() -> None:
    base = ["ЗАКОН", "за примерните препратки",
            "Чл. 1. При смърт на регистрирано по този закон лице, което не е регистрирано по "
            "този закон, лицето се регистрира по този закон.",
            "Чл. 2. Конкурс за проект е процедура за обработката на данни план или проект. "
            "Конкурсът за проект е открит.",
            "Чл. 3. Писмено или факс, както и по пощата или факс.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен "
            "вестник“."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "(обн., ДВ, бр. 12 от 2019 г.)",
           # ДВ бр. 115/2025, § 39 (ЗДДС чл. 132а, ал. 1): the first only
           "§ 1. В чл. 1 думите „този закон“ се заменят с „чл. 100, ал. 1“.",
           # ДВ бр. 86/2018, § 7 (ЗОП чл. 18, ал. 8): the one after „данни“
           "§ 2. В чл. 2 след думата „данни“ се поставя запетая, а думата „проект“ се "
           "заменя с „идеен проект“.",
           # ДВ бр. 88/2023, § 53 (ЗОП чл. 199, ал. 2, т. 2): „навсякъде“ inside
           "§ 3. В чл. 3 думата „Писмено“ се заличава и навсякъде думите „или факс“ се "
           "заменят с „и факс“.",
           "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 4. Законът влиза в сила от 1 юли 2023 г.",
           "Законът е приет от 49-ото Народно събрание на 1 юни 2023 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), base),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", ZID), zid)],
    )  # fmt: skip
    text = {s: v[-1].node.text for s, v in c.history.versions.items()}
    assert text["chl-1"] == (
        "При смърт на регистрирано по чл. 100, ал. 1 лице, което не е регистрирано по този "
        "закон, лицето се регистрира по този закон."
    )
    assert text["chl-2"] == (
        "Конкурс за проект е процедура за обработката на данни, план или идеен проект. "
        "Конкурсът за проект е открит."
    )
    assert "или факс" not in text["chl-3"]
    warnings = [w for _, s in c.history.steps for w in s.warnings]
    assert any("the first changed" in w for w in warnings)


def test_a_recipe_override_reads_an_ambiguous_op_everywhere() -> None:
    from dataclasses import replace as dc_replace

    from murtvi.export.build import Recipe

    # ДВ бр. 110/2026, § 32, т. 1 (ЗДДС чл. 113, ал. 4): one deadline written three times
    base = ["ЗАКОН", "за примерните препратки",
            "Чл. 1. (1) Първа.", "(2) До 5 дни от събитието, до 5 дни от плащането и до 5 дни "
            "от акта.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен "
            "вестник“."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "(обн., ДВ, бр. 12 от 2019 г.)",
           "§ 1. В чл. 1 се правят следните изменения:",
           "1. В ал. 2 думите „5 дни“ се заменят с „10 дни“.",
           "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 2. Законът влиза в сила от 1 юли 2023 г.",
           "Законът е приет от 49-ото Народно събрание на 1 юни 2023 г."]  # fmt: skip
    am = dc_replace(src("zid-zpp-2023-50", 50, "2023-06-20", ZID), id_mat=777)
    override = {"instruction": "§ 1, т. 1", "everywhere": True, "ambiguous": True, "reason": "r"}
    recipe = Recipe("zpp", {}, [{"idMat": 777, "overrides": [override]}])

    def run(r: Recipe | None) -> str:
        c = consolidate_sources(
            slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
            base=(src("zpp", 12, "2019-02-08"), base), amendments=[(am, zid)], recipe=r,
        )  # fmt: skip
        return c.history.versions["chl-1/al-2"][-1].node.text

    assert run(None).count("10 дни") == 1
    assert run(recipe).count("10 дни") == 3


def test_a_recipe_override_marks_a_repeated_change_as_an_expected_no_op() -> None:
    from dataclasses import replace as dc_replace

    from murtvi.export.build import Recipe

    # ДВ бр. 19/2015, § 11 (ЗДвП) repeats a rename ДВ бр. 14/2015, § 40 made everywhere (#120)
    base = ["ЗАКОН", "за примерните препратки",
            "Чл. 1. (1) Първа.", "(2) До 10 дни от събитието.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен "
            "вестник“."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "(обн., ДВ, бр. 12 от 2019 г.)",
           "§ 1. В чл. 1 се правят следните изменения:",
           "1. В ал. 2 думите „5 дни“ се заменят с „10 дни“.",
           "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 2. Законът влиза в сила от 1 юли 2023 г.",
           "Законът е приет от 49-ото Народно събрание на 1 юни 2023 г."]  # fmt: skip
    am = dc_replace(src("zid-zpp-2023-50", 50, "2023-06-20", ZID), id_mat=777)
    recipe = Recipe("zpp", {}, [{"idMat": 777, "overrides": [
        {"instruction": "§ 1, т. 1", "redundant": True, "reason": "r"}]}])  # fmt: skip

    def run(r: Recipe | None) -> list[tuple[bool, list[str]]]:
        c = consolidate_sources(
            slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
            base=(src("zpp", 12, "2019-02-08"), base), amendments=[(am, zid)], recipe=r,
        )  # fmt: skip
        assert c.history.versions["chl-1/al-2"][-1].node.text == "До 10 дни от събитието."
        return [(s.ok, s.warnings) for _, s in c.history.steps if s.op.kind == "replace-words"]

    assert [ok for ok, _ in run(None)] == [False]
    [(ok, warnings)] = run(recipe)
    assert ok and any("expected no-op" in w for w in warnings)


def test_a_whole_quoted_sentence_then_another_instruction_is_not_a_term() -> None:
    # ДВ бр. 62/2016, § 148 (ЗСВ чл. 258, ал. 1): "изречение второ се изменя така: „През
    # време на обучението … правосъдието.“ и се създава изречение трето: „…“"
    base = ["ЗАКОН", "за примерните препратки", "Чл. 1. (1) Първо. Второ.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен "
            "вестник“."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "(обн., ДВ, бр. 12 от 2019 г.)",
           "§ 1. В чл. 1, ал. 1 изречение второ се изменя така: „Ново второ.“ и се създава "
           "изречение трето: „Трето.“",
           "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 2. Законът влиза в сила от 1 юли 2023 г.",
           "Законът е приет от 49-ото Народно събрание на 1 юни 2023 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), base),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", ZID), zid)],
    )  # fmt: skip
    assert c.history.versions["chl-1/al-1"][-1].node.text == "Първо. Ново второ. Трето."


def test_normalisers_leave_latin_words_alone() -> None:
    # ЗДДС чл. 62, ал. 5, т. 4: „VНES“ is the ДВ's own Cyrillic Н (ДВ бр. 63/2006), not ours
    from murtvi.parse.normalize import normalize_text
    from murtvi.parse.structure import cyrillic_letter

    for t in ("във VIES-декларацията", "(OB, L 347)", "(ОВ, L 347)", "раздел IIIа"):
        assert normalize_text(t) == t
        assert cyrillic_letter(t) == t


def test_an_inner_quote_the_outer_one_closed() -> None:
    # ДВ бр. 94/2012, § 34 (ЗДДС чл. 142, ал. 1): "„(1) … се вписва „режим на облагане на
    # маржа – туристически услуги.“"
    from murtvi.amend.engine import strip_outer_quotes

    got = strip_outer_quotes(["„(1) Се вписва „режим на облагане на маржа – услуги.“"])
    assert got == ["(1) Се вписва „режим на облагане на маржа – услуги“."]
    assert strip_outer_quotes(["„(1) Текст „термин“ още.“"]) == ["(1) Текст „термин“ още."]


def test_subletters_are_their_own_targets() -> None:
    # ДВ бр. 107/2020, § 4 (ЗДДС § 1, т. 2 ДР): "в буква „а“ подбуква „жж“ и в буква „б“
    # подбуква „бб“ се отменят" repeals the two подбукви, not their букви (#116)
    got = ops("В § 1, т. 2 в буква „а“ подбуква „жж“ и в буква „б“ подбуква „бб“ се отменят.")
    assert got == [("repeal", ["par-1/t-2/b-a/b-zhzh", "par-1/t-2/b-b/b-bb"], False, None)]


def test_a_recipe_override_restates_the_words_of_a_quote_slip() -> None:
    from dataclasses import replace as dc_replace

    from murtvi.export.build import Recipe

    # ДВ бр. 102/2022, § 17 (ЗДДС чл. 117, ал. 1, т. 4): "след думите „чл. 163а“ се добавя
    # „ал. 2“" where the text reads "чл. 161 и 163а"
    base = ["ЗАКОН", "за примерните препратки",
            "Чл. 1. (1) В случаите по чл. 161 и 163а – от лицето.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен "
            "вестник“."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "(обн., ДВ, бр. 12 от 2019 г.)",
           "§ 1. В чл. 1, ал. 1 след думите „чл. 163а“ се добавя „ал. 2“.",
           "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 2. Законът влиза в сила от 1 юли 2023 г.",
           "Законът е приет от 49-ото Народно събрание на 1 юни 2023 г."]  # fmt: skip
    am = dc_replace(src("zid-zpp-2023-50", 50, "2023-06-20", ZID), id_mat=778)
    override = {"instruction": "§ 1", "kind": "insert-words", "anchor": "163а",
                "new": ", ал. 2", "ambiguous": True, "reason": "r"}  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), base), amendments=[(am, zid)],
        recipe=Recipe("zpp", {}, [{"idMat": 778, "overrides": [override]}]),
    )  # fmt: skip
    text = c.history.versions["chl-1/al-1"][-1].node.text
    assert text == "В случаите по чл. 161 и 163а, ал. 2 – от лицето."


def test_words_of_a_subletter_apply_to_the_subletter() -> None:
    # ЗВЕРБ (ДВ бр. 70/2024), § 34 (ДОПК чл. 142н, ал. 3, т. 1, б. „в“)
    got = ops("В чл. 142н, ал. 3, т. 1, буква „в“, подбуква „аа“ думите „левовата "
              "равностойност“ се заменят с „равностойността в евро“.")  # fmt: skip
    assert got == [("replace-words", ["chl-142n/al-3/t-1/b-v/b-aa"], False, None)]


def test_points_created_in_the_new_alineya() -> None:
    # ДВ бр. 63/2017, § 2 (НПК чл. 25): "Досегашният текст става ал. 1 и в нея се създават
    # т. 4 и 5:"
    ctx = _Ctx(None, parse_slug("chl-25"), None)
    text = "Досегашният текст става ал. 1 и в нея се създават т. 4 и 5:"
    got, _ = classify_text(text, ctx, payload=["„4. а;", "5. б.“"])
    assert [path_slug(t) for o in got if o.kind == "insert" for t in o.targets] == [
        "chl-25/al-1/t-4", "chl-25/al-1/t-5"]  # fmt: skip
