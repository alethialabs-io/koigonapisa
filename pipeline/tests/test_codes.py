# SPDX-FileCopyrightText: 2026 Alethia Labs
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
    ops, _ = classify_text("Приложение № 11 към чл. 71, ал. 5 се отменя.", _Ctx(), unit="§ 129")
    assert [(o.kind, o.targets) for o in ops] == [("unparsed", [])]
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
        (UNRESOLVED, "chl-26", "по чл. 26 от Закона за пътищата"),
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
    assert [g[0] for g in got] == [UNRESOLVED, UNRESOLVED]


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
    assert dates[("chl-5b",)] == dates[("chl-5v",)] == "2026-07-04"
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
