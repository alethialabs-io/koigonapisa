# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Подбукви ("аа)", "бб)") as units under their буква (#116), each rule with the ДВ
wording that called for it."""

from __future__ import annotations

from murtvi.amend.engine import ActState, Change, apply_group
from murtvi.certify.lean import lean_seg, seg_key
from murtvi.export.build import consolidate_sources
from murtvi.legal.paths import (
    format_path,
    parse_citation,
    parse_path,
    parse_slug,
    path_slug,
)
from murtvi.model import DvIssue, Segment
from murtvi.parse.amending import _Ctx, classify_text
from murtvi.parse.structure import parse_structure
from murtvi.refs.extract import extract_refs
from murtvi.refs.registry import load_registry
from murtvi.timeline import Source

TITLE = "Закон за данък върху добавената стойност"
ZID = "Закон за изменение и допълнение на Закона за данък върху добавената стойност"

#: ЗДДС (ДВ бр. 63/2006), Допълнителна разпоредба, § 1, т. 1 – 3
ZDDS_DR = [
    "ЗАКОН",
    "за данък върху добавената стойност",
    "Чл. 1. Този закон урежда облагането с данък върху добавената стойност.",
    "ДОПЪЛНИТЕЛНА РАЗПОРЕДБА",
    "§ 1. За целите на този закон:",
    "1. „Територия на страната“ е географската територия на Република България, "
    "континенталният шелф и изключителната икономическа зона.",
    "2. „Територия на държава членка“ е територията на всяка държава членка, на която се "
    "прилага Договорът за създаване на Европейската икономическа общност, посочена за всяка "
    "държава членка в чл. 227 от този договор, като:",
    "а) в тази територия не се включват:",
    "аа) за Федерална република Германия: Остров Хелиголанд и територията на Бюсинген;",
    "бб) за Кралство Испания: Цеута, Мелила и Канарските острови;",
    "вв) за Република Италия: Ливиньо, Кампионе диталия и италианските води на езеро Лугано;",
    "гг) за Република Франция: Задморски департаменти;",
    "дд) за Република Гърция: планината Атон;",
    "ее) за Република Финландия: Оландските острови;",
    "б) доставките, възникващи във или предназначени за:",
    "аа) Княжество Монако - за целите на този закон ще бъдат третирани като доставки, "
    "възникващи във или предназначени за Френската република;",
    "бб) о-в Ман - за целите на този закон ще бъдат третирани като доставки, възникващи във "
    "или предназначени за Обединеното кралство Великобритания и Северна Ирландия.",
    "3. „Общността“ и „територия на Общността“ е територията на държавите членки.",
]


def src(sid: str, number: int, date: str, title: str = TITLE) -> Source:
    return Source(id=sid, title=title, short="ЗДДС", dv=DvIssue(year=int(date[:4]),
                  number=number, date=date), url="u", sha256="", id_mat=0)  # fmt: skip


def zid(*lines: str) -> list[str]:
    return ["ЗАКОН", "за изменение и допълнение на Закона за данък върху добавената стойност",
            *lines, "Законът е приет от 40-ото Народно събрание."]  # fmt: skip


def test_subletters_are_units_under_their_letter() -> None:
    act = parse_structure(ZDDS_DR)[0]
    a = act.unit("dr/par-1/t-2/b-a")
    assert a.text == "в тази територия не се включват:"  # the буква keeps its lead-in
    kids = [u for u in act.units if u.parent == a.slug]
    assert [u.slug for u in kids] == [f"dr/par-1/t-2/b-a/b-{x}" for x in
                                      ("aa", "bb", "vv", "gg", "dd", "ee")]  # fmt: skip
    gg = act.unit("dr/par-1/t-2/b-a/b-gg")
    assert gg.text == "за Република Франция: Задморски департаменти;"
    assert gg.label == "§ 1, т. 2, б. „а“, б. „гг“ от ДР"
    assert gg.path[-1] == Segment(t="letter", n=4, s=4)
    # the next буква closes the подбукви of the one before
    assert act.unit("dr/par-1/t-2/b-b").parent == "dr/par-1/t-2"
    assert act.unit("dr/par-1/t-2/b-b/b-bb").text.startswith("о-в Ман")
    assert act.unit("dr/par-1/t-3").parent == "dr/par-1"


def test_subletter_slug_label_and_citation_round_trip() -> None:
    p = parse_slug("dr/par-1/t-2/b-a/b-gg")
    assert path_slug(p) == "dr/par-1/t-2/b-a/b-gg"
    assert parse_path(format_path(p)) == p
    assert parse_slug("b-zhzh") == (Segment(t="letter", n=7, s=7),)  # „жж“
    assert parse_slug("b-shsh") == (Segment(t="letter", n=25, s=25),)  # „шш“
    assert parse_slug("b-zh") == (Segment(t="letter", n=7),)


def test_citations_of_subletters() -> None:
    def cite(text: str) -> list[str]:
        cm = parse_citation(text)
        assert cm is not None
        return [path_slug(p) for t in cm.targets for p in t.expand()]

    # ДОПК чл. 143я, ал. 5: "по ал. 4, т. 1 – 6 и т. 7, буква „б“, подбуква „аа“, букви „в“
    # и „г“": the букви after the подбуква are of т. 7 again
    assert cite("ал. 4, т. 1 – 6 и т. 7, буква „б“, подбуква „аа“, букви „в“ и „г“") == [
        *[f"al-4/t-{k}" for k in range(1, 7)],
        "al-4/t-7/b-b/b-aa", "al-4/t-7/b-v", "al-4/t-7/b-g",
    ]  # fmt: skip
    # ДОПК чл. 142н, ал. 3, т. 1, б. „г“: "по буква „в“, подбуква „бб“"
    assert cite("буква „в“, подбуква „бб“, предоставящата") == ["b-v/b-bb"]
    # ЗДДФЛ § 1, т. 49, б. „г“ ДР: "по букви „аа“, „бб“ и „вв“"
    assert cite("букви „аа“, „бб“ и „вв“") == ["b-aa", "b-bb", "b-vv"]
    # ДОПК чл. 142в, ал. 4: "съгласно чл. 1, ал. 1, буква „гг“ на FATCA споразумението" is a
    # letter of the agreement (its list runs past „я“), never a подбуква: no буква before it
    assert cite("чл. 1, ал. 1, буква „гг“ на FATCA споразумението") == ["chl-1/al-1"]


def test_subletter_ops_of_zdds_are_applied() -> None:
    """ЗДДС, § 1, т. 2 ДР, as НАП's consolidated text has it (#107): подбукви created (ДВ
    бр. 108/2007, § 30), replaced (бр. 105/2014, § 27) and repealed (бр. 107/2020, § 4)."""
    z2007 = zid(
        "§ 30. В § 1 от допълнителната разпоредба се правят следните изменения и допълнения:",
        "1. В т. 2:",
        "а) в текста преди буква „а“ думата „икономическа“ се заличава и думите „чл. 227“ се "
        "заменят с „чл. 299“;",
        "б) в буква „а“ се създава подбуква „жж“:",
        "„жж) за Обединеното кралство Великобритания и Северна Ирландия: Англо-нормандски "
        "острови;“;",
        "в) в буква „б“ се създава подбуква „вв“:",
        "„вв) Суверенните бази на Обединеното кралство Великобритания и Северна Ирландия в "
        "Акротири и Декелия - за целите на този закон ще бъдат третирани като доставки, "
        "възникващи в или предназначени за Кипър.“",
    )
    z2014 = zid(
        "§ 27. В допълнителните разпоредби се правят следните изменения и допълнения:",
        "1. В § 1:",
        "а) в т. 2, буква „а“ подбуква „гг“ се изменя така:",
        "„гг) за Република Франция: френските територии, посочени в член 349 и член 355, "
        "параграф 1 от Договора за функционирането на Европейския съюз;“",
    )
    z2020 = zid(
        "§ 4. В допълнителните разпоредби се правят следните изменения и допълнения:",
        "1. В § 1, т. 2 в буква „а“ подбуква „жж“ и в буква „б“ подбуква „бб“ се отменят.",
    )
    c = consolidate_sources(
        slug="zdds", short="ЗДДС", title=TITLE, kind="zakon",
        base=(src("zdds", 63, "2006-08-04"), ZDDS_DR),
        amendments=[(src("zid-zdds-2007-108", 108, "2007-12-19", ZID), z2007),
                    (src("zid-zdds-2014-105", 105, "2014-12-19", ZID), z2014),
                    (src("zid-zdds-2020-107", 107, "2020-12-18", ZID), z2020)],
    )  # fmt: skip
    assert c.failed == []

    def last(slug: str) -> tuple[str, str]:
        v = c.history.versions[slug][-1]
        return v.node.status, v.node.text

    a = "dr/par-1/t-2/b-a"
    assert last(f"{a}/b-zhzh") == ("repealed", "за Обединеното кралство Великобритания и "
                                   "Северна Ирландия: Англо-нормандски острови;")  # fmt: skip
    assert last(f"{a}/b-gg") == ("live", "за Република Франция: френските територии, посочени "
                                 "в член 349 и член 355, параграф 1 от Договора за "
                                 "функционирането на Европейския съюз;")  # fmt: skip
    assert last("dr/par-1/t-2/b-b/b-vv")[1].startswith("Суверенните бази")
    assert last("dr/par-1/t-2/b-b/b-bb")[0] == "repealed"
    # the буква itself is untouched: no op left it partial
    for slug in (a, "dr/par-1/t-2/b-b"):
        node = c.history.versions[slug][-1].node
        assert node.consolidation == "verbatim" and node.status == "live"


def _state(*lines: str) -> ActState:
    return ActState.from_parsed(parse_structure(["ЗАКОН", "за проба", *lines])[0], "base")


def _apply(st: ActState, text: str, ctx: str, payload: list[str] | None = None) -> None:
    ops, _ = classify_text(text, _Ctx(path=parse_slug(ctx)), unit="§ 1", payload=payload or [])
    assert ops, text
    change = Change("amended", "zid", (Segment(t="sec", n=1),), "§ 1")
    for step in apply_group(st, [(o, change) for o in ops]):
        assert step.ok, (text, step.reason)


def test_text_before_a_subletter_is_the_letters_lead_in() -> None:
    # ДВ бр. 110/2026, § 94, т. 1, б. „в“ (ЗДДС § 1, т. 17, б. „а“ ДР): "в т. 17, буква „а“
    # текстът преди подбуква „аа“ се изменя така: „а) плавателни съдове …:“"
    st = _state(
        "ДОПЪЛНИТЕЛНИ РАЗПОРЕДБИ",
        "§ 1. По смисъла на този закон:",
        "17. „Нови превозни средства“ са:",
        "а) плавателни съдове с дължина над 7,5 м (с изключение на тези, предназначени за "
        "превоз на пътници или товари), за които е налице едно от следните условия:",
        "аа) към датата на възникване на данъчното събитие за доставката им не са изминали "
        "повече от три месеца считано от датата на първата им регистрация, или",
        "бб) към датата на възникване на данъчното събитие за доставката им не са плавали "
        "повече от 100 часа;",
    )
    _apply(st, "В т. 17, буква „а“ текстът преди подбуква „аа“ се изменя така: „а) плавателни "
           "съдове с дължина над 7,5 метра (с изключение на плавателните съдове, предназначени "
           "за плаване в открито море), за които е налице едно от следните условия:“;",
           "dr/par-1")  # fmt: skip
    a = "dr/par-1/t-17/b-a"
    assert st.nodes[a].text == ("плавателни съдове с дължина над 7,5 метра (с изключение на "
                                "плавателните съдове, предназначени за плаване в открито "
                                "море), за които е налице едно от следните условия:")  # fmt: skip
    assert st.nodes[f"{a}/b-aa"].text.startswith("към датата на възникване")
    assert st.nodes[f"{a}/b-bb"].status == "live"


def test_replaced_subletter_takes_later_words_ops() -> None:
    # ЗКПО чл. 51, ал. 1, т. 1, б. „г“: "бб) петстотин лева;" (ДВ бр. 105/2006); "В т. 1,
    # буква „г“ подбуква „бб“ се изменя така: „бб) седемстотин лева;“." (бр. 110/2007, § 17);
    # "В чл. 51, ал. 1, т. 1, буква „г“, подбуква „бб“ думите „седемстотин лева“ се заменят с
    # „хиляда евро“." (бр. 110/2026, § 2)
    st = _state(
        "Чл. 51. (1) Нематериален актив е актив, който отговаря на следните условия:",
        "1. придобити нефинансови ресурси, които:",
        "г) са със стойност, равна или превишаваща по-ниската стойност от:",
        "аа) стойностния праг на същественост за дълготрайния нематериален актив, определен в "
        "счетоводната политика на данъчно задълженото лице;",
        "бб) петстотин лева;",
    )
    _apply(st, "В т. 1, буква „г“ подбуква „бб“ се изменя така:", "chl-51/al-1",
           ["„бб) седемстотин лева;“."])  # fmt: skip
    _apply(st, "В чл. 51, ал. 1, т. 1, буква „г“, подбуква „бб“ думите „седемстотин лева“ се "
           "заменят с „хиляда евро“.", "")  # fmt: skip
    assert st.nodes["chl-51/al-1/t-1/b-g/b-bb"].text == "хиляда евро;"
    assert st.nodes["chl-51/al-1/t-1/b-g/b-aa"].text.startswith("стойностния праг")


def test_new_subletter_keeps_its_own_third_level_list() -> None:
    # ДВ бр. 85/2026, § 24, т. 2, б. „л“ (ДОПК § 1а, т. 39 ДР): "аа) в буква „д“ се създава
    # подбуква „дд“: „дд) учредяване или увеличаване на капитала …: ааа) …; ддд) …“"
    st = _state(
        "ДОПЪЛНИТЕЛНИ РАЗПОРЕДБИ",
        "§ 1а. По смисъла на глава шестнадесета, раздел IIIа:",
        "39. „Изключена сметка“ е:",
        "д) сметка, открита във връзка с едно от следните:",
        "аа) съдебно разпореждане или решение;",
        "бб) продажба, замяна или наем на движимо или недвижимо имущество;",
        "вв) задължение на финансова институция;",
        "гг) задължение на финансова институция единствено да улесни плащането на данъци на "
        "по-късен етап;",
    )
    _apply(st, "В буква „д“ се създава подбуква „дд“:", "dr/par-1a/t-39", [
        "„дд) учредяване или увеличаване на капитала на дружество, при условие че сметката "
        "отговаря на следните изисквания:",
        "ааа) сметката се използва изключително за внасяне на капитал;",
        "ддд) сметката е била открита преди по-малко от 12 месеца;“",
    ])  # fmt: skip
    dd = st.nodes["dr/par-1a/t-39/b-d/b-dd"]
    assert dd.text.startswith("учредяване или увеличаване")
    assert dd.text.endswith("ддд) сметката е била открита преди по-малко от 12 месеца;")
    assert dd.parent == "dr/par-1a/t-39/b-d"


def test_references_to_sibling_subletters() -> None:
    """ДОПК, § 1, т. 3, б. „н“ ДР: "… лице, отговарящо на условията по букви „аа“ и „бб“"
    names the подбукви of the буква it stands in."""
    reg = load_registry()
    src_path = parse_slug("dr/par-1/t-3/b-n/b-bb")
    refs = extract_refs("върху което контрол упражнява лице, отговарящо на условията по букви "
                        "„аа“ и „бб“.", act="dopk", src=src_path, registry=reg)  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in refs] == [
        ("dopk", "dr/par-1/t-3/b-n/b-aa"), ("dopk", "dr/par-1/t-3/b-n/b-bb")]  # fmt: skip
    # ДОПК чл. 142н, ал. 3, т. 1, б. „г“: "по буква „в“, подбуква „бб“"
    refs = extract_refs("когато не получи декларацията по буква „в“, подбуква „бб“, "
                        "предоставящата информация финансова институция", act="dopk",
                        src=parse_slug("chl-142n/al-3/t-1/b-g"), registry=reg)  # fmt: skip
    assert [path_slug(r.path) for r in refs] == ["chl-142n/al-3/t-1/b-v/b-bb"]
    # outside a буква, a bare double letter names nothing we can place
    assert extract_refs("по букви „аа“ и „бб“", act="dopk", src=parse_slug("chl-1/al-1"),
                        registry=reg) == []  # fmt: skip


def test_lean_writes_a_subletter_with_both_letters() -> None:
    assert lean_seg(seg_key(Segment(t="letter", n=2, s=2))) == ".letter 2 2"
    assert lean_seg(seg_key(Segment(t="letter", n=3))) == ".letter 3"
