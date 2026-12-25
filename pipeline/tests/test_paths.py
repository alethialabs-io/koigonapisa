# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from murtvi.legal.alphabet import (
    BG_ALPHABET,
    index_letter,
    letter_index,
    parse_suffix_slug,
    suffix_slug,
    transliterate,
)
from murtvi.legal.ordinals import from_roman, ordinal_word, parse_ordinal_prefix, to_roman
from murtvi.legal.paths import (
    Target,
    format_path,
    format_targets,
    parse_citation,
    parse_heading,
    parse_path,
    parse_slug,
    parse_zone,
    path_slug,
)
from murtvi.model import Segment

S = Segment


# --------------------------------------------------------------------------- examples


@pytest.mark.parametrize(
    ("label", "path", "slug"),
    [
        (
            "чл. 12а, ал. 3, т. 2, б. „в“",
            (S(t="art", n=12, s=1), S(t="para", n=3), S(t="item", n=2), S(t="letter", n=3)),
            "chl-12a/al-3/t-2/b-v",
        ),
        ("§ 5а от ПЗР", (S(t="sec", n=5, s=1, zone="pzr"),), "pzr/par-5a"),
        ("§ 1, т. 5 от ДР", (S(t="sec", n=1, zone="dr"), S(t="item", n=5)), "dr/par-1/t-5"),
        ("чл. 388щ", (S(t="art", n=388, s=26),), "chl-388sht"),
        ("§ 4", (S(t="sec", n=4),), "par-4"),
        (
            "глава тридесет и трета „б“, раздел II",
            (S(t="chapter", n=33, s=2), S(t="section", n=2)),
            "glava-33b/razdel-2",
        ),
        ("дял първи", (S(t="division", n=1),), "dyal-1"),
    ],
)
def test_label_and_slug_examples(label, path, slug):
    assert parse_path(label) == path
    assert format_path(path) == label
    assert path_slug(path) == slug
    assert parse_slug(slug) == path


def test_parse_path_accepts_long_zone_names_and_whitespace():
    assert parse_path("§ 1,  т. 5 от  допълнителните разпоредби") == (
        S(t="sec", n=1, zone="dr"),
        S(t="item", n=5),
    )
    assert parse_path("§ 6 от преходните и заключителните разпоредби") == (
        S(t="sec", n=6, zone="pzr"),
    )
    assert parse_path("") == ()


@pytest.mark.parametrize("bad", ["чл.", "ал. 1 и 3", "чл. 5–8", "foo", "чл. 5 от ЗЗД"])
def test_parse_path_rejects_non_labels(bad):
    with pytest.raises(ValueError):
        parse_path(bad)


@pytest.mark.parametrize("bad", ["chl-", "xx-1", "pzr", "b-12", "chl-5q"])
def test_parse_slug_rejects(bad):
    with pytest.raises(ValueError):
        parse_slug(bad)


def test_citation_enumeration_and_range():
    cm = parse_citation("ал. 1 и 3")
    assert cm is not None
    assert [t.start for t in cm.targets] == [(S(t="para", n=1),), (S(t="para", n=3),)]
    cm = parse_citation("чл. 5–8")
    assert cm is not None
    (t,) = cm.targets
    assert t.is_range
    assert [p[0].n for p in t.expand()] == [5, 6, 7, 8]
    cm = parse_citation("т. 1 – 3")
    assert cm is not None
    assert [p[0].n for p in cm.targets[0].expand()] == [1, 2, 3]


def test_citation_branches_continue_last_designator():
    cm = parse_citation("чл. 5, 6 и 7, ал. 2")
    assert cm is not None
    assert [format_path(t.start) for t in cm.targets] == ["чл. 5", "чл. 6", "чл. 7, ал. 2"]
    cm = parse_citation("чл. 388т, ал. 3 и чл. 388х, ал. 2 от Гражданския процесуален кодекс")
    assert cm is not None
    assert [format_path(t.start) for t in cm.targets] == ["чл. 388т, ал. 3", "чл. 388х, ал. 2"]
    assert cm.end == len("чл. 388т, ал. 3 и чл. 388х, ал. 2")


def test_citation_lettered_range_is_not_enumerated():
    cm = parse_citation("чл. 388с – 388ч")
    assert cm is not None
    (t,) = cm.targets
    assert [format_path(p) for p in t.expand()] == ["чл. 388с", "чл. 388ч"]


def test_citation_zone_tail_only_for_sec():
    cm = parse_citation("§ 1, т. 5 от допълнителните разпоредби на този закон")
    assert cm is not None
    assert cm.zone == "dr"
    assert format_path(cm.targets[0].start) == "§ 1, т. 5 от ДР"
    cm = parse_citation("чл. 5 от ДР")
    assert cm is not None and cm.zone is None and cm.end == len("чл. 5")


