# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""The parser, engine and extractor rules the procedural codes (АПК #18, ГПК #14)
needed, each with the ДВ wording that called for it."""

from __future__ import annotations

from murtvi.amend.engine import ActState, Change, apply_group
from murtvi.legal.paths import parse_slug, path_slug
from murtvi.model import Segment
from murtvi.parse.amending import AmendOp, _Ctx, classify_text
from murtvi.parse.ks import ks_ops
from murtvi.parse.normalize import normalize_inline
from murtvi.parse.structure import parse_structure
from murtvi.refs.extract import UNRESOLVED, extract_refs
from murtvi.refs.registry import load_registry


def _state(*lines: str) -> ActState:
    return ActState.from_parsed(parse_structure(["ЗАКОН", "за проба", *lines])[0], "base")


def _change(source: str = "zid") -> Change:
    return Change("amended", source, (Segment(t="sec", n=1),), "§ 1")


def _apply(
    st: ActState, text: str, ctx: _Ctx | None = None, payload: list[str] | None = None
) -> None:
    ops, _ = classify_text(text, ctx or _Ctx(), unit="§ 1", payload=payload or [])
    assert ops, text
    for step in apply_group(st, [(o, _change()) for o in ops]):
        assert step.ok, (text, step.reason)


def test_code_title_with_adjectives() -> None:
    act = parse_structure(["ГРАЖДАНСКИ ПРОЦЕСУАЛЕН КОДЕКС", "Чл. 1. Текст."])[0]
    assert act.title == "Граждански процесуален кодекс"


def test_old_opening_quote_and_latin_suffix() -> None:
    # ДВ until 2009 opens quotes with “; "Чл. 388a" with a Latin a (ДВ бр. 59/2007)
    assert normalize_inline("думите “по реда на чл. 5“ се заличават").count("„") == 1
    assert "Чл. 388а" in normalize_inline("Чл. 388a. Текст")


def test_quoted_words_match_whole_words_and_fold_dashes() -> None:
    st = _state("Чл. 1. Съдът и съдът-изпълнител – по ред.")
    op = AmendOp("replace-words", "§ 1", "", targets=[parse_slug("chl-1")], old="съд", new="орган")
    assert not st.apply(op, _change()).ok
    _apply(st, "В чл. 1 думите „съдът-изпълнител - по“ се заменят с „органът по“.")
    assert st.nodes["chl-1"].text == "Съдът и органът по ред."


def test_heading_replace_append_and_capitalised_anchor() -> None:
    st = _state("Прекратяване на изпълнението", "Чл. 1. Текст.")
    _apply(st, "В заглавието след думата „прекратяване“ се добавя „и приключване“.",
           _Ctx(path=parse_slug("chl-1")))  # fmt: skip
    assert st.nodes["chl-1"].heading == "Прекратяване и приключване на изпълнението"
    _apply(st, "В чл. 1 заглавието се изменя така: „Край“.")
    assert st.nodes["chl-1"].heading == "Край"


def test_sentence_delete_insert_and_comma_tidy() -> None:
    st = _state("Чл. 1. (1) Първо. Второ, а разноските по чл. 2 се плащат. Трето.")
    _apply(st, "В ал. 1 изречение трето се заличава.", _Ctx(path=parse_slug("chl-1")))
    assert st.nodes["chl-1/al-1"].text == "Първо. Второ, а разноските по чл. 2 се плащат."
    before = st.nodes["chl-1/al-1"].enactment
    _apply(st, "В чл. 1, ал. 1, изречение второ накрая думите „а разноските по чл. 2 се плащат“ "
               "се заличават и се създава изречение трето: „Член 2 се прилага.“")  # fmt: skip
    assert st.nodes["chl-1/al-1"].text == "Първо. Второ. Член 2 се прилага."
    assert st.nodes["chl-1/al-1"].enactment != before  # new citing words


def test_number_appended_to_a_citation_is_new_citing_words() -> None:
    """ "В чл. 100, ал. 2, т. 3 накрая се добавя „и 3“" (ДВ бр. 100/2010, § 13 of the ЗИД
    на СК) cites the ал. 3 that the same act creates in чл. 93 (§ 9): the reference's
    intent dates from this amendment. A number appended to plain words does not."""
    st = _state("Чл. 1. В случая по чл. 93, ал. 2.", "Чл. 2. Срокът е 2")
    before = st.nodes["chl-1"].enactment
    _apply(st, "В чл. 1 накрая се добавя „и 3“.")
    assert st.nodes["chl-1"].text == "В случая по чл. 93, ал. 2 и 3."
    assert st.nodes["chl-1"].enactment != before
    before = st.nodes["chl-2"].enactment
    _apply(st, "В чл. 2 накрая се добавя „и 3“.")
    assert st.nodes["chl-2"].enactment == before


def test_quote_lists_and_before() -> None:
    st = _state("Чл. 1. Министърът и кметът по чл. 2.")
    _apply(st, "В чл. 1 думите „Министърът“ и „кметът“ се заменят съответно с „Органът“ и "
               "„съветът“.")  # fmt: skip
    assert st.nodes["chl-1"].text == "Органът и съветът по чл. 2."
    _apply(st, "В чл. 1 преди думите „по чл. 2“ се добавя „съответно“.")
    assert st.nodes["chl-1"].text == "Органът и съветът съответно по чл. 2."


def test_text_becomes_paragraph_after_a_new_one() -> None:
    st = _state("Чл. 1. Старият текст.")
    ctx = _Ctx(path=parse_slug("chl-1"))
    ops = []
    for text, payload in (("Създава се ал. 1:", ["„(1) Новият текст.“"]),
                          ("Досегашният текст става ал. 2.", [])):  # fmt: skip
        got, _ = classify_text(text, ctx, unit="§ 1", payload=payload)
        ops += got
    for step in apply_group(st, [(o, _change()) for o in ops]):
        assert step.ok, step.reason
    assert st.nodes["chl-1/al-1"].text == "Новият текст."
    assert st.nodes["chl-1/al-2"].text == "Старият текст."


def test_unit_of_another_act_named_after_the_citation() -> None:
    ops, ctx = classify_text(
        "В чл. 536 от Гражданския процесуален кодекс (обн., ДВ, бр. 59 от 2007 г.; изм., "
        "бр. 50 от 2008 г.) се създава ал. 3:",
        _Ctx(),
        unit="§ 5",
    )
    assert ctx.act == "Гражданския процесуален кодекс"
    assert [path_slug(t) for o in ops for t in o.targets] == ["chl-536/al-3"]


def test_constitutional_court_ruling_voids_whole_units_only() -> None:
    lines = [
        "Р Е Ш Е Н И Е № 11",
        "Конституционният съд РЕШИ:",
        "Обявява за противоконституционни разпоредбите на чл. 19 и чл. 20 от Закона за "
        "медиацията (обн., ДВ, бр. 110 от 2004 г.) и на чл. 78а, чл. 267, ал. 3 и чл. 280, "
        "ал. 1 в частта „съществен“ от Гражданския процесуален кодекс (обн., ДВ, бр. 59 от "
        "2007 г.).",
        "Председател: Павлина Панова",
    ]
    ops = ks_ops(lines, ["Гражданския процесуален кодекс"])
    voided = [o for o in ops if o.kind == "repeal"]
    assert [path_slug(t) for o in voided for t in o.targets] == ["chl-78a", "chl-267/al-3"]
    assert all(o.note == "ks-voided" for o in voided)
    # the quoted words of чл. 280, ал. 1 are struck, the rest stays in force
    [words] = [o for o in ops if o.kind == "delete-words"]
    assert [path_slug(t) for t in words.targets] == ["chl-280/al-1"]
    assert (words.old, words.note) == ("съществен", "ks-voided-words")
    st = _state("Чл. 78а. Текст.", "Чл. 267. (1) Едно.", "(2) Две.", "(3) Три.")
    assert st.apply(voided[0], _change("ks")).ok
    for slug in ("chl-78a", "chl-267/al-3"):
        n = st.nodes[slug]
        assert n.status == "voided" and n.change is not None and n.change.type == "ks-voided"
    assert st.nodes["chl-267/al-2"].status == "live"


def test_extractor_former_act_list_closed_later_and_repealed_act() -> None:
    reg = load_registry()
    src = parse_slug("chl-280/al-3/t-2")
    known = {"chl-126", "chl-126/al-2", "chl-130", "chl-130/al-3"}

    def refs(text: str) -> list[tuple[str, str]]:
        found = extract_refs(text, act="gpk", src=src, registry=reg,
                             exists=lambda p: path_slug(p) in known)  # fmt: skip
        return [(m.act, path_slug(m.path)) for m in found]

    got = refs("по реда на чл. 218б, ал. 3 от отменения Граждански процесуален кодекс")
    assert got == [(UNRESOLVED, "chl-218b/al-3")]
    got = refs("производства по чл. 126, ал. 2, чл. 127а, и чл. 130, ал. 3 от Семейния кодекс")
    assert {a for a, _ in got} == {"sk"} or UNRESOLVED not in {a for a, _ in got[:2]}
    assert all(a != "gpk" for a, _ in got)
    got = refs("параграф 3 относно отмяната на глава тридесет и втора „а“ с чл. 307а - 307б")
    assert ("gpk", "chl-307a") not in got


def test_lead_text_replace_keeps_points() -> None:
    st = _state("Чл. 48. (1) Старият увод:", "1. едно;", "2. две.")
    ctx = _Ctx(path=parse_slug("chl-48"))
    ops, _ = classify_text("В ал. 1 текстът преди т. 1 се изменя така:", ctx, unit="§ 27",
                           payload=["„(1) Новият увод:“."])  # fmt: skip
    for step in apply_group(st, [(o, _change()) for o in ops]):
        assert step.ok, step.reason
    assert st.nodes["chl-48/al-1"].text == "Новият увод:"
    assert st.nodes["chl-48/al-1/t-2"].text == "две."


def test_sentence_repeal_annex_and_sole_paragraph() -> None:
    from murtvi.amend.instructions import split_instructions

    st = _state("Чл. 201. (1) Едно.", "(2) Първо изречение. Второ изречение.")
    _apply(st, "В чл. 201, ал. 2 изречение второ се отменя.")
    assert st.nodes["chl-201/al-2"].status == "live"
    assert st.nodes["chl-201/al-2"].text == "Първо изречение."
    # ДВ бр. 86/2018, § 129 (ЗОП): the annex, never the ал. 5 it is attached to (#32)
    ops, _ = classify_text("Приложение № 11 към чл. 71, ал. 5 се отменя.", _Ctx(), unit="§ 129")
    assert [(o.kind, [path_slug(t) for t in o.targets]) for o in ops] == [("repeal", ["pril-11"])]
    ins = split_instructions(["ЗАКОН", "за допълнение на Закона за проба",
                              "Параграф единствен. В чл. 1 се създава ал. 3:"])  # fmt: skip
    assert [path_slug(i.path) for i in ins] == ["par-1"]


def test_letter_ranges_skip_y_and_hard_signs() -> None:
    from murtvi.legal.paths import parse_citation

    cm = parse_citation("т. 6, букви „и“ – „л“", 0)
    assert cm is not None
    got = [path_slug(p) for t in cm.targets for p in t.expand()]
    assert got == ["t-6/b-i", "t-6/b-k", "t-6/b-l"]


def test_in_force_month_term_and_abbreviation_cut() -> None:
    ops, _ = classify_text("Законът влиза в сила в едномесечен срок от обнародването му.",
                           _Ctx(), unit="§ 41")  # fmt: skip
    assert [o.in_force_rule for o in ops] == ["promulgation+1m"]
    ops, _ = classify_text("член 191, ал. 2 – 5, чл. 192 и 193, които влизат в сила от "
                           "31 януари 2019 г.", _Ctx(), unit="§ 41, т. 2")  # fmt: skip
    assert len(ops[0].targets) == 6  # not an act-wide clause
    # "6 месеца от обнародването" (ДВ бр. 31/2005, § 11); "в срок три месеца от
    # обнародването" (ДВ бр. 36/2004, § 63): as "… след обнародването"
    ops, _ = classify_text("Този закон влиза в сила 6 месеца от обнародването му.", _Ctx(),
                           unit="§ 11")  # fmt: skip
    assert [o.in_force_rule for o in ops] == ["promulgation+6m"]
    ops, _ = classify_text("Параграфи 50 – 58 влизат в сила в срок три месеца от "
                           "обнародването на закона.", _Ctx(), unit="§ 63")  # fmt: skip
    assert [o.in_force_rule for o in ops] == ["promulgation+3m"]


def test_postponement_of_an_earlier_amending_act() -> None:
    from murtvi.export.build import postponements
    from murtvi.model import DvIssue
    from murtvi.timeline import Source

    src = Source(id="x", title="ЗИД на ГПК", short="ЗИД на ГПК",
                 dv=DvIssue(year=2024, number=67, date="2024-08-09"), url="", sha256="",
                 id_mat=1)  # fmt: skip
    lines = ["§ 2. В § 25 от преходните и заключителните разпоредби на Закона за изменение и "
             "допълнение на Гражданския процесуален кодекс (ДВ, бр. 11 от 2023 г.) думите "
             "„1 юли 2024 г.“ се заменят с „1 юли 2025 г.“."]  # fmt: skip
    got = postponements([(src, lines)], ["Гражданския процесуален кодекс"])
    assert got[(11, 2023)][0][:3] == (25, "2024-07-01", "2025-07-01")


def test_postponement_by_a_single_section_law() -> None:
    """ДВ бр. 101/2019 moves the in-force date of the ЗСУ (бр. 24/2019), whose § 2 of the
    ПЗР amends СК, in a law of one section ("Параграф единствен")."""
    from murtvi.export.build import postponements
    from murtvi.model import DvIssue
    from murtvi.timeline import Source

    src = Source(id="x", title="ЗИ на ЗСУ", short="ЗИ на ЗСУ",
                 dv=DvIssue(year=2019, number=101, date="2019-12-27"), url="", sha256="",
                 id_mat=1)  # fmt: skip
    lines = ["ЗАКОН", "за изменение на Закона за социалните услуги (ДВ, бр. 24 от 2019 г.)",
             "Параграф единствен. В преходните и заключителните разпоредби в § 45 думите "
             "„1 януари 2020 г.“ се заменят с „1 юли 2020 г.“."]  # fmt: skip
    got = postponements([(src, lines)], ["Семейния кодекс"])
    assert got[(24, 2019)][0][:3] == (45, "2020-01-01", "2020-07-01")


def test_nested_quote_closes_outer_and_renumbered_context() -> None:
    ops, _ = classify_text(
        "В ал. 1 думите „по чл. 229, ал. 1, т. 6“ се заменят с „чл. 229, ал. 1, т. 2, буква "
        "„д“ и думите „т. 1, 4 и 5“ се заменят с „т. 1 и 4“.",
        _Ctx(path=parse_slug("chl-233")),
        unit="§ 109",
    )
    assert [(o.kind, o.new) for o in ops] == [
        ("replace-words", "чл. 229, ал. 1, т. 2, буква „д“"),
        ("replace-words", "т. 1 и 4"),
    ]
    _, ctx = classify_text("Досегашната ал. 6 става ал. 7 и в нея:",
                           _Ctx(path=parse_slug("chl-229")), unit="§ 103, т. 7")  # fmt: skip
    assert path_slug(ctx.path) == "chl-229/al-7"


def test_extractor_acronym_same_regulation_and_lead_in_bases() -> None:
    reg = load_registry()
    src = parse_slug("chl-229/al-2/t-1")

    def refs(text: str, bases: tuple = ()) -> list[tuple[str, str]]:  # type: ignore[type-arg]
        known = {"chl-229/al-1/t-2/b-g"}
        found = extract_refs(text, act="zop", src=src, registry=reg,
                             exists=lambda p: path_slug(p) in known, bases=bases)  # fmt: skip
        return [(m.act, path_slug(m.path)) for m in found]

    assert refs("съгласно чл. 346 ДФЕС")[0][0] != "zop"
    assert refs("съгласно чл. 25 от същия регламент")[0][0] == UNRESOLVED
    assert refs("по буква „г“", (parse_slug("chl-229/al-1/t-2/b-g"),)) == [
        ("zop", "chl-229/al-1/t-2/b-g")
    ]
    # the act after "изречение второ" still closes the citation: no completion from src
    assert refs("по чл. 80, ал. 7, изречение второ от ЗОП") == [("zop", "chl-80/al-7")]


# --------------------------------------------------------------------------- ЗДвП


def test_zdvp_extractor_other_acts() -> None:
    reg = load_registry()
    known = {"chl-139/al-3", "chl-177/al-3/t-1", "chl-179/al-3"}

    def refs(text: str) -> list[tuple[str, str, str]]:
        found = extract_refs(text, act="zdvp", src=parse_slug("chl-171/t-2/b-o"), registry=reg,
                             exists=lambda p: path_slug(p) in known)  # fmt: skip
        return [(m.act, path_slug(m.path), m.quote) for m in found]

    # an act name ends before "или на наредбата по чл. 139, ал. 3" (чл. 171, т. 2, б. „о“)
    got = refs("по реда на наредбата по чл. 26 от Закона за пътищата или на наредбата по "
               "чл. 139, ал. 3 – до отстраняване")  # fmt: skip
    assert got == [
        ("zp", "chl-26", "по чл. 26 от Закона за пътищата"),
        ("zdvp", "chl-139/al-3", "по чл. 139, ал. 3"),
    ]
    # … and before the words that lead to the next citation (чл. 167а, ал. 3)
    got = refs("по чл. 10, ал. 1 от Закона за пътищата създава доклади за нарушенията по "
               "чл. 177, ал. 3, т. 1 от този закон")  # fmt: skip
    assert got[1][:2] == ("zdvp", "chl-177/al-3/t-1")
    # "подбуква „i“, от Регламент (ЕС) № 168/2013" (чл. 143, ал. 5, т. 6)
    assert (
        refs("в чл. 4, т. 2, буква „а“, подбуква „i“, от Регламент (ЕС) № 168/2013")[0][0]
        == UNRESOLVED
    )
    # "чл. IV, буква „а“ от него": the treaty named before (чл. 161, т. 2)
    assert refs("при условията на чл. IV, буква „а“ от него")[0][0] == UNRESOLVED
    # "… по чл. 574, ал. 11 от Кодекса за застраховането. … по реда на чл. 574, ал. 6"
    # (чл. 143, ал. 10): the article just cited from the КЗ, which ЗДвП does not have
    got = refs("от Гаранционния фонд по чл. 574, ал. 11 от Кодекса за застраховането. "
               "Регистрацията се възстановява по реда на чл. 574, ал. 6.")  # fmt: skip
    assert [g[0] for g in got] == ["kz", "kz"]


def test_zdvp_dropped_outer_quotes() -> None:
    # ДВ бр. 101/2016, § 24: „буква „б“ … „букви „б“ и „е“ with the outer quotes dropped
    ops, _ = classify_text("В ал. 3 думите „буква „б“ се заменят с „букви „б“ и „е“.",
                           _Ctx(path=parse_slug("chl-172")), unit="§ 24")  # fmt: skip
    assert [(o.old, o.new) for o in ops] == [("буква „б“", "букви „б“ и „е“")]
    # ДВ бр. 105/2018, § 13: after the anchor „букви „б“ a comma and the letter „д“
    lines = ["ЗАКОН", "за примера", "Чл. 1. В случаите по букви „б“, „е“ и „ж“ се прилага."]
    st_ = ActState.from_parsed(parse_structure(lines)[0], "base")
    ops, _ = classify_text("В чл. 1 след думите „букви „б“ се поставя запетая и се добавя „д“.",
                           _Ctx(), unit="§ 13")  # fmt: skip
    ch = Change("amended", "zid", (Segment(t="sec", n=13),), "§ 13")
    assert all(s.ok for s in apply_group(st_, [(o, ch) for o in ops]))
    assert st_.nodes["chl-1"].text == "В случаите по букви „б“, „д“, „е“ и „ж“ се прилага."


def test_zone_of_the_target_act_named_in_full() -> None:
    # ДВ бр. 22/2003, § 32: a new § in the ПЗР of ЗДвП, the act named with its history
    ops, _ = classify_text(
        "В преходните и заключителните разпоредби на Закона за движението по пътищата (обн., ДВ, "
        "бр. 20 от 1999 г.; изм., бр. 1 от 2000 г.) се създава § 7а:",
        _Ctx(),
        unit="§ 32",
    )
    assert [path_slug(t) for t in ops[0].targets] == ["pzr/par-7a"]


# --- ЗСВ (issue #26) -----------------------------------------------------------------


def _text(st: ActState, slug: str) -> str:
    return st.nodes[slug].text


def test_list_of_words_deleted_and_the_place_of_a_comma() -> None:
    """ "думите „A“ и думите „B“ се заличават" (ДВ бр. 101/2016, ЗДвП чл. 186) deletes both;
    in "запетаята след думата „документ“ и думите „B“ се заличават" (ДВ бр. 100/2010, ГПК
    чл. 133) "документ" only places the comma and stays."""
    st = _state("Чл. 1. При маловажни случаи на нарушения, за които е предвидена глоба, се "
                "издава фиш.", "Чл. 2. Не оспори представен документ, не посочи доказателства, "
                "или не упражни правата си.")  # fmt: skip
    _apply(st, "В чл. 1 думите „маловажни случаи на“ и думите „за които е предвидена глоба,“ "
               "се заличават.")  # fmt: skip
    assert _text(st, "chl-1") == "При нарушения, се издава фиш."
    _apply(st, "В чл. 2 запетаята след думата „документ“ и думите „не посочи доказателства“ "
               "се заличават.")  # fmt: skip
    assert "представен документ" in _text(st, "chl-2")
    assert "доказателства" not in _text(st, "chl-2")


def test_sentences_deleted_and_comma_conjunction_swaps() -> None:
    """ДВ бр. 1/2011, § 51 ("съюзът „и“ след думите „X“ се заменя със запетая"), ДВ бр.
    42/2009, § 29 ("запетаята след думата „X“ се заменя със съюза „и“") and "изречения второ
    и трето се заличават"."""
    st = _state("Чл. 1. Едно. Две. Три. Четири.", "Чл. 2. Съдът и прокуратурата и ВСС.",
                "Чл. 3. Съдът, прокуратурата.")  # fmt: skip
    _apply(st, "В чл. 1 изречения второ и трето се заличават.")
    assert _text(st, "chl-1") == "Едно. Четири."
    _apply(st, "В чл. 2 съюзът „и“ след думата „Съдът“ се заменя със запетая.")
    assert _text(st, "chl-2") == "Съдът, прокуратурата и ВСС."
    _apply(st, "В чл. 3 запетаята след думата „Съдът“ се заменя със съюза „и“.")
    assert _text(st, "chl-3") == "Съдът и прокуратурата."


