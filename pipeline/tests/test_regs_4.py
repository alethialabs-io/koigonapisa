# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Regulations wave 4 (docs/research-regulations.md): ППЗАДС's forms (two numbered lists,
lists named by the line that leads them, words after a point), annex cascades over several
§§ and the instructions that held it back, each with the ДВ wording that called for it."""

from __future__ import annotations

from murtvi.amend.engine import ActState, Change, Node
from murtvi.amend.instructions import split_instructions
from murtvi.legal.paths import path_slug
from murtvi.model import Segment
from murtvi.parse.amending import NAMED_ROW, AmendOp, _Ctx, classify_text
from murtvi.parse.structure import Annex, annex_units

FORM = [
    "Вх. №.............. ДО",
    "Уведомление за промяна в обстоятелствата",
    "На основание чл. 57б, ал. 11 от Закона Ви уведомявам за промени, както следва:",
    "1. Точно местонахождение на обекта: ...........",
    "Улица № ..........",
    "2. Вид на акцизните стоки: ...........",
    "3. Данни от декларацията, както следва:",
    "а) наименование и тип на средството – .........;",
    "б) сертификат за калибриране – .........;",
    "Прилагам следните документи съгласно чл. 57б, ал. 6 ЗАДС:",
    "1. свидетелство за съдимост за обстоятелствата по чл. 57а, ал. 2, т. 3;",
    "2. декларация за обстоятелствата по чл. 57а, ал. 2, т. 5 ЗАДС;",
    "3. лиценз, разрешение или регистрация;",
    "(име, подпис, печат)",
]


def _units(lines: list[str], title: str = "Приложение № 7в към чл. 37а, ал. 10") -> dict[str, str]:
    return {u.slug: " ".join(u.text_lines) for u in annex_units(Annex(title=title, lines=lines))}


def test_a_form_with_two_lists_has_each_as_a_row_led_by_its_line() -> None:
    """ДВ бр. 25/2013, § 109 on ППЗАДС, приложение № 7в: „1. … 6.“, then „Прилагам следните
    документи …:“ and „1. … 10.“. Each list is a row without a number, its words the line
    that leads it; the points and their букви are under it."""
    got = _units(FORM)
    assert list(got) == [
        "pril-7v", "pril-7v/red-1", "pril-7v/red-1/t-1", "pril-7v/red-1/t-2",
        "pril-7v/red-1/t-3", "pril-7v/red-1/t-3/b-a", "pril-7v/red-1/t-3/b-b",
        "pril-7v/red-2", "pril-7v/red-2/t-1", "pril-7v/red-2/t-2", "pril-7v/red-2/t-3",
    ]  # fmt: skip
    assert got["pril-7v"] == "Вх. №.............. ДО Уведомление за промяна в обстоятелствата"
    assert got["pril-7v/red-2"] == "Прилагам следните документи съгласно чл. 57б, ал. 6 ЗАДС:"
    assert (
        got["pril-7v/red-1/t-1"]
        == "Точно местонахождение на обекта: ........... Улица № .........."
    )
    assert got["pril-7v/red-2/t-3"] == "лиценз, разрешение или регистрация; (име, подпис, печат)"


def test_a_list_of_blanks_is_no_list_and_the_other_is_the_forms_own() -> None:
    """ДВ бр. 25/2013, § 142 on ППЗАДС, приложение № 19а: „Доставчици:“ and „1. ......“ to „3.
    ......“, then „… прилагам следните документи:“ and the documents: the blanks are words of
    the form, the documents its points (``pril-19a/t-2``, as бр. 60/2018, § 43 names it)."""
    lines = ["ИСКАНЕ", "Доставчици:", "1. ............", "2. ............",
             "Съгласно изискванията на чл. 114, ал. 1 ППЗАДС прилагам следните документи:",
             "1. декларация, че лицето не е в производство по несъстоятелност;",
             "2. свидетелство за съдимост;"]  # fmt: skip
    got = _units(lines, "Приложение № 19а към чл. 114, ал. 1")
    assert list(got) == ["pril-19a", "pril-19a/t-1", "pril-19a/t-2"]
    assert got["pril-19a"].endswith("2. ............ Съгласно изискванията на чл. 114, ал. 1 "
                                    "ППЗАДС прилагам следните документи:")  # fmt: skip


def test_a_list_again_under_a_part_we_do_not_read_is_no_form() -> None:
    """ЗОП, приложение № 4: „ЧАСТ Б“ and its title, then „1.“ again: not a form's lists (the
    annex stays one unit, test_annexes)."""
    lines = ["ЧАСТ А", "Раздел I", "1. Наименование …", "2. Адрес …", "ЧАСТ Б",
             "ИНФОРМАЦИЯ, КОЯТО ТРЯБВА ДА СЪДЪРЖА ОБЯВЛЕНИЕТО:", "1. Наименование …"]  # fmt: skip
    assert list(_units(lines, "Приложение № 4")) == ["pril-4"]


def _ctx_ops(lines: list[str], payloads: dict[int, list[str]] | None = None) -> list[AmendOp]:
    ctx, out = _Ctx(), []
    for k, line in enumerate(lines):
        ops, ctx2 = classify_text(line, ctx, unit=str(k), payload=(payloads or {}).get(k, []))
        out += ops
        if k == 0 or (line.rstrip().endswith(":") and not (payloads or {}).get(k)):
            ctx = ctx2
    return out


def test_a_list_of_a_form_named_by_its_line() -> None:
    """ДВ бр. 80/2017, § 7 and бр. 25/2019, § 28 on ППЗАДС: „В приложение № 7в … в секция
    „Прилагам следните документи …:“ се правят следните изменения: 1. Точка 4 се отменя.“, „В
    подразделението „…“ се правят следните допълнения: а) в т. 7 накрая се добавя …“: the
    point of that list, the list named by its words."""
    ops = _ctx_ops([
        "В приложение № 7в към чл. 37а, ал. 10 в секция „Прилагам следните документи "
        "съгласно чл. 57б, ал. 6 ЗАДС:“ се правят следните изменения и допълнения:",
        "1. Точка 4 се отменя.",
    ])  # fmt: skip
    (rep,) = ops
    assert rep.kind == "repeal" and rep.targets == [
        (Segment(t="annex", n=7, s=3), NAMED_ROW, Segment(t="item", n=4))
    ]
    assert rep.row == "Прилагам следните документи съгласно чл. 57б, ал. 6 ЗАДС:"


def test_words_after_a_point_of_a_form() -> None:
    """ДВ бр. 25/2019, § 41 on ППЗАДС: „г) след т. 11 се добавя: „Предоставям следната
    информация …:“.“: words of the form after т. 11, no point; they go on after its words."""
    ctx = _Ctx(path=(Segment(t="annex", n=7, s=4),))
    ops, _ = classify_text("г) след т. 11 се добавя:", ctx, unit="1",
                           payload=["„Предоставям следната информация относно …:“."])  # fmt: skip
    assert [(o.kind, [path_slug(t) for t in o.targets], o.new, o.note) for o in ops] == [
        ("append-words", ["pril-7g/t-11"], "Предоставям следната информация относно …:",
         "after the point")
    ]  # fmt: skip


def test_a_point_numbered_two_five_is_words_of_its_point_two() -> None:
    """ДВ бр. 28/2014, § 8 on ППЗАДС: „В приложение № 14 към чл. 80, ал. 1 в т. 2.5 на
    обяснителните бележки думите „…“ се заменят с „…““: the words, in т. 2."""
    ops, _ = classify_text(
        "В приложение № 14 към чл. 80, ал. 1 в т. 2.5 на обяснителните бележки думите „в "
        "колона 6“ се заменят с „в колона 7“.", _Ctx(), unit="§ 8")  # fmt: skip
    assert [(o.kind, [path_slug(t) for t in o.targets], o.note) for o in ops] == [
        ("replace-words", ["pril-14/t-2"], "decimal point")
    ]


def test_the_preposition_glued_to_the_unit() -> None:
    """ДВ бр. 78/2010, § 12 on ППЗАДС: „Вчл. 30 се правят следните изменения и допълнения:“."""
    _, ctx = classify_text("Вчл. 30 се правят следните изменения и допълнения:", _Ctx(), unit="§")
    assert ctx.path == (Segment(t="art", n=30),)


def test_an_articles_new_text_left_unclosed_ends_at_the_next_paragraph() -> None:
    """ДВ бр. 2/2016, §§ 39 – 40 on ППЗАДС: „Член 88 се изменя така: „Чл. 88. … д) … за друга
    цел.“ without its closing quote, then „§ 40. В чл. 89:“: § 40 is the amending act's."""
    tops = split_instructions([
        "§ 39. Член 88 се изменя така:",
        "„Чл. 88. Материалната отчетност … съдържа:",
        "1. получените … продукти;",
        "д) количеството на произведените стоки по предназначение.",
        "§ 40. В чл. 89:",
        "1. Алинея 1 се изменя така:",
        "„(1) Освободените от акциз крайни потребители …“",
    ])  # fmt: skip
    assert [t.path[0].n for t in tops] == [39, 40]
    assert len(tops[0].payload) == 3


