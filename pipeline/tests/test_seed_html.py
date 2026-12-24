# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Seeds in the APIS HTML layout the Ministry of Justice serves (НК, #15; ЗНА, #11)."""

from __future__ import annotations

import pytest

from murtvi.amend.engine import ActState
from murtvi.export.build import seed_state
from murtvi.parse.seed import apis_html_text, read_note, read_seed
from murtvi.parse.structure import parse_structure
from murtvi.timeline import Source

# shortened from mjs.bg/home/normdoc/1589654529 (НК)
HTML = """<html><head><script>function show(id){}</script></head>
<body id="LatestEditionRepealed">
<div id="DocumentTitle" class="TitleDocument"><p class="Title">НАКАЗАТЕЛЕН КОДЕКС<br></p></div>
<div class="PreHistory" id="preHistory">В сила от 01.05.1968 г.</div>
<div class="HistoryOfDocument" id="historyOfDocument"><p class="Title"><span class="HistoryItem">\
Обн. ДВ. бр.<span class="HistoryReference">26</span> от 2 Април 1968г.</span>, <span \
class="HistoryItem">изм. ДВ. бр.<span class="HistoryReference">55</span> от 16 Юни 2026г.</span>\
</p></div>
<div class="Heading"><p class="Title">ОБЩА ЧАСТ<br></p></div>
<div class="Heading"><p class="Title">Глава първа.<br>ЗАДАЧА И ПРЕДЕЛИ<br></p></div>
<div id="buttons_1"><br><div class="picHasEditions" title="Редакции на елемента"></div></div>
<div class="Article"><div>Чл. 1. (1) (Изм. - ДВ, бр. 1 от 1991 г.) Първа.</div>
<div>(2) Втора.</div><br></div>
<div class="Article"><div>Чл. 2. (Зал. – ДВ, бр. 28 от 1982 г., в сила от 01.07.1982 г.)</div></div>
<div class="Article"><div>Чл. 3. (Нов - ДВ, бр. 51 от 2000 г., обявен за противоконституционен с \
РКС № 14 от 2000 г. - ДВ, бр. 98 от 2000 г.) (1) Длъжностно лице.</div><div>(2) Втора.</div></div>
<div class="Heading"><p class="Title">ОСОБЕНА ЧАСТ<br></p></div>
<div class="Heading"><p class="Title">Глава първа.<br>ПРЕСТЪПЛЕНИЯ ПРОТИВ РЕПУБЛИКАТА<br></p></div>
<div class="Article"><div>Чл. 278б<SUP>1</SUP>. (Нов - ДВ, бр. 1 от 2019 г.) Текст.</div></div>
</body></html>"""


def test_apis_html_export_to_lines() -> None:
    lines = apis_html_text(HTML.encode()).splitlines()
    assert lines[:3] == [
        "НАКАЗАТЕЛЕН КОДЕКС",
        "В сила от 01.05.1968 г.",
        "Обн. ДВ. бр.26 от 2 Април 1968г., изм. ДВ. бр.55 от 16 Юни 2026г.",
    ]
    assert "Глава първа. ЗАДАЧА И ПРЕДЕЛИ" in lines
    assert "(2) Втора." in lines
    assert not any("Редакции" in x for x in lines)
    assert "Чл. 278б¹. (Нов - ДВ, бр. 1 от 2019 г.) Текст." in lines


def test_the_parts_of_nk_number_their_own_chapters() -> None:
    doc = read_seed(apis_html_text(HTML.encode()), type_word="КОДЕКС")
    assert [d.number for d in doc.history] == [26, 55]
    act = parse_structure(doc.lines)[0]
    heads = [u.slug for u in act.units if u.is_heading]
    assert heads == ["chast-1", "chast-1/glava-1", "chast-2", "chast-2/glava-1"]