def test_a_sentence_deleted_after_the_edits_of_a_later_one() -> None:
    """ "В ал. 8 изречение първо се заличава, а в изречение второ думите „…“ се заменят с
    „…“" (ДВ бр. 11/2020, § 8): sentences count as the text stood before."""
    st = _state("Чл. 1. Първо. Не повече от два мандата.")
    _apply(st, "В чл. 1 изречение първо се заличава, а в изречение второ думите „два мандата“ "
               "се заменят с „два пъти“.")  # fmt: skip
    assert _text(st, "chl-1") == "Не повече от два пъти."


def test_replaced_words_take_the_place_of_the_comma_before_a_conjunction() -> None:
    """ДВ бр. 33/2009, § 65 (ЗСВ чл. 240) and бр. 80/2023 (АПК чл. 85): a list keeps no
    comma before its "и"; a clause's closing comma stays (СК чл. 116, ДВ бр. 74/2016)."""
    st = _state("Чл. 1. Младшият съдия, младшият прокурор и младшият следовател се назначават.",
                "Чл. 2. Посочват се телефон, факс и електронен адрес.",
                "Чл. 3. Лице, наричано „организация“, вписано в регистъра, и получило "
                "разрешение.")  # fmt: skip
    _apply(st, "В чл. 1 думите „младшият прокурор и младшият следовател“ се заменят с „и "
               "младшият прокурор“.")  # fmt: skip
    assert _text(st, "chl-1") == "Младшият съдия и младшият прокурор се назначават."
    _apply(st, "В чл. 2 думата „факс“ се заличава.")
    assert _text(st, "chl-2") == "Посочват се телефон и електронен адрес."
    _apply(st, "В чл. 3 думите „вписано в регистъра,“ се заличават.")
    assert _text(st, "chl-3") == "Лице, наричано „организация“, и получило разрешение."


