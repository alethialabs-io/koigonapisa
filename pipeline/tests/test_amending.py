# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import pytest

from murtvi.legal.paths import format_path
from murtvi.parse.amending import _Ctx, classify_act, classify_text, extract_in_force
from murtvi.parse.structure import parse_structure

from .conftest import acts_of


def labels(paths):
    return [format_path(p) for p in paths]


def one(text, **kw):
    ops, _ = classify_text(text, _Ctx(), unit="x", **kw)
    assert len(ops) == 1, ops
    return ops[0]


def test_zid_gpk_operations(zid_gpk):
    ops = {(o.unit, o.kind): o for o in classify_act(zid_gpk)}
    o = ops[("par-1", "insert")]
    assert labels(o.targets) == ["глава тридесет и трета „б“", "чл. 388с", "чл. 388ч"]
    assert o.payload and o.payload[0].startswith("„Глава тридесет и трета")
    assert labels(ops[("par-2", "insert")].targets) == ["чл. 391, ал. 6"]
    assert labels(ops[("par-3", "insert")].targets) == ["чл. 394а"]
    rw = ops[("par-4", "replace-words")]
    assert labels(rw.targets) == ["чл. 403, ал. 2"] and rw.old == "и"
    assert rw.new and rw.new.startswith("като поиска тя да се освободи")
    iw = ops[("par-4", "insert-words")]
    assert (iw.anchor, iw.new, iw.note) == ("и", "съответно", "след")
    assert labels(ops[("par-5/t-1", "insert")].targets) == ["§ 1, т. 5 от ДР", "§ 1, т. 6 от ДР"]
    aw = ops[("par-5/t-2", "append-words")]
    assert labels(aw.targets) == ["§ 1а от ДР"] and aw.new and aw.new.startswith("и на Директива")
    assert ops[("pzr/par-6", "provision")].act is None
    adv = ops[("pzr/par-7/t-1", "insert")]
    assert adv.act == "Закона за адвокатурата" and labels(adv.targets) == ["чл. 38, ал. 1, т. 4"]
    assert ops[("pzr/par-8", "insert")].act == "Закона за съдебната власт"
    rn = ops[("pzr/par-9/t-2/b-b", "renumber")]
    assert rn.act == "Кодекса на международното частно право"
    assert labels(rn.targets) == ["чл. 121, ал. 2", "чл. 121, ал. 3"]
    assert labels(rn.to) == ["чл. 121, ал. 3", "чл. 121, ал. 4"]
    assert not [o for o in ops.values() if o.kind == "unparsed"]


def test_zid_zads_in_force_and_zone_context():
    (a,) = acts_of("dv/material-246125.html")
    assert a.amending and a.amends == "Закона за акцизите и данъчните складове"
    ops = classify_act(a)
    assert [(o.kind, labels(o.targets)) for o in ops] == [
        ("insert", ["§ 6д от ПЗР"]),
        ("set-in-force", []),
    ]
    assert (ops[1].in_force, ops[1].in_force_rule) == ("2026-10-01", "date")


def test_in_force_of_base_act_with_exceptions(naredba_iems):
    ops = extract_in_force(naredba_iems)
    assert [(o.in_force_rule, labels(o.targets)) for o in ops] == [
        ("promulgation+3d", []),
        ("promulgation+12m", ["глава втора", "глава четвърта"]),
    ]


@pytest.mark.parametrize(
    ("text", "kind", "targets"),
    [
        ("Член 12 се изменя така:", "replace", ["чл. 12"]),
        ("Член 7 се изменя и допълва така:", "replace", ["чл. 7"]),
        ("В чл. 5 ал. 2 се изменя така:", "replace", ["чл. 5, ал. 2"]),
        ("Член 12 се отменя.", "repeal", ["чл. 12"]),
        ("Точки 3 и 4 се отменят.", "repeal", ["т. 3", "т. 4"]),
        ("В чл. 12 се създава нова ал. 3:", "insert", ["чл. 12, ал. 3"]),
        ("Създава се нова ал. 3:", "insert", ["ал. 3"]),
        ("Създава се чл. 12а:", "insert", ["чл. 12а"]),
        ("В чл. 7, ал. 1 думите „в 7-дневен срок“ се заличават.", "delete-words", ["чл. 7, ал. 1"]),
    ],
)
def test_idioms(text, kind, targets):
    o = one(text)
    assert o.kind == kind and labels(o.targets) == targets