def test_struck_and_voided_units_in_a_seed() -> None:
    # "Зал." (заличен) strikes a unit as "Отм." does
    assert read_note("Зал. – ДВ, бр. 28 от 1982 г., в сила от 01.07.1982 г.").repealed
    # a ruling on the whole unit, not re-enacted after it
    whole = read_note(
        "Нова - ДВ, бр. 95 от 2016 г., обявена за противоконституционна с РКС № 7 от 2025 г. "
        "- ДВ, бр. 50 от 2025 г."
    )
    assert whole.voided and whole.issue == (2025, 50)
    # on words of it
    assert not read_note(
        'Обявена за противоконституционна в частта "независимо чия собственост е" с РКС № 12 '
        "от 2021 г. - ДВ, бр. 84 от 2021 г."
    ).voided
    # on a change of it ("доп. … е обявено"), and one re-enacted after the ruling
    assert not read_note(
        "Изм. - ДВ, бр. 10 от 1993 г., доп. - ДВ, бр. 50 от 1995 г., доп. от ДВ, бр. 50 от "
        "1995 г. е обявено за противоконституционно с РКС № 19 от 1995 г. - ДВ, бр. 97 от 1995 г."
    ).voided
    assert not read_note(
        "Нова - ДВ, бр. 67 от 2023 г., обявена за противоконституционна с РКС № 8 от 2025 г. - "
        "ДВ, бр. 60 от 2025 г., нова - ДВ, бр. 32 от 2026 г."
    ).voided
    # the notes leave the text
    doc = read_seed(apis_html_text(HTML.encode()), type_word="КОДЕКС")
    assert not doc.leftovers
    act = parse_structure(doc.lines)[0]
    src = Source(id="seed-nk", title="seed", short="seed", dv=doc.last, url="u", sha256="",
                 id_mat=0, seed=True)  # fmt: skip
    st: ActState = seed_state(act, doc, src)
    assert st.nodes["chl-2"].status == "repealed"
    # "обявен" (masculine): the whole article, though the note sits on the line of its ал. 1
    assert st.nodes["chl-3"].status == "voided"
    assert st.nodes["chl-3/al-2"].status == "voided"
    assert st.nodes["chl-1"].status == "live"


def test_a_cited_unit_under_a_seed_repealed_ancestor_is_repealed_with_it() -> None:
    # #113: ЗАНН ДР § 2 cites „чл. 271, ал. 1 … от действуващия Наказателен кодекс“; the
    # seed prints „Чл. 271. (Отм. – ДВ, бр. 99 от 1989 г.)“ without its алинеи
    from murtvi.certify import lean
    from murtvi.export.build import (
        Recipe,
        complete_seeded,
        consolidate_sources,
        finish_act,
        prepare_act,
    )  # fmt: skip
    from murtvi.refs.registry import load_registry
    from murtvi.timeline import Source as Src

    registry = load_registry()
    doc = read_seed(apis_html_text(HTML.encode()), type_word="КОДЕКС")
    sha = "0" * 64
    seed_src = Src(id="seed-nk", title="seed", short="seed МП", dv=doc.last, url="u",
                   sha256=sha, id_mat=0, seed=True)  # fmt: skip
    nk = consolidate_sources(
        slug="nk", short="НК", title="Наказателен кодекс", kind="kodeks",
        base=(seed_src, doc.lines), amendments=[], seed=doc,
        recipe=Recipe("nk", {}, [], seed={"inForce": "2026-06-20"}),
    )  # fmt: skip
    from murtvi.model import DvIssue

    zpp_src = Src(id="zpp", title="Закон за примерните препратки", short="ЗПП",
                  dv=DvIssue(year=2019, number=12, date="2019-02-08"), url="u", sha256=sha,
                  id_mat=0)  # fmt: skip
    zpp = consolidate_sources(
        slug="zpp", short="ЗПП", title="Закон за примерните препратки", kind="zakon",
        base=(zpp_src, ["ЗАКОН", "за примерните препратки",
                        "Чл. 1. Прилага се чл. 2, ал. 1 от Наказателния кодекс.",
                        "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
                        "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен "
                        "вестник“."]),
        amendments=[],
    )  # fmt: skip
    p_nk, p_zpp = prepare_act(nk, registry, "2026-12-14"), prepare_act(zpp, registry, "2026-12-14")
    assert "chl-2/al-1" not in {u.slug for u in p_nk.units}
    complete_seeded([p_nk, p_zpp])
    added = next(u for u in p_nk.units if u.slug == "chl-2/al-1")
    assert [v.status for v in added.versions] == ["repealed"]
    corpus = lean.build_corpus([p_nk.act(), p_zpp.act()])
    targets = {"nk": (nk, p_nk.units), "zpp": (zpp, p_zpp.units)}
    act = finish_act(p_zpp, "2026-12-14", corpus=corpus, targets=targets)
    assert [(f.tgt.slug, f.kind) for f in act.findings] == [("chl-2/al-1", "repealed")]