def test_words_of_a_misnumbered_sentence_or_a_commaless_citation() -> None:
    """ДВ бр. 90/2017, § 10 names a sentence that holds no such words: the words, found once
    in the unit, are read with a warning; "по ал. 1 т. 1" (ДВ бр. 1/2011, § 68) is the
    text's "по ал. 1, т. 1"."""
    st = _state("Чл. 1. Първо изречение; може и на свободна длъжност. Второ изречение.",
                "Чл. 2. Избират се лицата по ал. 1, т. 1.")  # fmt: skip
    _apply(st, "В чл. 1, изречение второ думите „на свободна длъжност“ се заменят с „на "
               "незаета длъжност“.")  # fmt: skip
    assert "на незаета длъжност" in _text(st, "chl-1")
    _apply(st, "В чл. 2 след думите „лицата по ал. 1 т. 1“ се добавя „и 2“.")
    assert _text(st, "chl-2") == "Избират се лицата по ал. 1, т. 1 и 2."


def test_a_quoted_number_is_a_whole_number() -> None:
    """ "В ал. 2 цифрата „7“ се заличава" (ДВ бр. 11/2020) in "чл. 181, ал. 4, т. 1, 7, 8 и
    9, … по чл. 37, ал. 9": "чл. 37" keeps its 7."""
    st = _state("Чл. 1. Документите по т. 1, 7, 8 и 9 и проверки по чл. 37, ал. 9.")
    _apply(st, "В чл. 1 цифрата „7“ се заличава.")
    assert _text(st, "chl-1") == "Документите по т. 1, 8 и 9 и проверки по чл. 37, ал. 9."


def test_anchor_inside_words_the_same_instruction_replaces() -> None:
    """ "пред думите „Висшия съдебен съвет“ се добавя „съответната колегия на“, а думите
    „една пета от членовете на Висшия съдебен съвет“ се заменят с „…“" (ДВ бр. 28/2016,
    § 59): the anchor is the other occurrence."""
    st = _state("Чл. 1. По искане на една пета от членовете на Висшия съдебен съвет или на "
                "министъра Висшия съдебен съвет решава.")  # fmt: skip
    _apply(st, "В чл. 1 пред думите „Висшия съдебен съвет“ се добавя „съответната колегия на“, "
               "а думите „една пета от членовете на Висшия съдебен съвет“ се заменят с „една "
               "пета от членовете на съответната колегия“.")  # fmt: skip
    assert _text(st, "chl-1") == ("По искане на една пета от членовете на съответната колегия "
                                  "или на министъра съответната колегия на Висшия съдебен съвет "
                                  "решава.")  # fmt: skip


def test_new_words_regain_a_dropped_inner_quote() -> None:
    """ДВ бр. 52/2013, § 25: "„председателя на Държавна агенция „Национална сигурност“"."""
    st = _state("Чл. 1. Министърът и директорът.")
    _apply(st, "В чл. 1 след думата „Министърът“ се добавя „, председателят на Държавна "
               "агенция „Национална сигурност“.")  # fmt: skip
    assert "„Национална сигурност“ и" in _text(st, "chl-1")


def test_responsive_list_with_a_collapsed_inner_quote() -> None:
    """ДВ бр. 28/2016, § 47: „Комисия „Професионална етика“ и „Комисията по атестирането“
    се заменят съответно с „A“ и „B“."""
    st = _state("Чл. 1. Становището на Комисия „Професионална етика“ се дава на Комисията по "
                "атестирането.")  # fmt: skip
    _apply(st, "В чл. 1 думите „Комисия „Професионална етика“ и „Комисията по атестирането“ се "
               "заменят съответно с „Комисията по етика“ и „Комисията по конкурсите“.")  # fmt: skip
    assert _text(st, "chl-1") == ("Становището на Комисията по етика се дава на Комисията по "
                                  "конкурсите.")  # fmt: skip


def test_words_added_at_the_end_of_a_named_sentence() -> None:
    """ "В ал. 2 накрая на изречение първо се поставя запетая и се добавя „…“" (ДВ бр.
    62/2016, § 142)."""
    st = _state("Чл. 1. Председателят е член по право. Другите се избират.")
    _apply(st, "В чл. 1 накрая на изречение първо се поставя запетая и се добавя „а останалите "
               "са избрани“.")  # fmt: skip
    assert _text(st, "chl-1") == ("Председателят е член по право, а останалите са избрани. "
                                  "Другите се избират.")  # fmt: skip


def test_lead_in_sentence_and_text_become_sentence_one() -> None:
    """ "в текста преди т. 1 изречение второ се изменя така" (ДВ бр. 29/2019, § 17);
    "досегашният текст на алинеята става изречение първо и се изменя така: „…“; създава се
    изречение второ: „…“" (ДВ бр. 48/2023, § 32)."""
    st = _state(
        "Чл. 1. (1) Комисиите са петчленни. Членовете са съдии:",
        "1. за районен съд;",
        "2. за окръжен съд.",
        "(2) Решава се с 17 гласа.",
    )
    _apply(st, "В чл. 1, ал. 1 в текста преди т. 1 изречение второ се изменя така: „Членовете "
               "включват учен:“.")  # fmt: skip
    assert _text(st, "chl-1/al-1") == "Комисиите са петчленни. Членовете включват учен:"
    assert _text(st, "chl-1/al-1/t-1") == "за районен съд;"
    _apply(st, "В чл. 1, ал. 2 досегашният текст на алинеята става изречение първо и се изменя "
               "така: „Решава се с 13 гласа.“;")  # fmt: skip
    _apply(st, "В чл. 1, ал. 2 се създава изречение второ: „По изключение с 17 гласа.“")
    assert _text(st, "chl-1/al-2") == "Решава се с 13 гласа. По изключение с 17 гласа."


def test_point_created_in_the_sole_section_of_a_zone() -> None:
    """ "В допълнителната разпоредба се създава т. 13: „13. …“" (ДВ бр. 108/2023, § 10)."""
    st = _state("Чл. 1. Текст.", "Допълнителна разпоредба",
                "§ 1. По смисъла на закона:", "1. „Орган“ е орган.")  # fmt: skip
    _apply(st, "В допълнителната разпоредба се създава т. 2:", payload=["„2. „Акт“ е акт.“"])
    assert _text(st, "dr/par-1/t-2") == "„Акт“ е акт."


def test_a_replaced_sentence_that_cites_is_a_new_enactment() -> None:
    """ДВ бр. 62/2016, § 79: "Досегашната ал. 3 става ал. 4 и в нея изречение първо се
    изменя така: „… по ал. 2 или 3 …“" with a new ал. 3: the citation dates from then."""
    st = _state("Чл. 1. (1) Едно. Второ.", "(2) Две.")
    before = st.nodes["chl-1/al-1"].enactment
    _apply(st, "В чл. 1, ал. 1 изречение първо се изменя така: „Проверява се редът по ал. 2.“")
    assert st.nodes["chl-1/al-1"].enactment != before


def test_articles_follow_a_new_heading() -> None:
    """ "В глава втора се създава раздел Iа с чл. 29а – 29б" (ДВ бр. 28/2016, § 12) puts the
    articles in the new раздел; "След чл. 2 се създава наименование раздел ІІа" (ДВ бр.
    1/2011, § 59) takes the articles after чл. 2."""
    st = _state("Глава първа", "ОБЩИ", "Раздел I", "Първи", "Чл. 1. Едно.", "Чл. 2. Две.",
                "Чл. 3. Три.", "Чл. 4. Четири.")  # fmt: skip
    _apply(st, "В глава първа се създава раздел Iа с чл. 1а – 1б:",
           payload=["„Раздел Iа", "Нов", "Чл. 1а. А.", "Чл. 1б. Б.“"])  # fmt: skip
    assert st.nodes["chl-1a"].parent == st.nodes["chl-1b"].parent == "glava-1/razdel-1a"
    _apply(st, "След чл. 2 се създава наименование раздел ІІа: „Раздел ІІа Друг“.")
    assert [st.nodes[f"chl-{n}"].parent for n in (2, 3, 4)] == [
        "glava-1/razdel-1", "glava-1/razdel-2a", "glava-1/razdel-2a"]  # fmt: skip


def test_a_constitution_proposal_is_not_cited_in_the_act() -> None:
    """ "по чл. 130, ал. 8, т. 4, предложение първо от Конституцията" (ЗСВ чл. 312)."""
    got = extract_refs("наказание по чл. 130, ал. 8, т. 4, предложение първо от Конституцията "
                       "на Република България", act="zsv", src=parse_slug("chl-312/al-3"),
                       registry=load_registry(), exists=lambda p: True)  # fmt: skip
    assert got and all(m.act != "zsv" for m in got)