def _state(units: list[tuple[str, str]]) -> ActState:
    from murtvi.legal.paths import parse_slug

    st = ActState()
    for slug, text in units:
        path = parse_slug(slug)
        st.nodes[slug] = Node(path=path, text=text,
                              parent=path_slug(path[:-1]) if len(path) > 1 else None)  # fmt: skip
    return st


def test_a_point_named_alone_is_of_the_list_that_holds_its_words() -> None:
    """ДВ бр. 60/2018, § 30 on ППЗАДС, приложение № 5: „1. В т. 1 думите „свидетелство за
    съдимост …“ се заменят … 2. Точка 9 се отменя.“: т. 1 of the list whose т. 1 has those
    words, and т. 9 of the same list (both lists have a т. 9)."""
    st = _state([("pril-5", "ИСКАНЕ"), ("pril-5/red-1", ""),
                 ("pril-5/red-1/t-1", "Описание на операциите"), ("pril-5/red-1/t-9", "Място"),
                 ("pril-5/red-2", "Прилагам следните документи:"),
                 ("pril-5/red-2/t-1", "свидетелство за съдимост на лицата"),
                 ("pril-5/red-2/t-9", "годишните финансови отчети")])  # fmt: skip
    ch = Change("amended", "src", (), "§ 30")
    a5 = Segment(t="annex", n=5)
    w = AmendOp(kind="replace-words", unit="§ 30, т. 1", raw="В т. 1 думите …",
                targets=[(a5, Segment(t="item", n=1))], old="свидетелство за съдимост",
                new="декларация")  # fmt: skip
    assert st.apply(w, ch).ok
    assert st.nodes["pril-5/red-2/t-1"].text == "декларация на лицата"
    r = AmendOp(kind="repeal", unit="§ 30, т. 2", raw="Точка 9 се отменя.",
                targets=[(a5, Segment(t="item", n=9))])  # fmt: skip
    assert st.apply(r, ch).ok
    assert st.nodes["pril-5/red-2/t-9"].status == "repealed"
    assert st.nodes["pril-5/red-1/t-9"].status == "live"