def test_the_national_assemblys_constitution_text() -> None:
    import json

    from murtvi.parse.seed import parliament_nav_text, read_seed
    from murtvi.parse.structure import parse_structure

    # parliament.bg GET /api/v1/nav/bg/const (#10), abridged
    body = (
        "<p>(Обн., ДВ, бр. 56 от 13.07.1991 г., в сила от 13.07.1991 г., изм. и доп., бр. 106"
        " от 22.12.2023 г., бр.66 от 06.08.2024 г. - Решение № 13 на Конституционния съд от"
        " 2024 г.)</p><p>Ние, народните представители …, приемаме тази</p>"
        '<p style="text-align:center"><strong>КОНСТИТУЦИЯ</strong></p>'
        '<p style="text-align:center"><strong>Глава първа<br />ОСНОВНИ НАЧАЛА</strong></p>'
        "<p><strong>Чл. 1. </strong>(1) България е република с парламентарно управление.<br />"
        "(2) Цялата държавна власт произтича от народа.</p>"
        "<p><strong>Чл. 2. </strong>(1) Първа.<br />(2) (Нова – ДВ, бр. 106 от 2023 г.; обявена"
        " за противоконституционна с РКС № 13 от 2024 г. - ДВ, бр. 66 от 2024 г.)<br />"
        "------</p><p>ЗАКОН ЗА ИЗМЕНЕНИЕ И ДОПЪЛНЕНИЕ НА КОНСТИТУЦИЯТА НА РЕПУБЛИКА БЪЛГАРИЯ</p>"
        "<p>(ДВ, бр. 106 от 2023 г.)</p><p>§ 22. Чужд текст.</p>"
    )
    raw = json.dumps({"C_ArL_title": "Конституция на Република България", "C_ArL_body": body})
    text = parliament_nav_text(raw.encode())
    lines = text.splitlines()
    assert lines[1] == "на Република България"
    assert "Глава първа. ОСНОВНИ НАЧАЛА" in lines
    assert lines[-1].startswith("(2) (Нова") and "§ 22" not in text and "------" not in text
    doc = read_seed(text, type_word="КОНСТИТУЦИЯ")
    assert (doc.last.number, doc.last.year) == (66, 2024)
    [act] = parse_structure(doc.lines)
    assert act.kind == "konstitutsiya"
    assert [u.slug for u in act.units if u.slug.startswith("chl")] == [
        "chl-1", "chl-1/al-1", "chl-1/al-2", "chl-2", "chl-2/al-1", "chl-2/al-2"
    ]  # fmt: skip


def test_kt_notes_on_paragraphs_points_and_sections() -> None:
    # КТ (mjs.bg/home/normdoc/1594373121)
    from murtvi.parse.seed import strip_notes

    for line, want in [
        (
            "(3) (Ал. 1 отменена, предишна ал. 2 – изм., ДВ, бр. 100 от 1992 г.) Работникът",
            "(3) Работникът",
        ),
        ("4. (т. 4 зал., предишна т. 5 – изм., ДВ, бр. 100 от 1992 г.) за работа", "4. за работа"),
        ("(Ал. 2 – отм. – ДВ, бр. 100 от 1992 г.)", ""),
        ("(Раздел ІІ „Основни права и задължения“ отм. – ДВ, бр. 100 от 1992 г.)", ""),
    ]:
        got, notes = strip_notes(line)
        assert got == want and notes


def test_words_a_ruling_voids_are_struck_from_a_seeded_unit() -> None:
    """#105: "(Доп. – …, обявена за противоконституционна в частта „часове“ с РКС № 17 от 2026
    г. – ДВ, бр. 99 от 2026 г.)" (КТ чл. 355, ал. 1): the seed prints the words; they go,
    with the comma the cut leaves over, and the rest stays in force."""
    from murtvi.export.build import strike_words

    n = read_note(
        "Доп. - ДВ, бр. 69 от 2026 г., в сила от 01.09.2026 г., обявена за "
        'противоконституционна в частта "часове" с РКС № 17 от 2026 г. - ДВ, бр. 99 от 2026 г.'
    )
    assert not n.voided and n.voided_words == "часове"
    assert (
        read_note(
            'Обявена за противоконституционна в частта относно думите "или в акт на Министерския '
            'съвет" с РКС № 12 от 1995 г. - ДВ, бр. 69 от 1995 г., изм. - ДВ, бр. 2 от 1996 г.'
        ).voided_words
        is None
    )  # amended after the ruling: the seed's text is the later one
    assert strike_words("се изчислява в часове, дни, месеци и години.", "часове") == (
        "се изчислява в дни, месеци и години."
    )
    got = strike_words("държавата, независимо чия собственост е, а", "независимо чия собственост е")
    assert got == "държавата, а"
    got = strike_words("държавата и когато не е собственост на дееца, освен ако",
                       "и когато не е собственост на дееца")  # fmt: skip
    assert got == "държавата, освен ако"
    assert strike_words("през който са изработени всички работни дни.", "всички работни дни") == (
        "през който са изработени."
    )