def test_postponement_of_another_acts_amending_law_in_the_recipe() -> None:
    """ДВ бр. 67/2024 moves § 25 of the ЗИД на ГПК (бр. 11/2023), whose § 21 amends ЗСВ: for
    ЗСВ only that law of бр. 11/2023 is moved, not the ЗИД на ЗМед of the same issue."""
    from murtvi.export.build import postponements
    from murtvi.model import DvIssue
    from murtvi.timeline import Source

    def src(title: str, n: int, y: int) -> Source:
        return Source(id=title, title=title, short=title, url="", sha256="", id_mat=1,
                      dv=DvIssue(year=y, number=n, date=f"{y}-01-01"))  # fmt: skip

    lines = ["§ 2. В § 25 от преходните и заключителните разпоредби на Закона за изменение и "
             "допълнение на Гражданския процесуален кодекс (ДВ, бр. 11 от 2023 г.) думите "
             "„1 юли 2024 г.“ се заменят с „1 юли 2025 г.“."]  # fmt: skip
    gpk = src("Закон за изменение и допълнение на Гражданския процесуален кодекс", 11, 2023)
    zmed = src("Закон за изменение и допълнение на Закона за медиацията", 11, 2023)
    mover = src("Закон за изменение и допълнение на Гражданския процесуален кодекс", 67, 2024)
    got = postponements([(gpk, []), (zmed, []), (mover, lines)], ["Закона за съдебната власт"])
    ((sec, old, new, _, of),) = got[(11, 2023)]
    assert (sec, old, new) == (25, "2024-07-01", "2025-07-01")
    assert of == "Гражданския процесуален кодекс"
    assert not postponements([(mover, lines)], ["Закона за съдебната власт"])


def test_in_force_clause_on_some_articles_a_section_creates() -> None:
    """ДВ бр. 62/2016, § 229: "параграф 194 относно чл. 360о – 360т … 6 месеца след
    обнародването" and "… относно чл. 360в, ал. 2 … три години след обнародването": those
    articles and paragraphs are created on their own dates, the rest of § 194 at once."""
    from murtvi.amend.instructions import ops_for_act, split_instructions
    from murtvi.export.build import split_by_clauses

    lines = ["ЗАКОН", "за изменение и допълнение на Закона за проба",
             "§ 1. Създава се глава втора „а“ с чл. 5а – 5в:", "„Глава втора „а“", "НОВА",
             "Чл. 5а. (1) Първа.", "(2) Втора.", "Чл. 5б. Трета.", "Чл. 5в. Четвърта.“",
             "Преходни и заключителни разпоредби",
             "§ 2. Законът влиза в сила от деня на обнародването му в „Държавен вестник“, с "
             "изключение на:",
             "1. параграф 1 относно чл. 5б – 5в, които влизат в сила 6 месеца след "
             "обнародването на закона в „Държавен вестник“;",
             "2. параграф 1 относно чл. 5а, ал. 2, която влиза в сила от 1 януари "
             "2030 г."]  # fmt: skip
    located, clauses = ops_for_act(split_instructions(lines), own=True, target_title="Закон за "
                                   "проба", target_genitive="Закона за проба")  # fmt: skip
    got = split_by_clauses(located, [c.op for c in clauses], "2026-01-02")
    dates = {tuple(path_slug(t) for t in x.op.targets): x.in_force[0] for x in got if x.in_force}
    assert dates[("glava-2a", "chl-5a")] == "2026-01-02"
    assert dates[("chl-5b",)] == dates[("chl-5v",)] == "2026-07-03"
    assert dates[("chl-5a/al-2",)] == "2030-01-01"
    rest = next(x for x in got if path_slug(x.op.targets[0]) == "glava-2a")
    assert "(2) Втора." not in rest.op.payload and "Чл. 5б. Трета." not in rest.op.payload


def test_in_force_term_moved_to_a_date_and_a_clause_added() -> None:
    """ДВ бр. 11/2020, § 71: in § 229 of the ЗИД на ЗСВ (бр. 62/2016) "три години след
    обнародването …" becomes "от 1 януари 2021 г."; ДВ бр. 76/2016, § 11 adds a point to
    that §: "2. параграфи 156, 158 и 195, които влизат в сила от 1 януари 2018 г."."""
    from murtvi.export.build import postponements
    from murtvi.model import DvIssue
    from murtvi.timeline import Source

    def src(n: int, y: int) -> Source:
        return Source(id=f"{n}/{y}", title="ЗИД", short="ЗИД", url="", sha256="", id_mat=1,
                      dv=DvIssue(year=y, number=n, date=f"{y}-01-01"))  # fmt: skip

    term = ["§ 71. В Закона за изменение и допълнение на Закона за съдебната власт (обн., ДВ, "
            "бр. 62 от 2016 г.; изм., бр. 76 от 2016 г.) в преходните и заключителните "
            "разпоредби се правят следните изменения:",
            "2. В § 229, т. 4 думите „три години след обнародването на закона в „Държавен "
            "вестник“ се заменят с „от 1 януари 2021 г.“."]  # fmt: skip
    added = ["§ 11. В Закона за изменение и допълнение на Закона за съдебната власт (ДВ, бр. "
             "62 от 2016 г.) в § 229 от преходните и заключителните разпоредби се правят "
             "следните изменения и допълнения:", "1. Създава се нова т. 2:",
             "„2. параграфи 156, 158 и 195, които влизат в сила от 1 януари 2018 "
             "г.;“."]  # fmt: skip
    got = postponements([(src(11, 2020), term), (src(76, 2016), added)],
                        ["Закона за съдебната власт"])  # fmt: skip
    assert [x[:3] for x in got[(62, 2016)]] == [
        (229, "promulgation+3y", "2021-01-01"),
        (229, "+", "2. параграфи 156, 158 и 195, които влизат в сила от 1 януари 2018 г."),
    ]


def test_in_force_clause_on_a_paragraph_an_instruction_creates() -> None:
    """ "§ 36. Разпоредбата на § 14 относно чл. 147, ал. 8 влиза в сила от 1 януари 2011 г."
    (ДВ бр. 54/2010, ЗДвП), where § 14, т. 2 creates ал. 7 и 8: ал. 7 at once."""
    from murtvi.amend.instructions import ops_for_act, split_instructions
    from murtvi.export.build import split_by_clauses

    lines = ["ЗАКОН", "за изменение и допълнение на Закона за проба",
             "§ 14. В чл. 147 се създават ал. 7 и 8:", "„(7) Седма.", "(8) Осма.“",
             "§ 36. Разпоредбата на § 14 относно чл. 147, ал. 8 влиза в сила от 1 януари "
             "2011 г."]  # fmt: skip
    located, clauses = ops_for_act(split_instructions(lines), own=True, target_title="Закон за "
                                   "проба", target_genitive="Закона за проба")  # fmt: skip
    got = split_by_clauses(located, [c.op for c in clauses], "2010-07-16")
    dates = {tuple(path_slug(t) for t in x.op.targets): x.in_force[0] for x in got if x.in_force}
    assert dates == {("chl-147/al-7",): "2010-07-20", ("chl-147/al-8",): "2011-01-01"}


def test_in_force_clause_with_an_exception_on_paragraphs_an_op_adds() -> None:
    """ "§ 38. Разпоредбите на § 19 относно чл. 150а и § 20 относно чл. 151 влизат в сила от
    19 януари 2013 г., с изключение на разпоредбите на чл. 151, ал. 5, 6, 7 и 9" (ДВ бр.
    54/2010, ЗДвП), where § 20 creates ал. 5 – 9: ал. 8 takes the 2013 date (#106)."""
    from murtvi.amend.instructions import ops_for_act, split_instructions
    from murtvi.export.build import split_by_clauses

    lines = ["ЗАКОН", "за изменение и допълнение на Закона за проба",
             "§ 19. Създава се чл. 150а:", "„Чл. 150а. Нов.“",
             "§ 20. В чл. 151 се правят следните изменения и допълнения:",
             "1. Алинея 1 се изменя така:", "„(1) Първа.“", "2. Създават се ал. 5 – 9:",
             "„(5) Пета.", "(6) Шеста.", "(7) Седма.", "(8) Осма.", "(9) Девета.“",
             "Преходни и заключителни разпоредби",
             "§ 38. Разпоредбите на § 19 относно чл. 150а и § 20 относно чл. 151 влизат в сила "
             "от 19 януари 2013 г., с изключение на разпоредбите на чл. 151, ал. 5, 6, 7 и "
             "9."]  # fmt: skip
    located, clauses = ops_for_act(split_instructions(lines), own=True, target_title="Закон за "
                                   "проба", target_genitive="Закона за проба")  # fmt: skip
    got = split_by_clauses(located, [c.op for c in clauses], "2010-07-16")
    dates = {path_slug(t): x.in_force[0] for x in got if x.in_force for t in x.op.targets}
    assert dates["chl-150a"] == dates["chl-151/al-1"] == dates["chl-151/al-8"] == "2013-01-19"
    assert {dates[f"chl-151/al-{k}"] for k in (5, 6, 7, 9)} == {"2010-07-20"}


# --- НПК (#16) ---


def test_in_force_clause_extended_at_its_end() -> None:
    """ДВ бр. 32/2009: "В § 68 от преходните и заключителните разпоредби на Закона за
    изменение и допълнение на Данъчно-осигурителния процесуален кодекс (ДВ, бр. 12 от 2009
    г.) накрая се добавя „и § 2 - 10, … § 37 - 51, …, които влизат в сила от 1 януари 2010
    г.“": the ЗИД на ДОПК of бр. 12/2009 amends НПК in its § 39, now from 1.01.2010."""
    from murtvi.export.build import postponements
    from murtvi.model import DvIssue
    from murtvi.timeline import Source

    def src(title: str, n: int, y: int) -> Source:
        return Source(id=title, title=title, short=title, url="", sha256="", id_mat=1,
                      dv=DvIssue(year=y, number=n, date=f"{y}-01-01"))  # fmt: skip

    lines = ["Параграф единствен. В § 68 от преходните и заключителните разпоредби на Закона "
             "за изменение и допълнение на Данъчно-осигурителния процесуален кодекс (ДВ, бр. "
             "12 от 2009 г.) накрая се добавя „и § 2 - 10, § 12, т. 1 и 2 - относно ал. 3, "
             "§ 37 - 51, § 52, т. 4, буква „а“ и § 53 - 64, които влизат в сила от 1 януари "
             "2010 г.“."]  # fmt: skip
    dopk = src(
        "Закон за изменение и допълнение на Данъчно-осигурителния процесуален кодекс", 12, 2009
    )
    mover = src("Закон за допълнение на Данъчно-осигурителния процесуален кодекс", 32, 2009)
    got = postponements([(dopk, []), (mover, lines)], ["Наказателно-процесуалния кодекс"])
    ((sec, old, clause, _, of),) = got[(12, 2009)]
    assert (sec, old, of) == (68, "+", "Данъчно-осигурителния процесуален кодекс")
    assert clause.startswith("§ 2 - 10") and clause.endswith("от 1 януари 2010 г.")


