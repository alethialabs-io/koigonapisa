# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Engine round 2 (`scale-engine-2`): each rule with the ДВ wording that called for it."""

from __future__ import annotations

from murtvi.bulk.scan import mentions, name_key
from murtvi.legal.paths import parse_path, path_slug
from murtvi.refs.extract import UNRESOLVED, extract_refs
from murtvi.refs.registry import load_registry

REG = load_registry()


def _refs(text: str, src: str, have: set[str] | None = None) -> list[tuple[str, str]]:
    rs = extract_refs(
        text,
        act="self",
        src=parse_path(src),
        registry=REG,
        exists=(lambda p: True) if have is None else (lambda p: path_slug(p) in have),
    )
    return [(r.act, path_slug(r.path)) for r in rs]


# ---------------------------------------------------------------- census: a dated title


def test_a_title_with_a_date_in_words_is_named():
    """ДВ бр. 44/2020, § 12 of the ЗИД на ЗЗдр amends ЗМДВИПОРНСМГ; the „13 март 2020 г.“
    of its title is no end of a sentence. Without it the act lost every amendment made
    in another law's ПЗР (бр. 38, 44, 55, 64, 71 … of 2020: 20 % of its steps failed)."""
    ln = (
        "§ 12. В Закона за мерките и действията по време на извънредното положение, обявено с "
        "решение на Народното събрание от 13 март 2020 г. (обн., ДВ, бр. 28 от 2020 г.; изм., "
        "бр. 34 и 38 от 2020 г.) се правят следните изменения и допълнения:"
    )
    got = [(m.key, m.role) for m in mentions([ln])]
    key = name_key(
        "Закон за мерките и действията по време на извънредното положение, обявено с решение "
        "на Народното събрание от 13 март 2020 г."
    )
    assert got == [(key, "amend")]
    later = (
        "§ 4. В Закона за мерките и действията по време на извънредното положение, обявено с "
        "решение на Народното събрание от 13 март 2020 г., и за преодоляване на последиците "
        "(обн., ДВ, бр. 28 от 2020 г.; изм., бр. 34, 38, 44 и 54 от 2020 г.) в чл. 12 се "
        "правят следните изменения:"
    )
    assert [m.role for m in mentions([later])] == ["amend"]


def test_the_date_of_a_numbered_act_still_ends_the_name():
    """„Закона за медиацията и Наредба № 10 от 30 октомври 2023 г. …“ names two acts."""
    ln = (
        "§ 3. Съгласно Закона за медиацията и Наредба № 10 от 30 октомври 2023 г. за подбора "
        "на медиаторите (ДВ, бр. 95 от 2023 г.) медиаторите се вписват."
    )
    assert not [m for m in mentions([ln]) if "медиацията" in m.key]
    # nor does a date after words that are no law's title
    ln = (
        "§ 2. Конвенцията, ратифицирана от Република България със закон от 15 март 2002 г. "
        "(ДВ, бр. 30 от 2002 г.), се прилага."
    )
    assert not [m for m in mentions([ln]) if "2002 г" in m.key]


# ---------------------------------------------------------------- references


def test_points_of_a_titled_text_in_an_annex():
    """ЗЕЗ чл. 6, ал. 2 and чл. 7, ал. 3 (ДВ бр. 41/2007): „т. 15 – 22 / 14 – 16 от Общите
    принципи по приложение № 2“ are points of the annex's Общи принципи, not the article's
    own (sample of seed 20261229: 5 false findings; seed 20261230: 2)."""
    for text in (
        "ал. 1 и 2 се прилагат, доколкото в т. 14 - 16 от Общите принципи по приложение № 2 "
        "не е предвидено друго.",
        "ал. 1 се прилага, доколкото в т. 15 - 22 от Общите принципи при застраховане на "
        "експортни кредити съгласно приложение № 2 не е предвидено друго.",
    ):
        got = _refs(text, "чл. 7, ал. 3")
        assert ("self", "chl-7/al-1") in got
        assert all(a == UNRESOLVED for a, s in got if "/t-" in s or s.startswith("t-")), got