def test_heading_forms():
    assert parse_heading("Глава тридесет и трета „б“ ПРОИЗВОДСТВО ПОРАДИ") == (
        S(t="chapter", n=33, s=2),
        "ПРОИЗВОДСТВО ПОРАДИ",
    )
    assert parse_heading("Раздел I Първоначална регистрация") == (
        S(t="section", n=1),
        "Първоначална регистрация",
    )
    assert parse_heading("Раздел ІІ") == (S(t="section", n=2), "")  # Cyrillic І
    assert parse_heading("ГЛАВА ПЪРВА ОБЩИ ПОЛОЖЕНИЯ") == (S(t="chapter", n=1), "ОБЩИ ПОЛОЖЕНИЯ")
    assert parse_heading("Част от текста") is None
    assert parse_heading("Раздел Първоначална") is None


def test_zones():
    assert parse_zone("ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ") == "zr"
    assert parse_zone("Заключителна разпоредба") == "zr"
    assert parse_zone("Преходни и заключителни разпоредби") == "pzr"
    assert parse_zone("Допълнителни разпоредби") == "dr"
    assert parse_zone("Преходни разпоредби") == "pr"
    assert parse_zone("Преходни и допълнителни разпоредби") == "pdr"
    assert parse_zone("ПЗР") == "pzr"
    assert parse_zone("Разпоредби") is None


def test_alphabet_and_translit():
    assert len(BG_ALPHABET) == 30
    assert letter_index("а") == 1 and letter_index("я") == 30 and letter_index("Б") == 2
    assert suffix_slug(letter_index("щ")) == "sht"
    assert suffix_slug(letter_index("ъ")) == "ax" and suffix_slug(letter_index("ь")) == "yx"
    assert transliterate("Мъртви членове") == "martvi chlenove"
    assert transliterate("София") == "sofia"  # word-final "ия" → "ia"
    assert transliterate("Конституция") == "konstitutsia"
    with pytest.raises(ValueError):
        letter_index("ё")
    with pytest.raises(ValueError):
        index_letter(31)


def test_ordinals_and_roman():
    assert ordinal_word(33, "f") == "тридесет и трета"
    assert ordinal_word(1, "m") == "първи"
    assert parse_ordinal_prefix(["двадесет", "и", "първа", "глава"]) == (21, 3)
    assert to_roman(14) == "XIV" and from_roman("XIV") == 14 and from_roman("ІV") == 4
    with pytest.raises(ValueError):
        from_roman("IIII")


# --------------------------------------------------------------------------- properties

suffixes = st.integers(min_value=0, max_value=30)
nums = st.integers(min_value=1, max_value=999)
sub = st.integers(min_value=1, max_value=40)
zones = st.sampled_from(["dr", "pr", "zr", "pzr", "pdr"])


@st.composite
def unit_paths(draw: st.DrawFn) -> tuple[Segment, ...]:
    top_t = draw(st.sampled_from(["art", "sec"]))
    zone = draw(st.one_of(st.none(), zones)) if top_t == "sec" else None
    path = [S(t=top_t, n=draw(nums), s=draw(suffixes), zone=zone)]
    for t in ("para", "item"):
        if draw(st.booleans()):
            path.append(S(t=t, n=draw(nums), s=draw(suffixes)))
    if draw(st.booleans()):
        path.append(S(t="letter", n=draw(st.integers(min_value=1, max_value=30))))
    return tuple(path)


@st.composite
def heading_paths(draw: st.DrawFn) -> tuple[Segment, ...]:
    ords = st.integers(min_value=1, max_value=99)
    kind = draw(st.sampled_from(["part", "division", "chapter"]))
    path = [S(t=kind, n=draw(ords), s=draw(suffixes))]
    if kind == "chapter" and draw(st.booleans()):
        path.append(S(t="section", n=draw(st.integers(min_value=1, max_value=60)),
                      s=draw(suffixes)))  # fmt: skip
    return tuple(path)


@given(st.integers(min_value=1, max_value=30))
def test_suffix_roundtrip(i):
    assert letter_index(index_letter(i)) == i
    assert parse_suffix_slug(suffix_slug(i)) == i


@given(st.one_of(unit_paths(), heading_paths()))
def test_label_roundtrip(path):
    assert parse_path(format_path(path)) == path


@given(st.one_of(unit_paths(), heading_paths()))
def test_slug_roundtrip(path):
    slug = path_slug(path)
    assert parse_slug(slug) == path
    assert all(c.isascii() and (c.isalnum() or c in "-/") for c in slug)


