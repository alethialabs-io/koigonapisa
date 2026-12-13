# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""Seeds in the APIS HTML layout the Ministry of Justice serves (НК, #15; ЗНА, #11)."""

from __future__ import annotations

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