def test_a_section_of_another_act_cited_without_its_part() -> None:
    # ЗПФИ ДР § 1, ал. 1, т. 26: "по смисъла на § 1, т. 2 от Закона за счетоводството"; ЗСч
    # has a § 1 only in its ДР. A § no part of the act has stays out of the corpus.
    from murtvi.certify import lean
    from murtvi.export.build import complete_seeded, consolidate_sources, prepare_act
    from murtvi.model import DvIssue
    from murtvi.refs.registry import load_registry
    from murtvi.timeline import Source as Src

    registry = load_registry()
    sha = "0" * 64

    def source(sid: str, title: str, short: str) -> Src:
        return Src(id=sid, title=title, short=short, url="u", sha256=sha, id_mat=0,
                   dv=DvIssue(year=2019, number=12, date="2019-02-08"))  # fmt: skip

    zsch = consolidate_sources(
        slug="zsch", short="ЗСч", title="Закон за счетоводството", kind="zakon",
        base=(source("zsch", "Закон за счетоводството", "ЗСч"),
              ["ЗАКОН", "за счетоводството", "Чл. 1. Текст.",
               "ДОПЪЛНИТЕЛНИ РАЗПОРЕДБИ", "§ 1. По смисъла на закона:",
               "1. „Група“ е група.", "2. „Свързани лица“ са свързани лица.",
               "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
               "§ 2. Законът влиза в сила от деня на обнародването му в „Държавен "
               "вестник“."]),
        amendments=[],
    )  # fmt: skip
    zpp = consolidate_sources(
        slug="zpp", short="ЗПП", title="Закон за примерните препратки", kind="zakon",
        base=(source("zpp", "Закон за примерните препратки", "ЗПП"),
              ["ЗАКОН", "за примерните препратки",
               "Чл. 1. Лица по смисъла на § 1, т. 2 от Закона за счетоводството.",
               "Чл. 2. Срокът по § 9 от Закона за счетоводството.",
               "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
               "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен "
               "вестник“."]),
        amendments=[],
    )  # fmt: skip
    ps = [prepare_act(zsch, registry, "2026-12-15"), prepare_act(zpp, registry, "2026-12-15")]
    complete_seeded(ps)
    tgts = {r.src.slug: r.tgt for r in ps[1].refs}
    assert (tgts["chl-1"].act, tgts["chl-1"].slug) == ("zsch", "dr/par-1/t-2")
    assert tgts["chl-2"].act == "unresolved"
    lean.build_corpus([p.act() for p in ps])  # every § cited in the corpus has its part


@pytest.mark.parametrize(("year", "tier"), [(2019, "signal"), (2026, "probable")])
def test_a_unit_never_in_the_seed_cited_before_the_seed_is_a_signal(year: int, tier: str) -> None:
    # ЗНСО чл. 48, ал. 3 (2015) → ЗДСл чл. 29, ал. 3, rebuilt from a seed of 2020: the unit
    # may have stood when the words were written (AI review, sample 7)
    from murtvi.certify import lean
    from murtvi.export.build import Recipe, consolidate_sources, finish_act, prepare_act
    from murtvi.model import DvIssue
    from murtvi.refs.registry import load_registry
    from murtvi.timeline import Source as Src

    registry = load_registry()
    doc = read_seed(apis_html_text(HTML.encode()), type_word="КОДЕКС")
    sha = "0" * 64
    seed_src = Src(id="seed-nk", title="seed", short="seed МП", dv=doc.last, url="u",
                   sha256=sha, id_mat=0, seed=True)  # fmt: skip
    nk = consolidate_sources(
        slug="nk", short="НК", title="Наказателен кодекс", kind="kodeks",
        base=(seed_src, doc.lines), amendments=[], seed=doc,
        recipe=Recipe("nk", {}, [], seed={"inForce": "2026-06-20"}),
    )  # fmt: skip
    day = f"{year}-07-08"
    zpp_src = Src(id="zpp", title="Закон за примерните препратки", short="ЗПП",
                  dv=DvIssue(year=year, number=12, date=day), url="u", sha256=sha,
                  id_mat=0)  # fmt: skip
    zpp = consolidate_sources(
        slug="zpp", short="ЗПП", title="Закон за примерните препратки", kind="zakon",
        base=(zpp_src, ["ЗАКОН", "за примерните препратки",
                        "Чл. 1. Прилага се чл. 1, ал. 5 от Наказателния кодекс.",
                        "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
                        "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен "
                        "вестник“."]),
        amendments=[],
    )  # fmt: skip
    p_nk, p_zpp = prepare_act(nk, registry, "2026-12-14"), prepare_act(zpp, registry, "2026-12-14")
    corpus = lean.build_corpus([p_nk.act(), p_zpp.act()])
    targets = {"nk": (nk, p_nk.units), "zpp": (zpp, p_zpp.units)}
    act = finish_act(p_zpp, "2026-12-14", corpus=corpus, targets=targets)
    (f,) = [f for f in act.findings if f.tgt.slug == "chl-1/al-5"]
    assert (f.kind, f.tier) == ("dangling", tier)
    assert ("може да е съществувала" in f.explanation.bg) == (tier == "signal")