def test_act_named_without_its_hyphen_or_misspelt() -> None:
    """ "В Наказателнопроцесуалния кодекс (обн., …)" (ДВ бр. 109/2007, § 28) and "В
    Наказателно-процесуалня кодекс (обн., …)" (ДВ бр. 20/2021, § 345) amend НПК."""
    from murtvi.amend.instructions import ops_for_act, split_instructions

    for name in ("Наказателнопроцесуалния кодекс", "Наказателно-процесуалня кодекс"):
        lines = ["ЗАКОН", "за проба", "Преходни и заключителни разпоредби",
                 f"§ 28. В {name} (обн., ДВ, бр. 86 от 2005 г.) в чл. 401, ал. 1 думите „т. 3“ "
                 "се заменят с „т. 4“."]  # fmt: skip
        mine, _ = ops_for_act(split_instructions(lines), own=False, target_title="Наказателно-"
                              "процесуален кодекс", target_genitive="Наказателно-процесуалния "
                              "кодекс", aliases=["Наказателно-процесуалня кодекс"])  # fmt: skip
        assert [x.op.kind for x in mine] == ["replace-words"], name


def test_collapsed_nested_quote_at_the_end_and_after_the_anchor() -> None:
    """ДВ drops the outer closing quote after a nested one at the end of the text ("се
    добавя „или на Агенция „Митници“.", бр. 93/2011, § 4) and after an anchor ("след думите
    „Агенция „Митници“ се добавя", бр. 51/2026, § 17); in "се добавя „глава първа „а“, след
    думите „…“" (бр. 61/2025, § 45) the added words end at "„а“"."""
    ops, _ = classify_text("В т. 3 съюзът „или“ се заменя със запетая и след думите „военната "
                           "полиция“ се добавя „или на Агенция „Митници“.", _Ctx())  # fmt: skip
    assert [(o.kind, o.new) for o in ops][-1] == ("insert-words", "или на Агенция „Митници“")
    ops, _ = classify_text("В т. 3 след думите „Агенция „Митници“ се добавя „и органите в "
                           "Комисията“.", _Ctx())  # fmt: skip
    assert [(o.anchor, o.new) for o in ops] == [("Агенция „Митници“", "и органите в Комисията")]
    ops, _ = classify_text("В ал. 2 след думите „глава първа“ се поставя запетая и се добавя "
                           "„глава първа „а“, след думите „и за престъпления по“ се добавя "
                           "„чл. 193, ал. 4“.", _Ctx())  # fmt: skip
    assert [o.new for o in ops] == ["глава първа „а“", "чл. 193, ал. 4"]


def test_comma_after_a_quoted_name_replaced_with_a_conjunction() -> None:
    """ "В т. 2 след думата „полицай“ запетаята се заменя с „и“" in "„разследващ полицай“,
    служителите …" (ДВ бр. 16/2026, § 40): the quote stays where it was."""
    st = _state("Чл. 52. (1) Органи са:",
                "2. служителите на длъжност „разследващ полицай“, служителите от Агенция "
                "„Митници“ и други.")  # fmt: skip
    _apply(st, "В чл. 52, ал. 1, т. 2 след думата „полицай“ запетаята се заменя с „и“.")
    assert _text(st, "chl-52/al-1/t-2") == (
        "служителите на длъжност „разследващ полицай“ и служителите от Агенция „Митници“ и други."
    )


def test_words_joining_a_quoted_name_go_after_its_quote() -> None:
    """ "след думата „сигурност“ се добавя „или на Министерството на вътрешните работи“" in
    "Агенция „Национална сигурност“ по реда" (ДВ бр. 14/2015, § 107)."""
    st = _state("Чл. 175. (1) Средствата се прилагат от Агенция „Национална сигурност“ по реда.")
    _apply(st, "В чл. 175, ал. 1 след думата „сигурност“ се добавя „или на Министерството“.")
    assert _text(st, "chl-175/al-1") == (
        "Средствата се прилагат от Агенция „Национална сигурност“ или на Министерството по реда."
    )


def test_chapter_repealed_with_its_articles_then_created_anew() -> None:
    """ "Глава двадесет и шеста с чл. 368 и 369 се отменя" (ДВ бр. 32/2010, § 54) takes чл.
    369а too, which § 55 then repeals by name; "Създава се нова глава двадесет и шеста с нови
    чл. 368 и 369" (бр. 71/2013) puts it back."""
    st = _state("Глава двадесет и шеста", "УСКОРЯВАНЕ", "Чл. 368. Първи.", "Чл. 369. Втори.",
                "Чл. 369а. Трети.", "Глава двадесет и седма", "ДРУГА",
                "Чл. 370. Четвърти.")  # fmt: skip
    _apply(st, "Глава двадесет и шеста с чл. 368 и 369 се отменя.")
    assert {s: st.nodes[s].status for s in ("glava-26", "chl-368", "chl-369a", "chl-370")} == {
        "glava-26": "repealed", "chl-368": "repealed", "chl-369a": "repealed",
        "chl-370": "live"}  # fmt: skip
    _apply(st, "Член 369а се отменя.")
    _apply(st, "Създава се нова глава двадесет и шеста с нови чл. 368 и 369:",
           payload=["„Глава двадесет и шеста", "НОВА", "Чл. 368. Нов първи.",
                    "Чл. 369. Нов втори.“"])  # fmt: skip
    assert st.nodes["chl-368"].status == "live" and _text(st, "chl-368") == "Нов първи."


def test_section_heading_dropped_repealed_and_put_after_an_article() -> None:
    """ДВ бр. 63/2017: "В глава деветнадесета наименованието „Раздел І Предаване на съд“ се
    заличава" (§ 37) — the articles stay in the chapter; "В глава деветнадесета раздел ІІ с
    чл. 254 … се отменя" (§ 46); "В глава тридесет и шеста след чл. 479 се създава
    наименование „Раздел V Решение по …“" (§ 100)."""
    st = _state("Глава деветнадесета", "ПРЕДАВАНЕ", "Раздел I", "Предаване на съд",
                "Чл. 247. Първи.", "Раздел II", "Подготвителни", "Чл. 254. Втори.",
                "Глава тридесет и шеста", "СЪТРУДНИЧЕСТВО", "Раздел IV", "Трансфер",
                "Чл. 479. Трети.", "Чл. 480. Четвърти.")  # fmt: skip
    g19, g36 = _Ctx(path=parse_slug("glava-19")), _Ctx(path=parse_slug("glava-36"))
    _apply(st, "В глава деветнадесета наименованието „Раздел І Предаване на съд“ се заличава.", g19)
    assert st.nodes["glava-19/razdel-1"].status == "repealed"
    assert st.nodes["chl-247"].parent == "glava-19" and st.nodes["chl-247"].status == "live"
    _apply(st, "В глава деветнадесета раздел ІІ с чл. 254 се отменя.", g19)
    assert st.nodes["glava-19/razdel-2"].status == st.nodes["chl-254"].status == "repealed"
    _apply(st, "В глава тридесет и шеста след чл. 479 се създава наименование „Раздел V Решение "
           "по компетентност“.", g36)  # fmt: skip
    assert st.nodes["glava-36/razdel-5"].heading == "Решение по компетентност"
    assert st.nodes["chl-480"].parent == "glava-36/razdel-5"


def test_number_edits_in_a_list_of_articles() -> None:
    """In "по чл. 95 - 110, 219, 224, 278 - 278в, 282": "числото „278“ се заменя с „277а“"
    (ДВ бр. 27/2009) is the range's start, not the "278" of "278в"; "след думите „чл. 219“"
    … „220“ (бр. 42/2015) is an item; „95 – 110“ deleted (бр. 74/2015) leaves "по чл. 219"."""
    st = _state("Чл. 35. (2) Подсъдни са делата по чл. 95 - 110, 219, 224, 278 - 278в, 282.")
    _apply(st, "В чл. 35, ал. 2 числото „278“ се заменя с „277а“.")
    _apply(st, "В чл. 35, ал. 2 след думите „219“ се добавя „220“.")
    _apply(st, "В чл. 35, ал. 2 думите „95 – 110“ се заличават.")
    assert _text(st, "chl-35/al-2") == "Подсъдни са делата по чл. 219, 220, 224, 277а - 278в, 282."


def test_designators_put_into_a_list_get_a_comma() -> None:
    """ "след думите „глава осма“ се добавя „глава осма „а“" (ДВ бр. 60/2011, § 4) and "преди
    думите „глава пета“ се добавя „глава трета, раздел III“" (бр. 39/2016, § 146)."""
    st = _state("Чл. 172. (2) По глава първа, глава пета, глава осма, глава девета.")
    _apply(st, "В чл. 172, ал. 2 след думите „глава осма“ се добавя „глава осма „а“.")
    _apply(st, "В чл. 172, ал. 2 преди думите „глава пета“ се добавя „глава трета, раздел III“.")
    assert _text(st, "chl-172/al-2") == (
        "По глава първа, глава трета, раздел III, глава пета, глава осма, глава осма „а“, "
        "глава девета."
    )


def test_context_continues_after_a_comma_and_v() -> None:
    """ "1. В чл. 194, в ал. 1: … б) създава се т. 2а:" (ДВ бр. 7/2018, § 65)."""
    from murtvi.parse.amending import _read_context

    ctx, rest = _read_context("В чл. 194, в ал. 1:", _Ctx())
    assert path_slug(ctx.path) == "chl-194/al-1" and rest == ":"


def test_comma_after_words_and_other_words_deleted() -> None:
    """ "запетаята след думите „научната степен“ и думите „научното звание“ се заличават"
    (ДВ бр. 101/2010, § 49)."""
    st = _state(
        "Чл. 145. (1) Посочват се специалността, научната степен, научното звание и длъжността."
    )
    _apply(st, "В чл. 145, ал. 1 запетаята след думите „научната степен“ и думите „научното "
           "звание“ се заличават.")  # fmt: skip
    assert _text(st, "chl-145/al-1") == "Посочват се специалността, научната степен и длъжността."


def test_word_with_another_ending_found_once() -> None:
    """ "думите „и типа на затворническо заведение“ се заличават" in "… и типа на
    затворническото заведение за …" (ДВ бр. 63/2017, § 4)."""
    st = _state("Чл. 39. (3) Съдът определя режима, и типа на затворническото заведение за него.")
    _apply(st, "В чл. 39, ал. 3 думите „и типа на затворническо заведение“ се заличават.")
    assert _text(st, "chl-39/al-3") == "Съдът определя режима, за него."


def test_last_sentence_replaced_by_a_lead_into_points() -> None:
    """ "В ал. 1 изречение второ се изменя така: „Искането се уважава, освен ако: / 1. … / 2.
    …“" (ДВ бр. 59/2026, § 18 on чл. 423)."""
    st = _state("Чл. 423. (1) Осъденият може да поиска. Искането се уважава, освен ако се е укрил.")
    _apply(st, "В чл. 423, ал. 1 изречение второ се изменя така:",
           payload=["„Искането се уважава, освен ако:", "1. се е укрил;",
                    "2. не се е явил.“"])  # fmt: skip
    assert _text(st, "chl-423/al-1") == "Осъденият може да поиска. Искането се уважава, освен ако:"
    assert _text(st, "chl-423/al-1/t-2") == "не се е явил."