def test_replace_words_with_nested_quotes_and_everywhere():
    o = one("Навсякъде в закона думите „Държавен вестник“ се заменят с „„Държавен вестник“ – "
            "официално издание“.")  # fmt: skip
    assert o.kind == "replace-words" and o.everywhere and o.targets == []
    assert o.old == "Държавен вестник" and o.new == "„Държавен вестник“ – официално издание"


def test_renumber_singular():
    o = one("Досегашната ал. 3 става ал. 4.")
    assert labels(o.targets) == ["ал. 3"] and labels(o.to) == ["ал. 4"]


@pytest.mark.parametrize(
    ("text", "date", "rule", "targets"),
    [
        ("Законът влиза в сила от 1 януари 2027 г.", "2027-01-01", "date", []),
        ("Параграф 3 влиза в сила от 1.07.2027 г.", "2027-07-01", "date", ["§ 3"]),
        (
            "Законът влиза в сила от деня на обнародването му в „Държавен вестник“.",
            None,
            "promulgation",
            [],
        ),
        ("Законът влиза в сила три дни след обнародването му.", None, "promulgation+3d", []),
    ],
)
def test_in_force(text, date, rule, targets):
    o = one(text)
    assert (o.kind, o.in_force, o.in_force_rule, labels(o.targets)) == (
        "set-in-force", date, rule, targets,
    )  # fmt: skip


def test_in_force_with_exception_clause():
    ops, _ = classify_text(
        "Законът влиза в сила от деня на обнародването му в „Държавен вестник“, с изключение "
        "на § 3 и 5, които влизат в сила от 1 юли 2027 г.", _Ctx(), unit="x",
    )  # fmt: skip
    assert [(o.in_force_rule, o.in_force, labels(o.targets)) for o in ops] == [
        ("promulgation", None, []),
        ("date", "2027-07-01", ["§ 3", "§ 5"]),
    ]


def test_unrecognized_main_body_is_flagged_not_dropped():
    assert one("Член 5 се чете по нов начин.").kind == "unparsed"
    assert one("Започнатите производства се довършват по досегашния ред.",
               in_supplementary=True).kind == "provision"  # fmt: skip


# Idioms below are quoted from the ЗИД на ДОПК, ДВ бр. 85/2026 (idMat 245886).


def test_punctuation_then_append_or_insert_words():
    o = one("В т. 1 накрая се поставя запетая и се добавя „както и дали титулярят на сметка е "
            "представил валидна декларация по чл. 142т“;")  # fmt: skip
    assert o.kind == "append-words" and labels(o.targets) == ["т. 1"]
    assert o.new and o.new.startswith("както и дали")
    o = one("В т. 1 след думата „консултантите“ се поставя запетая и се добавя „с изключение "
            "на освободените по чл. 143я, ал. 10, т. 3“.")  # fmt: skip
    assert (o.kind, o.anchor) == ("insert-words", "консултантите")


def test_delete_words_with_adjacent_punctuation():
    o = one("В чл. 142ч думите „предоставен на Европейската комисия съгласно чл. 142г, ал. 2, на "
            "всеки три години“ и запетаята пред тях се заличават.")  # fmt: skip
    assert o.kind == "delete-words" and labels(o.targets) == ["чл. 142ч"]


def test_replace_words_with_unbalanced_nested_quotes_and_sas():
    o = one("в т. 32, в изречение първо думите „освен когато тя е считана за съществуваща сметка "
            "по смисъла на т. 31, буква „б“ се заменят с „както и финансова сметка“;")  # fmt: skip
    # the dropped outer quote is restored before "се заменят" (parse.amending._close_nested)
    assert (o.kind, labels(o.targets)) == ("replace-words", ["т. 32"])
    assert (
        o.old == "освен когато тя е считана за съществуваща сметка по смисъла на т. 31, буква „б“"
    )
    assert o.new == "както и финансова сметка"
    o, _ = classify_text(
        "В т. 1 думите „чл. 149, ал. 1, т. 1, букви „б“ и „г“ се заменят с „чл. 4, параграф 2, "
        "букви „а“ и „б“ от Регламент (ЕС) № 168/2013“, а думите „чл. 149, ал. 1, т. 1, буква "
        "„л“ се заменят с „чл. 4, параграф 2, буква „е“ и приложение I от Регламент (ЕС) "
        "№ 168/2013“.",
        _Ctx(),
        unit="x",
    )[0]  # ДВ бр. 9/2017, § 12 (ЗДвП): the first of two ops
    assert o.new == "чл. 4, параграф 2, букви „а“ и „б“ от Регламент (ЕС) № 168/2013"
    o = one("в т. 52 думите „двете образувания“ се заменят със „за целите на глава шестнадесета“;")
    assert (o.kind, o.new) == ("replace-words", "за целите на глава шестнадесета")