def test_an_eu_article_with_its_paragraphs_in_brackets():
    """ЗЗВВХВС чл. 35, ал. 1, т. 44 and т. 34, чл. 19а (sample of seed 20261230): „съгласно
    чл. 4 (1), (2) и (3) … чл. 5 (1) от Регламент (ЕС) 2017/852“, „чл. 65 (3) от същия
    регламент“: EU articles, never the law's own."""
    for text in (
        "наруши забраната за внос на живак съгласно чл. 4 (1), (2) и (3) и продукти с добавен "
        "живак съгласно чл. 5 (1) от Регламент (ЕС) 2017/852;",
        "в изделия съгласно чл. 7 (3), чл. 8 (3), чл. 13 (1), (2) и (3), чл. 28 (1) и (6) от "
        "Регламент (ЕО) № 1907/2006 (REACH);",
        "доклад за прилагането на Регламент (ЕС) № 528/2012 до Европейската комисия в "
        "съответствие с чл. 65 (3) от същия регламент.",
    ):
        got = _refs(text, "чл. 35, ал. 1, т. 44")
        assert got and all(a != "self" for a, _ in got), got
    # a bracket that is no paragraph changes nothing
    assert ("self", "chl-4") in _refs("по чл. 3 (виж чл. 4) и чл. 5 се", "чл. 9")


def test_a_list_of_high_points_goes_on_with_points():
    """ЗЗВВХВС чл. 36, ал. 3 (ДВ бр. 13/2026): „по чл. 35, ал. 1, т. 39, 48 – 52“ are points
    of чл. 35, ал. 1, not чл. 48 – 52 (sample of seed 20261230); a point list that jumps far
    is still read back to articles („чл. 116, ал. 1, точка 2, 123, 126“)."""
    have = {f"chl-{i}" for i in range(1, 48)} | {f"chl-35/al-1/t-{i}" for i in range(1, 53)}
    got = _refs("Актовете за нарушения по чл. 35, ал. 1, т. 39, 48 – 52 се съставят",
                "чл. 36, ал. 3", have)  # fmt: skip
    assert {s for _, s in got} == {f"chl-35/al-1/t-{n}" for n in (39, 48, 49, 50, 51, 52)}
    got = _refs("по чл. 35, ал. 1, т. 39, 40 и 41 се", "чл. 36, ал. 3", have)
    assert ("self", "chl-35/al-1/t-41") in got
    got = _refs("по чл. 116, ал. 1, точка 2, 123, 126 се", "чл. 9")
    assert ("self", "chl-123") in got and ("self", "chl-126") in got


# ---------------------------------------------------------------- amending acts


def test_a_quote_left_open_before_a_plural_repeal():
    """ДВ бр. 65/2006, ЗИД на ЗВ: § 56's „Чл. 125а. …“ has no closing quote; „§ 57. Членове
    128 и 129 се отменят.“ is the act's next §, not words of чл. 125а (ЗВ was held back with
    a § outside any zone)."""
    from murtvi.parse.structure import parse_structure

    lines = [
        "ЗАКОН",
        "за изменение и допълнение на Закона за водите",
        "§ 56. Създава се чл. 125а:",
        "„Чл. 125а. Забранява се включването на нови потребители при спазване на условията в "
        "издаденото по реда на този закон разрешително за заустване на отпадъчни води.",
        "§ 57. Членове 128 и 129 се отменят.",
        "§ 58. В чл. 131, ал. 2 думите „и ползвателите“ се заличават.",
    ]
    (act,) = parse_structure(lines)
    by = {u.slug: u for u in act.units}
    assert len(by["par-56"].quoted) == 1
    assert by["par-57"].text.startswith("Членове 128 и 129 се отменят")


