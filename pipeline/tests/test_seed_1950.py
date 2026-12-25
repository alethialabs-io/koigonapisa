# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""ЗЗД's 1950 layout (#12): алинеи without numbers, headings "I." / "1." / "А)"."""

from __future__ import annotations

import pytest

from murtvi.amend.engine import ActState
from murtvi.export.build import seed_state
from murtvi.parse.seed import old_layout, read_seed
from murtvi.parse.structure import parse_structure
from murtvi.timeline import Source

# abridged from mjs.bg/home/normdoc/2121934337 (ЗЗД), after apis_html_text
TEXT = """ЗАКОН ЗА ЗАДЪЛЖЕНИЯТА И ДОГОВОРИТЕ
Отразена деноминацията от 05.07.1999 г.
Попр. ДВ. бр.2 от 5 Декември 1950г., обн. ДВ. бр.275 от 22 Ноември 1950г., изм. ДВ. бр.12 от \
12 Февруари 1993г., изм. ДВ. бр.83 от 21 Септември 1999г., изм. ДВ. бр.35 от 27 Април 2021г.
Чл. 1. (Отм. - ДВ, бр. 12 от 1993 г.)
ОБЩА ЧАСТ
I. ОСНОВНИ ПРАВИЛА
II. ИЗТОЧНИЦИ НА ЗАДЪЛЖЕНИЯТА
2. ДОГОВОРИ
А) СКЛЮЧВАНЕ НА ДОГОВОРИТЕ
Чл. 9. (Изм. - ДВ, бр. 12 от 1993 г.) Страните могат свободно да определят съдържанието.
(Ал. 2 отм. - ДВ, бр. 12 от 1993 г.)
Чл. 10. (Ал. 1 отм. - ДВ, бр. 83 от 1999 г., в сила от 01.01.2000 г.)
Лихви могат да се уговарят.
Олихвяването на изтекли лихви.
Чл. 10а. (Нов - ДВ, бр. 83 от 1999 г.) (1) Първа.
(2) Втора.
Чл. 34. (Изм. - ДВ, бр. 12 от 1993 г.) Когато договорът бъде признат за нищожен.
(Ал. 2, 3, 4, 5, зал. - ДВ, бр. 12 от 1993 г.)
Чл. 36. Когато сделката е сключена:
1. от едно лице;
2. от друго лице.
(Ал. 2 изм. - ДВ, бр. 12 от 1993 г.) Втората алинея.
ОСОБЕНА ЧАСТ
I. ПРОДАЖБА
1. ОБЩИ ПРАВИЛА
Чл. 183. Продажбата е договор.
ИЗМЕНЕНИЯ НА ДРУГИ ЗАКОНИ
I. По Закона за гражданското съдопроизводство
§ 1. След чл. 638 се създава следният нов член 638а:
Чл. 1001а. Който въпреки волята си.
ПРЕХОДНИ ПРАВИЛА
§ 4. Настоящият закон влиза в сила от 1 януари 1951 г. и отменява:
1. Закона за задълженията и договорите.
Заключителни разпоредби
Параграф единствен. (Нов - ДВ, бр. 50 от 2008 г., в сила от 30.05.2008 г.) Пълномощията.
Преходни и Заключителни разпоредби КЪМ ЗАКОНА ЗА КОНЦЕСИИТЕ
§ 41. Чужд.
"""


def test_unnumbered_alineas_are_counted() -> None:
    lines = old_layout(TEXT).splitlines()
    nine = "Чл. 9. (Изм. - ДВ, бр. 12 от 1993 г.) (1) Страните могат свободно да определят"
    assert f"{nine} съдържанието." in lines
    assert "(2) (Отм. - ДВ, бр. 12 от 1993 г.)" in lines
    assert "Чл. 10. (1) (Отм. - ДВ, бр. 83 от 1999 г., в сила от 01.01.2000 г.)" in lines
    assert "(3) Олихвяването на изтекли лихви." in lines
    assert "(5) (Зал. - ДВ, бр. 12 от 1993 г.)" in lines
    # a point belongs to the алинея before it
    assert (
        "1. от едно лице;" in lines
        and "(2) (Изм. - ДВ, бр. 12 от 1993 г.) Втората алинея." in lines
    )
    assert "Глава I ОСНОВНИ ПРАВИЛА" in lines and "Раздел 2 ДОГОВОРИ" in lines
    assert not any("1001а" in x or "638" in x for x in lines)
    assert "Преходни разпоредби" in lines


def test_the_1950_layout_parses_into_units() -> None:
    doc = read_seed(TEXT, type_word="ЗАКОН", layout="1950")
    assert (doc.last.number, doc.last.year) == (35, 2021)
    assert (doc.history[0].number, doc.history[0].year) == (275, 1950)  # not the correction
    [act] = parse_structure(doc.lines)
    slugs = [u.slug for u in act.units]
    assert slugs == [
        "chl-1", "chast-1", "chast-1/glava-1", "chast-1/glava-2", "chast-1/glava-2/razdel-2",
        "chl-9", "chl-9/al-1", "chl-9/al-2",
        "chl-10", "chl-10/al-1", "chl-10/al-2", "chl-10/al-3",
        "chl-10a", "chl-10a/al-1", "chl-10a/al-2",
        "chl-34", "chl-34/al-1", "chl-34/al-2", "chl-34/al-3", "chl-34/al-4", "chl-34/al-5",
        "chl-36", "chl-36/al-1", "chl-36/al-1/t-1", "chl-36/al-1/t-2", "chl-36/al-2",
        "chast-2", "chast-2/glava-1", "chast-2/glava-1/razdel-1", "chl-183",
        "pr/par-4", "pr/par-4/t-1", "zr/par-1",
    ]  # fmt: skip
    assert act.unit("chl-9").heading == "А) СКЛЮЧВАНЕ НА ДОГОВОРИТЕ"
    src = Source(id="seed-zzd", title="", short="", dv=doc.last, url="", sha256="", id_mat=0,
                 seed=True)  # fmt: skip
    st: ActState = seed_state(act, doc, src)
    assert st.nodes["chl-34/al-3"].status == "repealed"
    assert st.nodes["chl-10/al-1"].status == "repealed"
    assert st.nodes["chl-10/al-2"].status == "live"
    assert st.nodes["chl-36/al-2"].text == "Втората алинея."


def test_a_note_that_disagrees_with_the_count_is_an_error() -> None:
    with pytest.raises(ValueError, match=r"ал\. 2"):
        old_layout("Чл. 5. Първа.\nВтора.\n(Ал. 2 отм. - ДВ, бр. 12 от 1993 г.)\n")