def test_citations_inside_quotes_are_not_targets():
    ctx = _Ctx(path=())
    ops, _ = classify_text(
        "В чл. 143п, ал. 4 думите „т. 1 – 3“ се заменят с „т. 1 – 4“, а думите „ал. 2, т. 4“ "
        "се заменят с „ал. 2, т. 5“.", ctx, unit="x",
    )  # fmt: skip
    assert [labels(o.targets) for o in ops] == [["чл. 143п, ал. 4"], ["чл. 143п, ал. 4"]]


def test_stacked_suffix_context_is_a_path():
    # чл. 143п1 is чл. 143п¹: Segment.sup carries the superscript (schema and kernel)
    _, ctx = classify_text("В чл. 143п1 се правят следните изменения и допълнения:", _Ctx())
    ops, _ = classify_text("В ал. 2 след думите „X“ се добавя „Y“.", ctx, unit="x")
    assert labels(ops[0].targets) == ["чл. 143п1, ал. 2"]
    assert ops[0].targets[0][0].sup == 1 and ops[0].note == "след"


def test_text_to_the_end_is_deleted_after_the_words():
    # ДВ бр. 100/2010, § 2 (ЗИД на СК)
    o = one("В чл. 23, ал. 1 след думите „изцяло с лично имущество“ се поставя точка и текстът "
            "докрая се заличава.")  # fmt: skip
    assert (o.kind, o.anchor, o.new, o.note) == ("delete-words", "изцяло с лично имущество",
                                                 ".", "to end")  # fmt: skip
    assert labels(o.targets) == ["чл. 23, ал. 1"]
    # ДВ бр. 88/2023, § 34 (ЗИД на ЗОП): not a bare "се поставя запетая"
    o = one("В т. 2 след думата „кандидати“ се поставя точка и запетая и текстът до края се "
            "заличава;")  # fmt: skip
    assert (o.kind, o.anchor, o.new) == ("delete-words", "кандидати", ";")
    # ДВ бр. 43/2002, § 71 (ЗИД на ЗДвП): no mark is put
    o = one("В т. 1 след думите „Гражданска отговорност“ текстът до края се заличава;")
    assert (o.kind, o.anchor, o.new) == ("delete-words", "Гражданска отговорност", None)


def test_append_words_named_as_words():
    # ДВ бр. 106/2023, § 15, т. 3, б. „в“ (ЗИД на СК)
    ops, _ = classify_text("досегашното изречение второ става изречение четвърто, като в него "
                           "накрая се добавят думите „на осиновяващия с детето“.",
                           _Ctx(), unit="x")  # fmt: skip
    assert [(o.kind, o.new, o.sentence) for o in ops] == [
        ("append-words", "на осиновяващия с детето", "четвърто")
    ]


def test_points_of_a_list_inside_a_point() -> None:
    # ДВ бр. 99/2022, § 5 on ЗКПО ДР § 1: "1. В т. 29: а) в текста преди т. 1 думите … б)
    # точка 4 се изменя така": т. 1 and т. 4 of т. 29's own list, not § 1, т. 4
    from murtvi.legal.paths import parse_path

    _, sub = classify_text("В т. 29:", _Ctx(path=parse_path("§ 1 от ДР")))
    ops, _ = classify_text("точка 4 се изменя така:", sub, payload=["„4. основна промяна.“"])
    assert [format_path(t) for o in ops for t in o.targets] == ["§ 1, т. 29, т. 4 от ДР"]
    ops, _ = classify_text(
        "В т. 30 думите „а“ се заменят с „б“.", _Ctx(path=parse_path("§ 1 от ДР"))
    )
    assert [format_path(t) for o in ops for t in o.targets] == ["§ 1, т. 30 от ДР"]