def test_unit_voided_by_ks_enacted_anew() -> None:
    """ "В чл. 351 ал. 2 се изменя така:" (ДВ бр. 96/2018) after КС Решение № 14/2018."""
    st = _state("Чл. 351. (1) Първа.", "(2) Втора.")
    st.nodes["chl-351/al-2"].status = "voided"
    _apply(st, "В чл. 351 ал. 2 се изменя така:", payload=["„(2) Нова втора.“"])
    status: str = st.nodes["chl-351/al-2"].status  # widened: mypy keeps the "voided" set above
    assert status == "live" and _text(st, "chl-351/al-2") == "Нова втора."


def test_ks_voids_a_whole_sentence() -> None:
    """ "Обявява за противоконституционна разпоредбата на чл. 64, ал. 2, изречение второ от
    Наказателно-процесуалния кодекс" (КС Решение № 13/2021)."""
    lines = ["РЕШИ:",
             "Обявява за противоконституционна разпоредбата на чл. 64, ал. 2, изречение второ "
             "от Наказателно-процесуалния кодекс (обн., ДВ, бр. 86 от 28.10.2005 г.)."]  # fmt: skip
    ops = ks_ops(lines, ["Наказателно-процесуалния кодекс"])
    assert [(o.kind, path_slug(o.targets[0]), o.sentence) for o in ops] == [
        ("delete-words", "chl-64/al-2", "второ")
    ]


def test_ops_on_a_unit_an_act_creates_later_wait_for_it() -> None:
    """Глава 31а (ДВ бр. 13/2011) is in force from 1.01.2012; бр. 61/2011 amends its чл.
    411а, ал. 2 and changes words бр. 13/2011 puts into чл. 35 before that day."""
    from murtvi.amend.instructions import Instruction, Located
    from murtvi.export.build import defer_to_pending
    from murtvi.model import DvIssue
    from murtvi.timeline import Group, Source

    def src(n: int, date: str) -> Source:
        return Source(id=f"{n}", title="ЗИД", short="ЗИД", url="", sha256="", id_mat=1,
                      dv=DvIssue(year=2011, number=n, date=date))  # fmt: skip

    ins = Instruction(path=(), text="", line=0)

    def loc(text: str, payload: list[str] | None = None) -> Located:
        (o,) = classify_text(text, _Ctx(), payload=payload or [])[0]
        return Located(o, ins, ins)

    a, b = src(13, "2011-02-11"), src(61, "2011-08-09")
    made = Group(a, (), "§ 8", [loc("Създава се глава тридесет и първа „а“ с чл. 411а – 411е:",
                                    ["„Глава тридесет и първа „а“", "Чл. 411а. Текст."])],
                 "2012-01-01", "date", 1)  # fmt: skip
    words = Group(a, (), "§ 1",
                  [loc("В чл. 35, ал. 2 думите „243 - 246“ се заменят с „244а – 246“.")],
                  "2012-01-01", "date", 2)  # fmt: skip
    edit = Group(b, (), "§ 2", [loc("В чл. 411в, ал. 2 думите „чл. 243“ се заличават."),
                                loc("В чл. 35, ал. 2 думите „244а – 246“ се заменят с "
                                    "„243 – 246“."),
                                loc("В чл. 5 думите „а“ се заличават.")],
                 "2011-08-13", "date", 3)  # fmt: skip
    got = defer_to_pending([made, words, edit])
    dates = sorted((g.in_force, len(g.ops)) for g in got if g.source is b)
    assert dates == [("2011-08-13", 1), ("2012-01-01", 2)]


def test_in_article_reference_follows_the_article_renumbered() -> None:
    """ "лицата по ал. 1 и 2" in чл. 247б, ал. 3 (ДВ бр. 63/2017), the article renumbered
    чл. 247в by бр. 110/2020: the reference meant its own article's ал. 1 all along."""
    from murtvi.export.build import _slug_at

    by_lineage = {
        7: [("chl-247b/al-1", "2017-11-06", "2021-06-30"), ("chl-247v/al-1", "2021-06-30", None)]
    }
    assert _slug_at(by_lineage, 7, "2018-01-01") == "chl-247b/al-1"
    assert _slug_at(by_lineage, 7, "2022-01-01") == "chl-247v/al-1"
    assert _slug_at(by_lineage, 8, "2022-01-01") is None


def test_citation_number_replaced_is_a_new_enactment() -> None:
    """ "в т. 1 думите „и 2“ се заменят с „и 3“" in "по чл. 320, ал. 1 и 2" (ДВ бр. 63/2017),
    with ал. 2 of чл. 320 renumbered ал. 3 by the same act."""
    st = _state("Чл. 323. (1) Връща се:", "1. по чл. 320, ал. 1 и 2;")
    before = st.nodes["chl-323/al-1/t-1"].enactment
    _apply(st, "В чл. 323, ал. 1, т. 1 думите „и 2“ се заменят с „и 3“.")
    assert st.nodes["chl-323/al-1/t-1"].enactment != before


def test_act_named_after_part_of_the_code() -> None:
    """ "… чл. 356к и 393 от особената част на Наказателния кодекс" (НПК чл. 172, ал. 2)."""
    reg = load_registry()
    refs = extract_refs("престъпления по чл. 356к и 393 от особената част на Наказателния кодекс",
                        act="npk", src=parse_slug("chl-172/al-2"), registry=reg)  # fmt: skip
    assert refs and all(r.act != "npk" for r in refs)


# --- ЗДДС (#20) ---


def test_in_force_exception_narrowed_by_a_subject() -> None:
    """ "Законът влиза в сила от 1 декември 2013 г., с изключение на § 7, т. 1, 2, 3, 4, 5,
    т. 6 – относно част втора на приложение № 2 към глава деветнадесета „а“, и т. 7, които
    влизат в сила от 1 януари 2014 г." (ДВ бр. 98/2013, § 10, as amended by бр. 104/2013): the
    "относно" words name no unit, and "и т. 7" is § 7, т. 7."""
    ops, _ = classify_text(
        "Законът влиза в сила от 1 декември 2013 г., с изключение на § 7, т. 1, 2, 3, 4, 5, "
        "т. 6 – относно част втора на приложение № 2 към глава деветнадесета „а“, и т. 7, "
        "които влизат в сила от 1 януари 2014 г.",
        _Ctx(),
        unit="§ 10",
        in_supplementary=True,
    )
    got = [([path_slug(t) for t in o.targets], o.in_force) for o in ops]
    assert got == [
        ([], "2013-12-01"),
        ([f"par-7/t-{k}" for k in range(1, 8)], "2014-01-01"),
    ]


def test_in_force_clause_extended_with_an_exception() -> None:
    """ "В Закона за изменение и допълнение на Данъчно-осигурителния процесуален кодекс (ДВ,
    бр. 98 от 2013 г.) в § 10 накрая се добавя „с изключение на § 7, т. 1 …, които влизат в
    сила от 1 януари 2014 г.“" (ДВ бр. 104/2013, § 5)."""
    from murtvi.export.build import postponements
    from murtvi.model import DvIssue
    from murtvi.timeline import Source

    def src(n: int, y: int, title: str) -> Source:
        return Source(id=f"{n}", title=title, short="", url="", sha256="", id_mat=1,
                      dv=DvIssue(year=y, number=n, date=f"{y}-12-01"))  # fmt: skip

    dopk = src(
        98, 2013, "Закон за изменение и допълнение на Данъчно-осигурителния процесуален кодекс"
    )
    lines = ["ЗАКОН", "за изменение и допълнение на Закона за уреждане правата",
             "§ 5. В Закона за изменение и допълнение на Данъчно-осигурителния процесуален кодекс "
             "(ДВ, бр. 98 от 2013 г.) в § 10 накрая се добавя „с изключение на § 7, т. 1, 2 и т. "
             "7, които влизат в сила от 1 януари 2014 г.“."]  # fmt: skip
    got = postponements([(dopk, []), (src(104, 2013, "Закон за изменение"), lines)],
                        ["Закона за данък върху добавената стойност"])  # fmt: skip
    ((sec, mark, clause, _, of),) = got[(98, 2013)]
    assert (sec, mark, of) == (10, "+", "Данъчно-осигурителния процесуален кодекс")
    assert clause == "§ 7, т. 1, 2 и т. 7, които влизат в сила от 1 януари 2014 г."


def test_final_mark_replaced() -> None:
    """ "В т. 4 накрая точката и запетаята се заменя с точка" (ДВ бр. 106/2023, § 14)."""
    st = _state("Чл. 9. (1) Освободени са:", "4. доставките;", "5. вносът.")
    _apply(st, "В чл. 9, ал. 1, т. 4 накрая точката и запетаята се заменя с точка.")
    assert _text(st, "chl-9/al-1/t-4") == "доставките."


def test_words_and_the_comma_before_them_replaced() -> None:
    """ "думите „когато стоките престанат …“ и запетаята пред тях се заменят със „само
    когато …“" (ДВ бр. 96/2019, § 30, т. 8)."""
    st = _state("Чл. 16. (5) Данъкът е изискуем, когато стоките престанат да са под режима.")
    _apply(st, "В чл. 16, ал. 5 думите „когато стоките престанат да са под режима“ и запетаята "
           "пред тях се заменят със „само когато стоките се допуснат“.")  # fmt: skip
    assert _text(st, "chl-16/al-5") == "Данъкът е изискуем само когато стоките се допуснат."


def test_words_replaced_with_a_conjunction_named() -> None:
    """ "думите „на концесия … и“ се заменят със съюза „или“, а думите „за добив“ се
    заличават" (ДВ бр. 17/2021, § 79)."""
    st = _state(
        "Чл. 3. (5) Не е дейност предоставянето на концесия за строителство и на право за добив."
    )
    _apply(st, "В чл. 3, ал. 5 думите „на концесия за строителство и“ се заменят със съюза "
           "„или“, а думите „за добив“ се заличават.")  # fmt: skip
    assert _text(st, "chl-3/al-5") == "Не е дейност предоставянето или на право."


def test_renumbered_without_the_article() -> None:
    """ "Досегашна ал. 3а става ал. 3б." (ДВ бр. 115/2025, § 34, т. 3)."""
    st = _state("Чл. 107. (3) Първа.", "(3а) Втора.")
    _apply(st, "В чл. 107 досегашна ал. 3а става ал. 3б.")
    assert "chl-107/al-3b" in st.nodes and _text(st, "chl-107/al-3b") == "Втора."