def test_laws_of_one_issue_in_the_order_they_were_passed():
    """ДВ бр. 104/2020: the budget law for 2021 (passed 26.11.2020) repeals ЗПК чл. 19,
    ал. 7, which the ЗИД на ЗДДС (passed 19.11.2020, again on 3.12.2020) creates; ДВ prints
    the budget first. Applied in the order passed, both steps apply."""
    from murtvi.export.build import adoption_order
    from murtvi.model import DvIssue
    from murtvi.timeline import Source

    def src(i: int, n: int = 104) -> Source:
        dv = DvIssue(year=2020, number=n, date="2020-12-08")
        return Source(id=f"s{i}", title="t", short="t", dv=dv, url="u", sha256="h", id_mat=i)

    budget = (src(154110), ["Да се обнародва … Законът за държавния бюджет на Република "
                            "България за 2021 г., приет от 44-то Народно събрание на 26 "
                            "ноември 2020 г."])  # fmt: skip
    vat_line = (
        "Да се обнародва … Законът за изменение и допълнение на Закона за данък върху "
        "добавената стойност, приет от 44-то Народно събрание на 19 ноември 2020 г., "
        "повторно приет на 3 декември 2020 г."
    )
    vat = (src(154257), [vat_line])
    other = (src(1, n=98), ["приет от 44-то Народно събрание на 1 декември 2020 г."])
    got = adoption_order([other, budget, vat])
    assert [s.id_mat for s, _ in got] == [1, 154257, 154110]
    # a law that does not say when it was passed keeps the issue in its printed order
    bare = (src(154300), ["ЗАКОН"])
    got = adoption_order([budget, vat, bare])
    assert [s.id_mat for s, _ in got] == [154110, 154257, 154300]


def test_words_put_before_the_lead_in():
    """ДВ бр. 44/2020, § 12, т. 9 on ЗМДВИПОРНСМГ чл. 13: „в ал. 1 в текста преди т. 1 в
    началото се добавя „По време на …““ opens the lead-in of ал. 1, not its т. 1 (бр. 64/2020
    then changes those words in the lead-in)."""
    from murtvi.parse.amending import _Ctx, classify_text

    ops, _ = classify_text(
        "а) в ал. 1 в текста преди т. 1 в началото се добавя „По време на извънредното "
        "положение и два месеца след неговата отмяна“;",
        _Ctx(None, parse_path("чл. 13")),
        unit="§ 12",
    )
    assert [(o.kind, [path_slug(t) for t in o.targets]) for o in ops] == [
        ("prepend-words", ["chl-13/al-1"])
    ]


def test_the_zone_of_additional_and_final_provisions():
    """„Допълнителни и заключителни разпоредби“ (ЗПГРРЛ, ДВ бр. 50/1991; ЗТТСТИ; ЗЗРН): a
    zone of its own, ДЗР; „В допълнителните и заключителните разпоредби се създава § 3а“
    (ДВ бр. 29/2005) puts the § there."""
    from murtvi.legal.paths import format_path, parse_slug, parse_zone
    from murtvi.parse.structure import parse_structure

    assert parse_zone("Допълнителни и заключителни разпоредби") == "dzr"
    assert parse_zone("ДЗР") == "dzr"
    assert parse_zone("Заключителни разпоредби") == "zr"
    assert format_path(parse_slug("dzr/par-3a/t-4")) == "§ 3а, т. 4 от ДЗР"
    lines = ["ЗАКОН", "за нещо", "Чл. 1. Текст.", "Допълнителни и заключителни разпоредби",
             "§ 1. Отменя се Решението.", "§ 2. Законът влиза в сила."]  # fmt: skip
    (act,) = parse_structure(lines)
    assert [u.slug for u in act.units] == ["chl-1", "dzr/par-1", "dzr/par-2"]