@st.composite
def sibling_targets(draw: st.DrawFn) -> list[Target]:
    parent = list(draw(unit_paths()))
    while parent and parent[-1].t == "letter":
        parent.pop()
    child_t = {"art": "para", "sec": "para", "para": "item", "item": "letter"}[parent[-1].t]
    if draw(st.booleans()):  # siblings at the parent's own level instead
        child_t = parent.pop().t
    zone = next((s.zone for s in parent if s.zone), None)

    def seg() -> Segment:
        if child_t == "letter":
            return S(t="letter", n=draw(st.integers(min_value=1, max_value=30)))
        z = draw(st.one_of(st.none(), zones)) if child_t == "sec" and not parent else None
        # an article's алинеи and точки stop well before 40; "чл. 372, ал. 1, 373" lists
        # articles (paths._is_article_in_list)
        n = draw(sub if child_t in ("para", "item") and parent and parent[0].t == "art" else nums)
        if (
            child_t in ("para", "item")
            and parent
            and parent[0].t == "art"
            and parent[0].s
            and n == parent[0].n
        ):
            # "чл. 38г, ал. 1, 38д" lists a later lettered article (paths._is_article_in_list);
            # so does "чл. 10а, ал. 1, т. 1 и 10б", in a list of точки as of алинеи
            n = n + 1 if n < 40 else n - 1
        return S(t=child_t, n=n, s=draw(suffixes), zone=z if zone is None else None)

    first = seg()
    z = first.zone
    out = []
    for _ in range(draw(st.integers(min_value=1, max_value=4))):
        a = seg().model_copy(update={"zone": z}) if child_t == "sec" else seg()
        end = None
        if child_t != "letter" and draw(st.booleans()):
            b = seg().model_copy(update={"zone": z}) if child_t == "sec" else seg()
            end = (*parent, b)
        out.append(Target((*parent, a), end))
    return out


@given(sibling_targets())
def test_citation_roundtrip(targets):
    text = format_targets(targets)
    cm = parse_citation(text)
    assert cm is not None
    assert cm.end == len(text), text
    assert list(cm.targets) == targets, text


def test_letter_spaced_heading() -> None:
    # ДВ prints some headings letter-spaced: ГПК (бр. 59/2007) "Ч А С Т В Т О Р А", ЗИД на
    # ДОПК (бр. 105/2006, § 15) "Г л а в а д в а д е с е т и с е д м а „а“"
    assert parse_heading("Ч А С Т В Т О Р А") == (Segment(t="part", n=2), "")
    assert parse_heading("Д Я Л П Ъ Р В И") == (Segment(t="division", n=1), "")
    assert parse_heading("Г л а в а д в а д е с е т и с е д м а „а“") == (
        Segment(t="chapter", n=27, s=1),
        "",
    )
    assert parse_heading("Р а з д е л I") == (Segment(t="section", n=1), "")
    assert parse_heading("Т а к с и") is None


def test_commaless_deeper_designator_continues_the_path():
    """ "в ал. 2 т. 21 се отменя" (ДВ бр. 48/2023, § 32, ЗСВ чл. 30): т. 21 of ал. 2, not
    ал. 2 itself; "по чл. 417 ал. 1, т. 1 – 9" (ГПК чл. 420) the same."""
    cm = parse_citation("ал. 2 т. 21 се отменя")
    assert cm is not None
    assert cm.targets[0].start == (S(t="para", n=2), S(t="item", n=21))
    cm = parse_citation("чл. 417 ал. 1, т. 1 – 9")
    assert cm is not None
    assert [p[-1].n for p in cm.targets[0].expand()] == list(range(1, 10))
    cm = parse_citation("ал. 2 ал. 3")  # a same-rank designator does not continue
    assert cm is not None and cm.targets[0].start == (S(t="para", n=2),)


def test_a_superscript_on_bare_digits_is_not_part_of_the_number() -> None:
    """#94: ДВ бр. 100/2022, § 20 cites „чл. 143<sup>11</sup>“ (the я is missing)."""
    m = parse_citation("чл. 143¹¹, ал. 1 и 4")
    assert m is not None
    art = m.targets[0].start[0]
    assert (art.t, art.n, art.s, art.sup) == ("art", 143, 0, 11)
    path = m.targets[0].start
    assert format_path(path) == "чл. 143¹¹, ал. 1"
    assert path_slug(path) == "chl-143_11/al-1"
    assert parse_slug("chl-143_11/al-1") == path
    # the stacked-suffix convention is unchanged
    s = parse_citation("чл. 143я8, ал. 1")
    assert s is not None and format_path(s.targets[0].start) == "чл. 143я8, ал. 1"


def test_heading_suffix_then_title_in_capitals() -> None:
    # ДВ бр. 70/2016 (ППЗДДС): "Глава седемнадесета „а“ПРЕДОСТАВЯНЕ …", no space
    from murtvi.legal.paths import parse_heading

    got = parse_heading("Глава седемнадесета „а“ПРЕДОСТАВЯНЕ, ОСВОБОЖДАВАНЕ")
    assert got is not None and (got[0].n, got[0].s) == (17, 1)
    assert got[1] == "ПРЕДОСТАВЯНЕ, ОСВОБОЖДАВАНЕ"


def test_a_lettered_article_after_a_list_of_points() -> None:
    """„чл. 10а, ал. 1, т. 1 и 10б“: 10б after a lettered чл. 10а is the next article, as
    „чл. 38г, ал. 1, 38д“ is, not a т. 10б (the case the round trip above once drew)."""
    cm = parse_citation("чл. 10а, ал. 1, т. 1 и 10б")
    assert cm is not None
    assert [path_slug(t.start) for t in cm.targets] == ["chl-10a/al-1/t-1", "chl-10b"]