def test_new_text_closed_after_a_point_and_again_after_the_next() -> None:
    """ "§ 22. Член 103 се изменя така: „… 4. …, т. 1.“ / 5. …, т. 1.“" (ДВ бр. 115/2025):
    the quote ДВ closed after т. 4 is stray; т. 5 is new text, not a point of § 22."""
    from murtvi.amend.instructions import split_instructions

    lines = ["ЗАКОН", "за изменение", "§ 22. Член 103 се изменя така:", "„Дата",
             "Чл. 103. Дата е:", "4. първият ден.“", "5. вторият ден.“",
             "§ 23. Член 105 се отменя."]  # fmt: skip
    sec = split_instructions(lines)[0]
    assert not sec.children and sec.payload[-2:] == ["4. първият ден.", "5. вторият ден.“"]


def test_everywhere_words_not_read_with_another_ending() -> None:
    """ "Навсякъде думите „министърът на икономиката“ и „министъра на икономиката“ се заменят
    съответно с „… и индустрията“" (ДВ бр. 41/2024, § 58): each form is its own op; the one
    for „Министъра“ must not take the „Министърът“ the other op already changed."""
    st = _state("Чл. 138. (6) Министърът на икономиката определя с наредба.")
    pairs = [("министърът на икономиката", "министърът на икономиката и индустрията"),
             ("министъра на икономиката", "министъра на икономиката и индустрията")]  # fmt: skip
    for old, new in pairs:
        op = AmendOp("replace-words", "§ 58", "", targets=[], old=old, new=new, everywhere=True)
        st.apply(op, _change())
    assert (
        _text(st, "chl-138/al-6") == "Министърът на икономиката и индустрията определя с наредба."
    )


def test_space_before_a_comma_in_quoted_words() -> None:
    """ "думите „букви „в“, „и“, „к“, „л“ и „м“ се заменят с „букви „в“, „и“, „к“, „л“ , „м“
    и „н“" (ДВ бр. 9/2017, § 17), then "думите „чл. 171, т. 2, букви „в“, „к“, „л“ , „м“ и
    „н“ …" (бр. 60/2020, § 58): ДВ's space before the comma is not in the text."""
    st = _state("Чл. 172. (4) За нарушения по чл. 171, т. 2, букви „в“, „и“, „к“, „л“ и „м“.")
    _apply(st, "В чл. 172, ал. 4 думите „букви „в“, „и“, „к“, „л“ и „м“ се заменят с „букви „в“, "
           "„и“, „к“, „л“ , „м“ и „н“.")  # fmt: skip
    assert (
        _text(st, "chl-172/al-4")
        == "За нарушения по чл. 171, т. 2, букви „в“, „и“, „к“, „л“, „м“ и „н“."
    )


def test_a_later_act_creating_the_unit_anew_does_not_hold_back_a_ruling() -> None:
    """КС Решение № 11/2024 (ДВ бр. 57/2024) voids ГПК чл. 78а; бр. 55/2025 creates it anew
    from 12.07.2025. The recipe lists the ruling last, but the law is published after it: the
    voiding takes effect on 9.07.2024."""
    from murtvi.amend.instructions import Instruction, Located
    from murtvi.export.build import defer_to_pending
    from murtvi.model import DvIssue
    from murtvi.timeline import Group, Source

    def src(n: int, y: int, date: str, ks: bool = False) -> Source:
        return Source(id=f"{n}-{y}", title="", short="", url="", sha256="", id_mat=1, ks=ks,
                      dv=DvIssue(year=y, number=n, date=date))  # fmt: skip

    ins = Instruction(path=(), text="", line=0)
    (new,) = classify_text("Създава се чл. 78а:", _Ctx(), payload=["„Чл. 78а. Текст.“"])[0]
    void = AmendOp("repeal", "", "", targets=[parse_slug("chl-78a")], note="ks-voided")
    law = Group(
        src(55, 2025, "2025-07-09"), (), "§ 1", [Located(new, ins, ins)], "2025-07-12", "date", 1
    )
    ruling = Group(src(57, 2024, "2024-07-05", ks=True), (), "", [Located(void, ins, ins)],
                   "2024-07-09", "date", 2)  # fmt: skip
    got = defer_to_pending([law, ruling])
    assert [(g.source.dv.number, g.in_force) for g in got] == [
        (55, "2025-07-12"),
        (57, "2024-07-09"),
    ]


def test_section_title_quoted_in_its_heading() -> None:
    """ "След чл. 187 се създава наименование раздел ІІа: „Раздел ІІа „Конкурс за повишаване
    … власт“." (ДВ бр. 1/2011, § 59): the title is not quoted."""
    st = _state(
        "Глава девета", "КОНКУРСИ", "Раздел II", "Младши", "Чл. 187. Текст.", "Чл. 188. Друг."
    )
    _apply(st, "След чл. 187 се създава наименование раздел ІІа: „Раздел ІІа „Конкурс за "
           "повишаване в длъжност“.", _Ctx(path=parse_slug("glava-9")))  # fmt: skip
    assert st.nodes["glava-9/razdel-2a"].heading == "Конкурс за повишаване в длъжност"


def test_instructions_on_an_annex_are_units_of_the_annex() -> None:
    """ "В приложение № 2 към глава деветнадесета „а“ се създава част трета:" (ДВ бр.
    18/2020, § 63, т. 2) is no "част трета" of ЗДДС but of its приложение № 2; so are the
    points under such a context. "В приложенията" names no one annex: still not applied."""
    ops, sub = classify_text("В приложение № 2 към глава деветнадесета „а“ се създава част трета:",
                             _Ctx(), payload=["„Част трета", "1. Зърно.“"])  # fmt: skip
    assert [(o.kind, [path_slug(t) for t in o.targets]) for o in ops] == [
        ("insert", ["pril-2/chast-3"])
    ]
    ops, _ = classify_text("В т. 3 думата „отпадъци“ се заменя с „стоки“.", sub)
    assert [(o.kind, [path_slug(t) for t in o.targets]) for o in ops] == [
        ("replace-words", ["pril-2/t-3"])
    ]
    ops, sub = classify_text("В приложенията думата „отпадъци“ се заменя с „стоки“.", _Ctx())
    assert [(o.kind, o.note) for o in ops] == [("unparsed", "annex")]


def test_a_part_with_a_letter_suffix_keeps_it_in_lean() -> None:
    """ "Създава се част четвърта „а“ с чл. 65а" (ЗДДС, ДВ бр. 96/2019): `.part 4 1`, not the
    `.part 4` of част четвърта."""
    from murtvi.certify.lean import lean_seg, seg_key

    (seg,) = parse_slug("chast-4a")
    assert lean_seg(seg_key(seg)) == ".part 4 1"
    assert lean_seg(seg_key(parse_slug("chast-4")[0])) == ".part 4 0"


def test_quoted_words_spaced_otherwise_than_the_text() -> None:
    """ДВ types a space or a dash otherwise than the text: „по чл.12, ал. 2“ (бр. 108/2006,
    § 101, т. 16); „членка-домакин“ for „членка – домакин“ (бр. 102/2022, § 4); a comma
    glued to the quote is the comma before the words (бр. 115/2025, § 25; бр. 106/2023,
    § 16), or a stray when the comma after them goes too (бр. 102/2022, § 30)."""
    st = _state(
        "Чл. 1. (1) Не се включват доставките по чл. 12, ал. 2.",
        "(2) Признати от държавата членка – домакин.",
        "(3) Регистрация по реда на чл. 96, ал. 1 за оборота;",
        "(4) Не подаде справката по чл. 125, ал. 1, декларацията по чл. 125, ал. 2, отчетните "
        "регистри по чл. 124, или не ги подаде.",
        "(5) Наименование, идентификационен номер по чл. 84 от кодекса, номер по чл. 94.",
    )
    _apply(st, "В чл. 1, ал. 1 думите „по чл.12, ал. 2“ се заменят с „по чл. 82“.")
    assert _text(st, "chl-1/al-1") == "Не се включват доставките по чл. 82."
    _apply(st, "В чл. 1, ал. 2 думите „държавата членка-домакин“ се заменят с „приемащата "
               "държава“.")  # fmt: skip
    assert _text(st, "chl-1/al-2") == "Признати от приемащата държава."
    _apply(st, "В чл. 1, ал. 3 думите „,ал. 1 за оборота“ се заличават.")
    assert _text(st, "chl-1/al-3") == "Регистрация по реда на чл. 96;"
    _apply(st, "В чл. 1, ал. 4 думите „,декларацията по чл. 125, ал. 2, отчетните регистри по "
               "чл. 124“ се заменят с „или декларацията по чл. 125, ал. 2“.")  # fmt: skip
    assert _text(st, "chl-1/al-4") == (
        "Не подаде справката по чл. 125, ал. 1 или декларацията по чл. 125, ал. 2, или не ги "
        "подаде."
    )
    _apply(st, "В чл. 1, ал. 5 думите „,идентификационен номер по чл. 84 от кодекса“ и "
               "запетаята след тях се заличават.")  # fmt: skip
    assert _text(st, "chl-1/al-5") == "Наименование, номер по чл. 94."


def test_a_repealed_chapter_named_by_its_old_number() -> None:
    """ "Досегашната глава осемнадесета „…“ с чл. 152 – 159 се отменя" (ДВ бр. 105/2014,
    § 18): the chapter goes too, not only its articles."""
    ops, _ = classify_text("Досегашната глава осемнадесета „Облагане“ с чл. 152 – 153 се отменя.",
                           _Ctx())  # fmt: skip
    assert [(o.kind, [path_slug(t) for t in o.targets]) for o in ops] == [
        ("repeal", ["glava-18", "chl-152", "chl-153"])
    ]


def test_in_force_on_the_euro_day() -> None:
    """ЗВЕРБ (ДВ бр. 70/2024), § 60: "… § 37, т. 1 – 12 и 14 – 20 … влизат в сила от датата,
    определена в Решение на Съвета на Европейския съюз за приемането на еврото от Република
    България …": 1 януари 2026 г. (ПМС № 371/2025, § 12, ДВ бр. 1/2026)."""
    ops, _ = classify_text(
        "Параграф 5, ал. 1, § 37, т. 1 – 2 и 14 влизат в сила от датата, определена в Решение на "
        "Съвета на Европейския съюз за приемането на еврото от Република България, прието в "
        "съответствие с чл. 140, параграф 2 от Договора.",
        _Ctx(),
        in_supplementary=True,
    )
    assert [(o.in_force, [path_slug(t) for t in o.targets]) for o in ops] == [
        ("2026-01-01", ["par-5/al-1", "par-37/t-1", "par-37/t-2", "par-37/t-14"])
    ]
    ops, _ = classify_text("Законът влиза в сила от датата на въвеждане на еврото в Република "
                           "България.", _Ctx())  # fmt: skip
    assert [o.in_force for o in ops] == ["2026-01-01"]


def test_quoted_words_with_a_comma_the_text_lacks() -> None:
    """ДВ бр. 14/2022, § 41 replaced „и чл. 151а“ with „чл. 151а и чл. 156, ал. 1 и 16“, so
    the text reads „ал. 1 и 2 чл. 151а“; бр. 115/2025, § 54 quotes it with the comma."""
    st = _state("Чл. 1. На основание чл. 96, 97, 99, чл. 100, ал. 1 и 2 чл. 151а и чл. 156.")
    _apply(st, "В чл. 1 думите „чл. 96, 97, 99, чл. 100, ал. 1 и 2, чл. 151а и чл. 156“ се "
               "заменят с „чл. 96, 99, чл. 100, ал. 1 и 2, чл. 151а и чл. 156“.")  # fmt: skip
    assert _text(st, "chl-1") == "На основание чл. 96, 99, чл. 100, ал. 1 и 2, чл. 151а и чл. 156."