def test_a_list_of_crimes_cites_the_criminal_code():
    """ЗОНПИ чл. 108, ал. 1 („… обвиняем за престъпление по: … 3. член 142; …“; sample 11):
    НК's articles, though ЗОНПИ has a чл. 142; an act the point names still wins."""
    rs = extract_refs("член 142;", act="self", src=parse_path("чл. 108, ал. 1, т. 3"),
                      registry=REG, exists=lambda p: True, crimes_of=("nk", None))  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in rs] == [("nk", "chl-142")]
    rs = extract_refs("член 5 от този закон;", act="self", src=parse_path("чл. 108, ал. 1, т. 3"),
                      registry=REG, exists=lambda p: True, crimes_of=("nk", None))  # fmt: skip
    assert [r.act for r in rs] == ["self"]


def test_high_point_ranges_at_the_end_of_a_list():
    """ЗЗВВХВС чл. 36 („т. 1 – 38, …, 43 – 47 и 49 – 52“; sample 11): points to the end."""
    have = {f"chl-{i}" for i in range(1, 48)} | {f"chl-35/al-1/t-{i}" for i in range(1, 53)}
    got = _refs("по чл. 35, ал. 1, т. 1 – 38, 40 – 42, 43 – 47 и 49 – 52 се съставят",
                "чл. 36, ал. 1", have)  # fmt: skip
    assert all(s.startswith("chl-35/al-1/t-") for _, s in got), got


def test_a_unit_named_after_a_section_that_amends_another_act():
    """ЗПУПС ПЗР § 28, т. 3 (sample 11): „параграф 16, т. 2, буква „в“ от преходните и
    заключителните разпоредби относно ал. 8, която влиза в сила …“: the ал. 8 that § 16
    creates in the act it amends (ЗОНПИ), not a unit of ЗПУПС or of ЗОНПИ we can name."""
    t = ("параграф 16, т. 2, буква „в“ от преходните и заключителните разпоредби относно ал. 8, "
         "която влиза в сила от 1 януари 2019 г.;")  # fmt: skip
    rs = extract_refs(t, act="self", src=parse_path("§ 28, т. 3 от ПЗР"), registry=REG,
                      exists=lambda p: path_slug(p).startswith("pzr/par-16"),
                      sibling=("zonpi", None))  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in rs] == [
        ("self", "pzr/par-16/t-2/b-v"),
        (UNRESOLVED, "al-8"),
    ]


def test_an_amending_act_split_into_instructions_after_an_open_quote():
    """The same ДВ бр. 65/2006 lines as the engine splits them into instructions: § 57 is an
    instruction of its own, not words of § 56's new чл. 125а."""
    from murtvi.amend.instructions import split_instructions

    lines = [
        "§ 56. Създава се чл. 125а:",
        "„Чл. 125а. Забранява се включването на нови потребители при спазване на условията в "
        "издаденото по реда на този закон разрешително за заустване на отпадъчни води.",
        "§ 57. Членове 128 и 129 се отменят.",
        "§ 58. В чл. 131, ал. 2 думите „и ползвателите“ се заличават.",
    ]
    got = [(i.path[0].n, i.text) for i in split_instructions(lines)]
    assert (57, "Членове 128 и 129 се отменят.") in got, got
    assert all(not i.payload or len(i.payload) == 1 for i in split_instructions(lines))


def test_a_point_beside_the_citing_one_under_a_lead_letter():
    """Приложение № 1, буква „е“, т. 2 of the ЗПИИАНМППРМИЗ: „… посочено(и) в точка 1“ is
    буква „е“, т. 1, now that the annex's букви hold points."""
    from murtvi.legal.paths import parse_slug
    from murtvi.refs.extract import _complete

    assert path_slug(_complete(parse_slug("pril-1/b-e/t-2"), parse_slug("t-1"))) == (
        "pril-1/b-e/t-1"
    )
    assert path_slug(_complete(parse_slug("pril-1/t-3"), parse_slug("t-1"))) == "pril-1/t-1"


# ---------------------------------------------------------------- OCR of a scanned amending act