def test_old_point_that_makes_room_for_a_new_one_is_in_its_paragraph():
    """ДВ бр. 110/2026, § 12 of the ЗИД на ЗДДФЛ: "2. В ал. 4 се създава нова т. 8: „…“
    3. Досегашната т. 8 става т. 9." The old т. 8 is the т. 8 of ал. 4."""
    a = parse_structure([
        "ЗАКОН", "за изменение и допълнение на Закона за пробата",
        "§ 1. В чл. 49 се правят следните изменения и допълнения:",
        "1. В ал. 3, т. 2 думите „22в“ се заменят с „22ж“.",
        "2. В ал. 4 се създава нова т. 8:", "„8. декларация;“.",
        "3. Досегашната т. 8 става т. 9.",
    ])[0]  # fmt: skip
    (rn,) = [o for o in classify_act(a) if o.kind == "renumber"]
    assert labels(rn.targets) == ["чл. 49, ал. 4, т. 8"]
    assert labels(rn.to) == ["чл. 49, ал. 4, т. 9"]


def test_abbreviation_deleted():
    """ "В чл. 23, т. 1 съкращението „ДЕЛК“ се заличава." (ДВ бр. 40/2012, § 20, ЗДДФЛ)"""
    o = one("В чл. 23, т. 1 съкращението „ДЕЛК“ се заличава.")
    assert (o.kind, o.old, labels(o.targets)) == ("delete-words", "ДЕЛК", ["чл. 23, т. 1"])


def test_conjunction_deleted_and_a_comma_put():
    """ "В ал. 7 след думите „информационната система по ал. 4“ съюзът „и“ се заличава и се
    поставя запетая" (ДВ бр. 64/2025, § 67, т. 10, ЗДвП): "… по ал. 4 и" becomes "… по ал. 4,"."""
    o = one("В ал. 7 след думите „информационната система по ал. 4“ съюзът „и“ се заличава и "
            "се поставя запетая.")  # fmt: skip
    assert (o.kind, o.old, o.new) == (
        "replace-words",
        "информационната система по ал. 4 и",
        "информационната система по ал. 4,",
    )


def test_a_decree_named_as_the_amended_act() -> None:
    """ЗМВР, ПЗР § 71: "В Указ № 904 от 1963 г. за борба с дребното хулиганство (обн., …) в
    чл. 1 ал. 5 се изменя така:" amends the decree, so its "чл. 1, ал. 5" is the decree's."""
    from murtvi.parse.amending import _CTX_ACT_RE

    m = _CTX_ACT_RE.match(
        "В Указ № 904 от 1963 г. за борба с дребното хулиганство (обн., ДВ, бр. 102 от 1963 "
        "г.; изм., бр. 36 от 1979 г.) в чл. 1 ал. 5 се изменя така:"
    )
    assert m is not None and m["act"].startswith("Указ № 904")


def test_a_list_of_sentences_deleted() -> None:
    # ДВ бр. 85/2023, § 87 (КЗ): the later sentences first, so the earlier keep their numbers
    ops, _ = classify_text("В ал. 1 изречения второ, трето и четвърто се заличават;", _Ctx())
    assert [(o.kind, o.sentence) for o in ops] == [
        ("delete-words", "четвърто"), ("delete-words", "трето"), ("delete-words", "второ")
    ]  # fmt: skip


def _words_ops(text, ctx=None):
    ops, out = classify_text(text, ctx or _Ctx(), unit="x")
    return [(o.kind, o.old, o.new) for o in ops], out


def test_word_changes_the_held_back_acts_wrote():
    # ДВ бр. 15/2022, § 14 (ЗК): one “ closes an inner and the outer quote in every item
    got, _ = _words_ops(
        "Навсякъде в закона думите „председателя на Държавна агенция „Електронно управление“ "
        "и „Държавна агенция „Електронно управление“ се заменят съответно с „министъра на "
        "електронното управление“ и „Министерството на електронното управление“, а думите "
        "„председателят на Държавна агенция „Електронно управление“ се заменят с „министърът "
        "на електронното управление“."
    )
    assert sorted(got) == sorted([
        ("replace-words", "председателя на Държавна агенция „Електронно управление“",
         "министъра на електронното управление"),
        ("replace-words", "Държавна агенция „Електронно управление“",
         "Министерството на електронното управление"),
        ("replace-words", "председателят на Държавна агенция „Електронно управление“",
         "министърът на електронното управление"),
    ])  # fmt: skip
    # ДВ бр. 17/2026, § 39 (ЗК): the "с" left out
    o = one("В ал. 4, думите „чл. 15, ал. 6“ се заменят „чл. 15, ал. 7“.")
    assert (o.kind, o.old, o.new) == ("replace-words", "чл. 15, ал. 6", "чл. 15, ал. 7")
    # ДВ бр. 104/2026, § 23 (ЗПФИ): the "с" set inside the quote
    o = one("В ал. 16 думите „ал. 2, т. 9“ се заменят „с ал. 2, т. 9 и 10“.")
    assert (o.old, o.new) == ("ал. 2, т. 9", "ал. 2, т. 9 и 10")
    # ДВ бр. 54/2010, § 28 (ЗДвП): a balanced inner quote is not the shared-quote form
    got, _ = _words_ops("В чл. 117, ал. 1 думите „чл. 171, т. 5, буква „а““ се заменят с „чл. "
                        "171, т. 5, буква „а“ и т. 6“ и след думата „компетентност“ се добавя "
                        "„или от оправомощени лица“.")  # fmt: skip
    assert got == [("replace-words", "чл. 171, т. 5, буква „а“", "чл. 171, т. 5, буква „а“ и т. 6"),
                   ("insert-words", None, "или от оправомощени лица")]  # fmt: skip
    # ДВ бр. 31/2018, § 2 (ЗУЗСО): a zone's index; a word and an index in one list
    assert one("В т. 1 индексът „(Ж)“ се заличава;").old == "(Ж)"
    got, _ = _words_ops("В т. 5 думата „самостоятелни“ и индексът „(З)“ се заличават;")
    assert got == [("delete-words", "самостоятелни", None), ("delete-words", "(З)", None)]
    # ДВ бр. 80/2011 (ЗЗБ): a number added at the end
    o = one("В чл. 30, ал. 2 накрая се добавя числото „112“.")
    assert (o.kind, o.new) == ("append-words", "112")