def test_a_letter_designator_typed_with_a_latin_letter() -> None:
    """ "a) непреодолима сила;" with a Latin "a" (ДВ бр. 106/2023, § 5, чл. 80, ал. 2): буква
    „а“ all the same, so "по букви „а“ – „в“" in буква „г“ finds it."""
    st = _state("Чл. 80. (1) Текст.", "(2) Корекции не се извършват в случаите на:",
                "1. загуба в резултат на:", "б) аварии;")  # fmt: skip
    _apply(st, "В чл. 80 ал. 2 се изменя така:", payload=[
        "„(2) Корекции не се извършват в случаите на:", "1. загуба в резултат на:",
        "a) непреодолима сила;", "б) аварии;", "в) фири;", "г) други, различни от тези по букви "
        "„а“ – „в“.“"])  # fmt: skip
    assert _text(st, "chl-80/al-2/t-1") == "загуба в резултат на:"
    assert _text(st, "chl-80/al-2/t-1/b-a") == "непреодолима сила;"


def test_in_force_clauses_on_one_point_about_different_paragraphs() -> None:
    """ДВ бр. 14/2022, § 51: "1. параграф 10 и § 43, т. 3 относно чл. 173, ал. 8, 9 и 10,
    които влизат в сила от 1 януари 2021 г.; 2. параграф 42, т. 2 и § 43, т. 2, буква „в“ и
    т. 3 относно чл. 173, ал. 12, 13 и ал. 15, т. 2, които влизат в сила от 1 юли 2022 г.":
    the paragraphs § 43, т. 3 creates take the date of the clause that names them; § 10
    keeps its own."""
    from murtvi.amend.instructions import ops_for_act, split_instructions
    from murtvi.export.build import split_by_clauses

    lines = ["ЗАКОН", "за изменение и допълнение на Закона за проба",
             "§ 10. В чл. 58 думите „едно“ се заменят с „две“.",
             "§ 43. В чл. 173 се правят следните допълнения:",
             "3. Създават се ал. 8 – 13:", "„(8) Осма.", "(9) Девета.", "(10) Десета.",
             "(11) Единадесета.", "(12) Дванадесета.", "(13) Тринадесета.“",
             "Заключителни разпоредби",
             "§ 51. Законът влиза в сила от деня на обнародването му в „Държавен вестник“ с "
             "изключение на:",
             "1. параграф 10 и § 43, т. 3 относно чл. 173, ал. 8, 9 и 10, които влизат в сила "
             "от 1 януари 2021 г.;",
             "2. параграф 43, т. 3 относно чл. 173, ал. 12 и 13, които влизат в сила от 1 юли "
             "2022 г."]  # fmt: skip
    located, clauses = ops_for_act(split_instructions(lines), own=True, target_title="Закон за "
                                   "проба", target_genitive="Закона за проба")  # fmt: skip
    got = split_by_clauses(located, [c.op for c in clauses], "2022-02-18")
    dates = {path_slug(t): x.in_force[0] for x in got if x.in_force for t in x.op.targets}
    assert {
        k: dates[k]
        for k in (
            "chl-173/al-8",
            "chl-173/al-10",
            "chl-173/al-11",
            "chl-173/al-12",
            "chl-173/al-13",
        )
    } == {
        "chl-173/al-8": "2021-01-01",
        "chl-173/al-10": "2021-01-01",
        "chl-173/al-11": "2022-02-18",
        "chl-173/al-12": "2022-07-01",
        "chl-173/al-13": "2022-07-01",
    }
    rest = [x for x in got if path_slug(x.op.targets[0]) == "chl-58"]
    assert rest and (rest[0].in_force is None or rest[0].in_force[0] == "2021-01-01")


def test_in_force_clauses_with_two_qualified_sections_and_an_article_they_share() -> None:
    """ЗИД на ЗОП (ДВ бр. 86/2018), § 141: "3. … § 23 относно чл. 39а, ал. 1 и ал. 3 …, §
    24 относно …, които влизат в сила от 1 ноември 2019 г.; 4. параграф 19 относно чл. 36а,
    ал. 5 и § 23 относно чл. 39а, ал. 2, които влизат в сила от 1 януари 2021 г.": each
    "относно" names the § before it; чл. 39а stands from the first of its paragraphs' days."""
    from murtvi.amend.instructions import ops_for_act, split_instructions
    from murtvi.export.build import split_by_clauses

    lines = ["ЗАКОН", "за изменение и допълнение на Закона за проба",
             "§ 19. В чл. 36а се създава ал. 5:", "„(5) Пета.“",
             "§ 23. Създава се чл. 39а:", "„Чл. 39а. Платформа", "(1) Първа.", "(2) Втора.",
             "(3) Трета.“", "§ 24. Член 43 се отменя.",
             "Заключителни разпоредби",
             "§ 141. Законът влиза в сила от 1 март 2019 г., с изключение на:",
             "1. параграф 23 относно чл. 39а, ал. 1 и 3, § 24 относно отмяна на чл. 43, които "
             "влизат в сила от 1 ноември 2019 г.;",
             "2. параграф 19 относно чл. 36а, ал. 5 и § 23 относно чл. 39а, ал. 2, които влизат "
             "в сила от 1 януари 2021 г."]  # fmt: skip
    located, clauses = ops_for_act(split_instructions(lines), own=True, target_title="Закон за "
                                   "проба", target_genitive="Закона за проба")  # fmt: skip
    got = split_by_clauses(located, [c.op for c in clauses], "2018-10-16")
    dates = {path_slug(t): x.in_force[0] for x in got if x.in_force for t in x.op.targets}
    assert dates == {
        "chl-36a/al-5": "2021-01-01",
        "chl-39a": "2019-11-01",
        "chl-39a/al-1": "2019-11-01",
        "chl-39a/al-2": "2021-01-01",
        "chl-39a/al-3": "2019-11-01",
    }


def test_in_force_clause_on_a_point_about_articles_then_more_points() -> None:
    """ЗИД (ДВ бр. 66/2023), § 46: "6. параграф 13, § 14, т. 7 и 8, т. 10 относно чл. 182д,
    т. 11, 12, 13 …, които влизат в сила три дни след обнародването …; 8. параграф 14, т.
    2, т. 10 относно чл. 182а – 182г, т. 14 … 9 месеца след обнародването": т. 11 is a
    point of § 14, not of чл. 182д; the new chapter stands from its first article's day."""
    from murtvi.amend.instructions import ops_for_act, split_instructions
    from murtvi.export.build import split_by_clauses

    lines = ["ЗАКОН", "за държавния бюджет за 2023 г.", "Преходни и заключителни разпоредби",
             "§ 14. В Закона за проба (обн., ДВ, бр. 1 от 2000 г.) се правят следните "
             "изменения:",
             "1. Създава се глава втора „а“ с чл. 10а и 10б:", "„Глава втора „а“", "ПЛАЩАНИЯ",
             "Чл. 10а. Първи.", "Чл. 10б. Втори.“",
             "2. Член 11 се отменя.", "3. Член 12 се отменя.",
             "Заключителни разпоредби",
             "§ 46. Законът влиза в сила от 1 януари 2023 г., с изключение на:",
             "1. параграф 14, т. 1 относно чл. 10б, т. 2, които влизат в сила три дни след "
             "обнародването му в „Държавен вестник“;",
             "2. параграф 14, т. 1 относно чл. 10а и т. 3, които влизат в сила 9 месеца след "
             "обнародването му в „Държавен вестник“."]  # fmt: skip
    located, clauses = ops_for_act(split_instructions(lines), own=False, target_title="Закон "
                                   "за проба", target_genitive="Закона за проба")  # fmt: skip
    assert [path_slug(t) for c in clauses for t in c.op.targets] == [
        "par-14/t-1", "chl-10b", "par-14/t-2", "par-14/t-1", "chl-10a", "par-14/t-3"]  # fmt: skip
    got = split_by_clauses(located, [c.op for c in clauses], "2023-08-01")
    dates = {path_slug(t): x.in_force[0] for x in got if x.in_force for t in x.op.targets}
    assert dates == {
        "glava-2a": "2023-08-05",
        "chl-10a": "2024-05-02",
        "chl-10b": "2023-08-05",
    }


def test_a_paragraph_dated_before_its_new_article_comes_with_it() -> None:
    """ЗИД на ЗДДС (ДВ бр. 104/2020), § 43 creates раздел IIIа with чл. 157а and 157б (from
    1 юли 2021 г.); § 125, т. 2: "§ 43 относно чл. 157а, ал. 4 … от 1 април 2021 г.": a
    paragraph cannot stand before the article the op creates, so ал. 4 comes with it."""
    from murtvi.amend.instructions import ops_for_act, split_instructions
    from murtvi.export.build import split_by_clauses

    lines = ["ЗАКОН", "за изменение и допълнение на Закона за проба",
             "§ 43. В глава осемнадесета се създава раздел IIIа с чл. 157а и 157б:",
             "„Раздел IIIа", "Специален режим", "Чл. 157а. (1) Първа.", "(2) Втора.",
             "(3) Трета.", "(4) Четвърта.", "(5) Пета.", "Чл. 157б. Шести.“",
             "Заключителни разпоредби",
             "§ 125. Законът влиза в сила от 1 юли 2021 г., с изключение на:",
             "1. параграф 43 относно чл. 157а, ал. 4, които влизат в сила от 1 април "
             "2021 г."]  # fmt: skip
    located, clauses = ops_for_act(split_instructions(lines), own=True, target_title="Закон за "
                                   "проба", target_genitive="Закона за проба")  # fmt: skip
    got = split_by_clauses(located, [c.op for c in clauses], "2020-12-08")
    assert len(got) == 1 and got[0].in_force is not None
    assert got[0].in_force[0] == "2021-07-01"
    assert "(4) Четвърта." in got[0].op.payload


def test_heading_in_capitals_with_a_word_in_small_letters() -> None:
    """ДВ бр. 113/2007, § 33 (ЗДДФЛ): "В наименованието на глава девета думата „Размер“ се
    заменя с „Данъчни ставки“" in "РАЗМЕР НА ОКОНЧАТЕЛНИЯ ДАНЪК ПО ГЛАВА шеста": the words
    match in any case and go in as capitals."""
    st = _state("Глава първа", "РАЗМЕР НА ОКОНЧАТЕЛНИЯ ДАНЪК ПО ГЛАВА шеста", "Чл. 1. Текст.")
    _apply(st, "В наименованието на глава първа думата „Размер“ се заменя с „Данъчни ставки“.")
    assert st.nodes["glava-1"].heading == "ДАНЪЧНИ СТАВКИ НА ОКОНЧАТЕЛНИЯ ДАНЪК ПО ГЛАВА шеста"