def test_the_hand_read_base_of_ppzlod_is_on_file() -> None:
    """ДВ бр. 58/2001, pp. 2 – 21 (ПМС № 151/2001), a scan whose text layer is no text: the
    Правилник read by hand from the page images, чл. 1 – 117, § 1 ДР, §§ 2 – 9 ПЗР and
    приложения № 1 – 3; and the ВАС ruling on it in бр. 43/2002 (kind „ks“)."""
    from pathlib import Path

    from murtvi.bulk.pre2003 import hand_texts
    from murtvi.parse.structure import parse_structure

    root = Path(__file__).resolve().parents[2] / "data" / "dvpdf" / "hand"
    hs = {h.name: h for v in hand_texts(root).values() for h in v}
    lines = hs["2001-058-pms151-ppzlod.txt"].text.splitlines()
    (act,) = parse_structure(lines[lines.index("ПРАВИЛНИК") :])
    tops = [u.slug for u in act.units if len(u.path) == 1]
    assert [s for s in tops if s.startswith("chl-")] == [f"chl-{n}" for n in range(1, 118)]
    assert [s for s in tops if s.startswith("pril")] == ["pril-1", "pril-2", "pril-3"]
    assert hs["2002-043-vas3722-ppzlod.txt"].kind == "ks"


def test_a_point_a_forms_list_cites_is_of_that_list() -> None:
    """ППЗФИ, приложение № 7а, т. 8: „… в недопустимите сектори, посочени в т. 1 – 11 от
    настоящата декларация“: the points of the form's list that holds т. 8, not the law's
    (no unit of ЗФИ); a point the lists do not have is not cited, as in a form read as one
    unit."""
    from murtvi.legal.paths import parse_slug
    from murtvi.refs.extract import extract_refs
    from murtvi.refs.registry import load_registry

    have = {f"pril-7a/red-1/t-{n}" for n in range(1, 12)}
    refs = extract_refs(
        "в недопустимите сектори, посочени в т. 1 – 3 от настоящата декларация",
        act="ppzfi", src=parse_slug("pril-7a/red-1/t-8"), registry=load_registry(),
        exists=lambda p: path_slug(p) in have or len(p) < 3,
    )  # fmt: skip
    assert {(r.act, path_slug(r.path)) for r in refs} == {
        ("ppzfi", f"pril-7a/red-1/t-{n}") for n in (1, 2, 3)
    }
    refs = extract_refs(
        "данните по т. 14", act="ppzfi", src=parse_slug("pril-7a/red-1/t-8"),
        registry=load_registry(), exists=lambda p: path_slug(p) in have or len(p) < 3,
    )  # fmt: skip
    assert [r for r in refs if r.act == "ppzfi"] == []