def test_a_words_lead_in_and_its_points():
    """ДВ бр. 80/2009, § 71 (ЗП): "Навсякъде в закона думите:" and points that begin with
    the quoted words."""
    got, ctx = _words_ops("Навсякъде в закона думите:")
    assert got == [] and ctx.words == "Навсякъде в закона думите"
    ops, _ = classify_text(
        "„министърът на земеделието и продоволствието“ и „министъра на земеделието и "
        "продоволствието“ се заменят съответно с „министърът на земеделието и храните“ и "
        "„министъра на земеделието и храните“.", ctx, unit="x")  # fmt: skip
    assert [(o.old, o.new, o.everywhere) for o in ops] == [
        ("министърът на земеделието и продоволствието", "министърът на земеделието и храните",
         True),
        ("министъра на земеделието и продоволствието", "министъра на земеделието и храните",
         True),
    ]  # fmt: skip


def test_plain_old_words_and_new_ones_that_share_their_closing_quote():
    """ДВ бр. 98/2018, § 66 (ЗВНАУА): the new words end in „Агенция „Митници“ with one “."""
    got, _ = _words_ops(
        "Навсякъде в закона думите „началника на компетентната митница“, „началникът на "
        "компетентната митница“ и „началниците на компетентните митници“ се заменят съответно "
        "с „директора на Агенция „Митници“, „директорът на Агенция „Митници“ и „директора на "
        "Агенция „Митници“."
    )
    assert got == [
        ("replace-words", "началника на компетентната митница", "директора на Агенция „Митници“"),
        ("replace-words", "началникът на компетентната митница", "директорът на Агенция „Митници“"),
        ("replace-words", "началниците на компетентните митници",
         "директора на Агенция „Митници“"),
    ]  # fmt: skip


def test_otpada_repeals_or_deletes():
    """ДВ бр. 67/2023, §§ 2 and 5 (ЗКПОМОДРДПУ): "– отпада" for "се отменя" / "се заличават"."""
    o = one("В Преходни и заключителни разпоредби Параграф 2, ал. 2 – отпада.")
    assert (o.kind, labels(o.targets)) == ("repeal", ["§ 2, ал. 2 от ПЗР"])
    o = one(
        "В Параграф 3 от Преходните и заключителни разпоредби думите „с изключение на“ – отпадат."
    )
    assert (o.kind, o.old) == ("delete-words", "с изключение на")


def test_renumber_then_an_instruction_on_the_whole_article() -> None:
    # „Досегашният текст става ал. 1 и в него втората скоба се премества …“ (ДВ бр. 20/2014,
    # ППЗИНЗПС): the instruction after the renumbering names only the article; no crash
    from murtvi.model import Segment

    ops, _ = classify_text(
        "Досегашният текст става ал. 1 и в него втората скоба се премества след думите "
        "„лишаване от свобода“.",
        _Ctx(path=(Segment(t="art", n=9),)),
        unit="x",
    )
    assert ops[0].kind == "renumber"
    assert labels(ops[1].targets) == ["чл. 9"]