#: ДВ бр. 26/2001, ЗИД на ЗВСВГЗГФ, as OCR read it (pre-2003 round 3 cut 2001-026-3)
OCR_26_2001 = [
    "§ 1. Вчл. 3 се правят следните изменения и допълнения:",
    "§ 2. В чл. Шал. 4 се изменя така:",
    "„(4) Извършването на техническите дейности се възлага от министъра.“",
    "§ 3. Вчл. 13 се правят следните изменения и допълнения:",
    "1. Вал. 7 накрая точката става запетая и се добавят думите „както и изискванията“.",
    "4. Създават се нови ал. Ши 12:",
    "„(11) Решенията по ал. 9 и 10 се съобщават.",
    "(12) В случаите правото на собственост се възстановява.“",
    "5. Досегашните ал. 10 и 11 стават съответно ал. Зи 14.",
    "§ 4. Създава се чл. За:",
    "„Чл. 1За. (1) Влязлото в сила решение удостоверява правото на собственост.“",
    "§ 5. Вчл. 14 се правят следните изменения: 1. Вал. 4 думите „а“ се заличават. 5 6. Член 16"
    " се изменя така:",
    "„Чл. 16. Собствениците се освобождават от такси.“ 5 7. В допълнителната разпоредба се"
    " правят следните изменения и допълнения:",
    "2. В 1 се правят следните изменения и допълнения:",
    "а) вт. | думите „със застроителен“ се заменят със „с подробен“; 0) създава се т. 9:",
    "58. В преходните и заключителните разпоредби се правят следните изменения:",
]


def test_ocr_damage_repaired_from_context():
    from murtvi.amend.ocr import repair

    got = repair(OCR_26_2001)
    assert got[0] == "§ 1. В чл. 3 се правят следните изменения и допълнения:"
    assert got[1] == "§ 2. В чл. 11, ал. 4 се изменя така:"
    assert got[4].startswith("1. В ал. 7 накрая")
    # the instruction takes the designators its new text numbers
    assert got[5] == "4. Създават се нови ал. 11 и 12:"
    # 10 and 11 become 13 and 14: what OCR kept („З“) ends 13
    assert got[8] == "5. Досегашните ал. 10 и 11 стават съответно ал. 13 и 14."
    # the same once the cut's glue reading made „Зи“ „3 и“ (build.load_pdf_lines)
    assert repair(["Досегашните ал. 10 и 11 стават съответно ал. 3 и 14."]) == [
        "Досегашните ал. 10 и 11 стават съответно ал. 13 и 14."
    ]
    assert repair(["Досегашните ал. 4 и 5 стават съответно ал. 3 и 4."]) == [
        "Досегашните ал. 4 и 5 стават съответно ал. 3 и 4."
    ]
    assert got[9] == "§ 4. Създава се чл. 13а:" and got[10].startswith("„Чл. 13а. (1)")
    # § signs OCR read as „5“ and „8“, where the act's numbering calls for § 6, § 7, § 8
    secs = [x.split(".")[0] for x in got if x.startswith("§")]
    assert secs == ["§ 1", "§ 2", "§ 3", "§ 4", "§ 5", "§ 6", "§ 7", "§ 8"]
    # a zone in the singular has one §
    assert "2. В § 1 се правят следните изменения и допълнения:" in got
    assert any(x.startswith("а) в т. 1 думите") and "; б) създава се т. 9:" in x for x in got)


def test_ocr_repair_leaves_what_context_does_not_settle():
    from murtvi.amend.ocr import repair

    lines = [
        "§ 1. За да се приложи чл. 5, се прави следното:",
        "§ 2. Досегашните ал. 10 и 11 стават съответно ал. Зи 15.",
        "§ 3. Създава се чл. За:",
        "„Чл. 8. Текст.“",
    ]
    got = repair(lines)
    assert got[0] == lines[0]
    assert got[1] == lines[1]  # 10 and 11 would be 14 and 15: „З“ does not end 14
    assert got[2] == "§ 3. Създава се чл. За:"  # the new text numbers it otherwise: left


def test_a_zone_named_after_the_sentence():
    """ДВ бр. 104/2020, § 51 on the ЗДТ: „в § 2, изречение второ от преходните разпоредби“ is
    § 2 of the ПР (without it the partial ЗДТ had a § outside any zone)."""
    from murtvi.parse.amending import _Ctx, classify_text

    ops, _ = classify_text(
        "В Закона за държавните такси (обн., Изв., бр. 104 от 1951 г.) в § 2, изречение второ "
        "от преходните разпоредби пред думите „се определя“ се добавя „с изключение“ и се "
        "поставя запетая.",
        _Ctx(),
        unit="§ 51",
    )
    assert [(path_slug(o.targets[0]), o.sentence) for o in ops] == [("pr/par-2", "второ")]


def test_new_sections_set_out_in_quotes_stay_quoted():
    """ДВ бр. 67/1999, ЗГР ПЗР § 5, т. 4: „а) създават се § 12, 13, … 21 и 22: „§ 12. …“ sets
    out §§ of the ЗБДС; a closing quote OCR read inside them (or an unpaired one in their
    text) does not end the quote before § 22, so they are no §§ of the ЗГР's own ПЗР (AI
    review round 7: 3 false findings, ЗГР ПЗР § 22 → § 16 and § 12)."""
    from murtvi.parse.structure import parse_structure

    lines = [
        "ЗАКОН",
        "за гражданската регистрация",
        "Чл. 1. Текст.",
        "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
        "§ 5. В Закона за българските документи за самоличност (обн., ДВ, бр. 93 от 1998 г.) се"
        " правят следните изменения:",
        "4. В преходните и заключителните разпоредби:",
        "а) създават се § 12, 13 и 14:",
        "„§ 12. (1) До 31 декември 1999 г. се издава „паспорт“ с валидност.",
        "§ 13. Заявлението се подава по реда на § 12.“ (уточнение)",
        "§ 14. Параграфи 12 и 13 влизат в сила от 1 април 1999 г.“;",
        "б) досегашният § 12 става § 15.",
        "§ 6. Изпълнението на този закон се възлага на министъра.",
    ]
    (act,) = parse_structure(lines)
    slugs = [u.slug for u in act.units if u.slug.startswith("pzr/")]
    assert "pzr/par-13" not in slugs and "pzr/par-14" not in slugs, slugs
    assert "pzr/par-6" in slugs


def test_definitions_after_the_articles_are_the_dr():
    """ЗЗРН (ДВ бр. 50/1999): the cut lost „Допълнителна разпоредба“ before „§ 1. По смисъла
    на този закон:“; the definitions of a law are its ДР, not a § outside any zone."""
    from murtvi.parse.structure import parse_structure

    lines = ["ЗАКОН", "за нещо", "Чл. 1. Текст.", "АДМИНИСТРАТИВНОНАКАЗАТЕЛНИ РАЗПОРЕДБИ",
             "Чл. 2. Глоба.", "§ 1. По смисъла на този закон:", "1. „Нещо“ е нещо.",
             "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ", "§ 2. Законът влиза в сила."]  # fmt: skip
    (act,) = parse_structure(lines)
    assert [u.slug for u in act.units if "par-" in u.slug] == [
        "dr/par-1",
        "dr/par-1/t-1",
        "pzr/par-2",
    ]


def test_next_sec_after_an_unbalanced_quote_is_the_acts_own():
    """ДВ бр. 96/2015, § 8 (ЗЗРН раздел Iа): the heading opened a quote it never closed;
    the budget law's own § 9 after the closing „…институти.“ is not part of the new text."""
    from murtvi.amend.instructions import split_instructions as split

    lines = ["§ 8. В Закона за закрила и развитие на културата "
             "в глава пета се създава раздел Iа с чл. 23д:",
             "„Раздел Іа", "„Финансиране на държавни културни институти",
             "Чл. 23д. Средствата се определят.“",
             "§ 9. (1) Приходите се внасят до 31 декември 2015 г."]  # fmt: skip
    tops = split(lines)
    assert [t.label for t in tops] == ["§ 8", "§ 9"]
    assert tops[0].payload[-1] == "Чл. 23д. Средствата се определят.“"
