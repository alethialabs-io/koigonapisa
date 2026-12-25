# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Regulations wave 1c (docs/research-regulations.md): the decree cutter for the правилници
promulgated before 2003, and the index fixes that explain their history notes, each with the
ДВ wording that called for it."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from murtvi.bulk import decrees as dc
from murtvi.bulk import dryrun, regs
from murtvi.bulk.pre2003 import designators
from murtvi.parse.dvpdf import raw_lines, vocabulary
from tests.test_regs import _entry, _mrow

# ДВ бр. 75/1999 as pdftotext reads it (shortened): the adopting decree, its signatures, the
# правилник with its annex, the material's number, the issue's next section
ISSUE = """\
ПОСТАНОВЛЕНИЕ № 168
ОТ 16 АВГУСТ 1999 Г.

за приемане на Правилник за прилагане
на Закона за ветераните от войните

МИНИСТЕРСКИЯТ СЪВЕТ
П О С Т А Н О В И :
Член единствен. Приема Правилник за при-
лагане на Закона за ветераните от войните.
Министър-председател: Иван Костов
За главен секретар на Министерския съвет:
Константин Хаджипанзов

ПРАВИЛНИК

за прилагане на Закона за ветераните
от войните

Г л а в а

п ъ р в а

ОБЩИ ПОЛОЖЕНИЯ

Чл. 1. С правилника се уреждат условията.
Чл. 2. Удостоверение съгласно приложение № 1.

Б Р О Й 75

ДЪР Ж АВЕН

Чл. 3. Министърът на отбраната издава удо-
стоверенията.
ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА
§ 1. Правилникът се приема на основание
§ 5 от Закона за ветераните от войните.
Приложение № 1
към чл. 2

Р Е Ш Е Н И Е № ...............

УДОСТОВЕРЕНИЕ
2015

М ИНИСТЕРСТВА
И ДРУГИ ВЕДОМСТВА

МИНИСТЕРСТВО
НА ТРАНСПОРТА

НАРЕДБА № 15
за нещо друго
Чл. 1. Друго.
"""

# ДВ бр. 112/1999 (shortened): an omnibus decree whose § 6 amends the ППЗВВ, and the next one
OMNIBUS = """\
ПОСТАНОВЛЕНИЕ № 237
ОТ 21 ДЕКЕМВРИ 1999 Г.

за изменение и допълнение на нормативни
актове на Министерския съвет

МИНИСТЕРСКИЯТ СЪВЕТ
П О С Т А Н О В И :
§ 1. В Постановление № 162 на Министерския съвет от 1999 г. се правят следните
изменения: 1. В чл. 2 се създава т. 5.
§ 2. В Правилника за прилагане на Закона
за ветераните от войните, приет с Постанов-
ление № 168 на Министерския съвет от 1999 г.
(ДВ, бр. 75 от 1999 г.), се правят следните из-
менения:
1. В чл. 3 думите „Министърът на отбраната“ се заменят с „Главното управление на архивите“.
§ 3. Постановлението влиза в сила от деня на обнародването му.

Министър-председател: Иван Костов
Министър на държавната администрация:
Марио Тагарински

ПОСТАНОВЛЕНИЕ № 238
ОТ 21 ДЕКЕМВРИ 1999 Г.

за изменение на Постановление № 1 от 1999 г.

МИНИСТЕРСКИЯТ СЪВЕТ
П О С Т А Н О В И :
§ 1. В чл. 1 думите „Правилника за прилагане на Закона за ветераните от войните“ се
четат така.
Министър-председател: Иван Костов
"""


def _raw(text: str) -> list[str]:
    return [designators(x) for x in raw_lines(text)]


def _ppzvv() -> dict[str, Any]:
    return {"id": "1999-75:правилник за прилагане на закона за ветераните от войните",
            "title": "Правилник за прилагане на Закона за ветераните от войните",
            "short": "ППЗВВ", "adoptedBy": "ПМС № 168/1999", "basis": "1998-152:закон",
            "base": {"year": 1999, "number": 75, "html": False}, "amendments": []}  # fmt: skip


def test_an_adopting_decree_is_cut_with_the_act_it_adopts() -> None:
    """ДВ бр. 75/1999: the decree, its signatures, the правилник and its annex, to the issue's
    next section; a form's „Р Е Ш Е Н И Е № ……“ and the material's number end nothing."""
    raw = _raw(ISSUE)
    (m,) = dc.materials(raw)
    assert m.number == 168 and m.signed
    assert m.act == ("Постановление № 168 от 16 август 1999 г. за приемане на Правилник за "
                     "прилагане на Закона за ветераните от войните")  # fmt: skip
    assert dc.adopts(m, _ppzvv())
    assert not dc.adopts(m, {**_ppzvv(), "adoptedBy": "ПМС № 169/1999"})
    lines = dc.text_of(m, raw, vocabulary(raw))
    assert lines[:8] == [
        "ПОСТАНОВЛЕНИЕ № 168",
        "ОТ 16 АВГУСТ 1999 Г.",
        "за приемане на Правилник за прилагане на Закона за ветераните от войните",
        "МИНИСТЕРСКИЯТ СЪВЕТ",
        "ПОСТАНОВИ:",
        "Член единствен. Приема Правилник за прилагане на Закона за ветераните от войните.",
        "Министър-председател: Иван Костов",
        "За главен секретар на Министерския съвет: Константин Хаджипанзов",
    ]
    assert "Чл. 3. Министърът на отбраната издава удостоверенията." in lines
    assert lines[-1] == "УДОСТОВЕРЕНИЕ"
    assert not any("НАРЕДБА" in x or "ТРАНСПОРТА" in x for x in lines)
    assert dc.check(lines, amending=False, signed=m.signed) == []


def test_the_checks_of_a_cut_decree() -> None:
    """The decree's „Член единствен“ and the правилник's articles are numbered apart; an annex
    the text names must be in the cut; the Prime Minister's signature must be."""
    raw = _raw(ISSUE)
    (m,) = dc.materials(raw)
    lines = dc.text_of(m, raw, vocabulary(raw))
    no_annex = [x for x in lines if not x.startswith("Приложение")]
    assert dc.check(no_annex, amending=False, signed=True) == [
        "annexes named but not in the cut: 1"
    ]
    gap = [x for x in lines if not x.startswith("Чл. 2.")]
    assert dc.check(gap, amending=False, signed=True) == ["чл. 3 after чл. 1"]
    assert dc.check(lines, amending=False, signed=False)[0].startswith("the Prime Minister")


def test_an_omnibus_decree_amends_the_act_by_one_of_its_paragraphs() -> None:
    """ДВ бр. 112/1999, ПМС № 237/1999 § 6 amends the ППЗВВ („В Правилника … (ДВ, бр. 75 от
    1999 г.), се правят следните изменения:“); ПМС № 238 only names it."""
    raw = _raw(OMNIBUS)
    a, b = dc.materials(raw)
    v = vocabulary(raw)
    la, lb = dc.text_of(a, raw, v), dc.text_of(b, raw, v)
    assert dc.amends(a, la, _ppzvv()) and not dc.amends(b, lb, _ppzvv())
    assert la[-2:] == ["Министър-председател: Иван Костов",
                       "Министър на държавната администрация: Марио Тагарински"]  # fmt: skip
    assert dc.check(la, amending=True, signed=a.signed) == []


def test_a_decree_amends_the_act_in_a_list_of_acts() -> None:
    """ДВ бр. 14/2000, ПМС № 10/2000 § 4: „Думите „…“ се заменят … навсякъде в следните актове:
    … 5. Правилника за прилагане на Закона за опазване на земеделските земи, приет с …“."""
    m = dc.Material(10, "9 ФЕВРУАРИ 2000", "за изменение на нормативни актове", 0, 0, True)
    e = {**_ppzvv(), "title": "Правилник за прилагане на Закона за опазване на земеделските земи",
         "adoptedBy": "ПМС № 240/1996"}  # fmt: skip
    lines = [
        "§ 4. Думите „министърът на правосъдието и правната евроинтеграция“ се заменят с "
        "„министърът на правосъдието“ навсякъде в следните актове:",
        "1. Правилника за издаване на българските документи за самоличност.",
        "5. Правилника за прилагане на Закона за опазване на земеделските земи, приет с "
        "Постановление № 240 на Министерския съвет от 1996 г. (обн., ДВ, бр. 84 от 1996 г.).",
        "§ 5. Постановлението влиза в сила от деня на обнародването му.",
    ]
    assert dc.amends(m, lines, e)
    assert not dc.amends(m, [lines[0], lines[1], lines[3]], e)


def test_a_transcription_checked_by_hand_is_a_decree() -> None:
    from murtvi.bulk.pre2003 import HandText

    text = "\n".join(["ПОСТАНОВЛЕНИЕ № 12", "ОТ 2 ФЕВРУАРИ 2001 Г.",
                      "за изменение на Правилника за прилагане на Закона за ветераните от войните",
                      "МИНИСТЕРСКИЯТ СЪВЕТ", "ПОСТАНОВИ:", "§ 1. Член 3 се отменя.",
                      "Министър-председател: Иван Костов"])  # fmt: skip
    title = ("Постановление № 12 от 2 февруари 2001 г. за изменение на Правилника за прилагане "
             "на Закона за ветераните от войните")  # fmt: skip
    (m,) = dc.hand_materials([HandText("x.txt", title, text)])
    assert m.hand and m.signed and m.act == title
    assert dc.amends(m, m.lines, _ppzvv())


def test_a_law_renamed_since_names_its_pravilnik() -> None:
    """ПМС № 113/2012 (ДВ бр. 47/2012) amends the „Правилника за прилагане на Закона за тютюна
    и тютюневите изделия“: the ППЗТТСТИ, its law renamed by ДВ бр. 28/2016 (the census's
    former title, ``lawNames``)."""
    e = {**_entry(), "title": "Правилник за прилагане на Закона за тютюна, тютюневите и "
         "свързаните с тях изделия", "adoptedBy": "ПМС № 39/1994"}  # fmt: skip
    old = "Правилника за прилагане на Закона за тютюна и тютюневите изделия"
    assert not regs.names_entry(old, e)
    e["lawNames"] = ["Закон за тютюна, тютюневите и свързаните с тях изделия",
                     "Закон за тютюна и тютюневите изделия"]  # fmt: skip
    assert regs.names_entry(old, e)
    gen = "Правилника за прилагане на Закона за тютюна, тютюневите и свързаните с тях изделия"
    assert dryrun._reg_forms(gen, [{"title": f"ПМС за изменение на {old}"}], e["lawNames"]) == [
        gen, old]  # fmt: skip
    assert dryrun._reg_forms(gen, [{"title": f"ПМС за изменение на {old}"}]) == [gen]


def test_a_decree_with_a_misprinted_year_and_the_acts_own_promulgation() -> None:
    """ПМС № 260/2008 (ДВ бр. 95/2008) amends the ППЗОЗЗ „приет с Постановление № 240 на
    Министерския съвет от 2006 г. (обн., ДВ, бр. 84 от 1996 г.; …)“: ПМС № 240/1996."""
    e = _entry()  # ПМС № 73/2016, ДВ бр. 28/2016
    name = ("Правилника за прилагане на Закона за X, приет с Постановление № 73 на "
            "Министерския съвет от 2006 г.")  # fmt: skip
    assert regs.names_entry(name, e, note="(обн., ДВ, бр. 28 от 2016 г.; изм., бр. 3 от 2017 г.)")
    assert not regs.names_entry(name, e, note="(обн., ДВ, бр. 28 от 2006 г.)")
    assert not regs.names_entry(name, e)


def test_a_law_name_dv_misspells() -> None:
    """ВАС Решение № 12921/2014 (ДВ бр. 32/2015) „Отменя чл. 19, ал. 2 от Правилника за
    прилагане на Закона за семейните помощи за деца. Осъжда …“: the ППЗСПД (Закон за семейни
    помощи за деца). Never a law of the census by that name."""
    e = {**_entry(), "title": "Правилник за прилагане на Закона за семейни помощи за деца"}
    op = ("Отменя чл. 19, ал. 2 от Правилника за прилагане на Закона за семейните помощи за "
          "деца. Осъжда Министерския съвет да заплати разноски.")  # fmt: skip
    laws = frozenset({"закон за семейни помощи за деца", "закон за x"})
    assert not regs.names_entry(op, e)
    assert regs.names_entry(op, e, laws=laws)
    assert not regs.names_entry(op, e, laws=laws | {"закон за семейните помощи за деца"})
    other = "Правилника за прилагане на Закона за семейните добавки за деца"
    assert not regs.names_entry(other, e, laws=laws)


def test_a_ruling_names_the_act_as_amended() -> None:
    """ВАС Решение № 11553/2023 (ДВ бр. 39/2024): „Отменя чл. 15, ал. 1 от Правилника за
    прилагане на Закона за лова и опазване на дивеча, изменен с Постановление № 29 …“ and „…
    на дивеча в редакцията, изменена с …“."""
    e = {**_entry(), "title": "Правилник за прилагане на Закона за лова и опазване на дивеча"}
    for op in ("Отменя чл. 15, ал. 1 от Правилника за прилагане на Закона за лова и опазване "
               "на дивеча, изменен с Постановление № 29 от 22.02.2023 г.",
               "Отменя изцяло чл. 19, ал. 2 от Правилника за прилагане на Закона за лова и "
               "опазване на дивеча в редакцията, изменена с Постановление № 29"):  # fmt: skip
        assert regs.names_entry(op, e)


def test_an_issue_explained_by_a_decree_for_every_act_of_the_council() -> None:
    """ПМС № 168/2007 (ДВ бр. 62/2007) § 6: „В нормативните актове на Министерския съвет: 1.
    Думите „министърът на земеделието и горите“ … се заменят …“ (data/bulk/regs-blanket.yaml):
    the issue of a decree-adopted act's note is explained, not applied."""
    e = _entry()
    rows = [_mrow(700, "other", "Постановление № 1 от 1 юли 2019 г. за Y", 59, 2019,
                  "2019-07-28")]  # fmt: skip
    mention = {"name": "Правилника за прилагане на Закона за X", "role": "ref",
               "note": "(обн., ДВ, бр. 28 от 2016 г.; изм., бр. 62 от 2017 г.)",
               "issues": [[28, 2016], [62, 2017]], "text": ""}  # fmt: skip
    reads: dict[int, dict[str, Any]] = {700: {"mentions": [mention]}}
    assert regs.index_entry(e, rows, reads)["unresolved"] == ["62/2017"]
    bl = {(62, 2017): [{"idMat": 3999, "act": "ПМС № 168/2017", "evidence": "§ 6"}]}
    x = regs.index_entry(e, rows, reads, blanket=bl)
    assert x["unresolved"] == [] and x["blanket"][0]["issue"] == "62/2017"
    assert [a["idMat"] for a in x["amendments"]] == []
    # a правилник not adopted by a decree of the Council: not explained
    y = regs.index_entry({**e, "adoptedBy": None}, rows, reads, blanket=bl)
    assert y["unresolved"] == ["62/2017"]


def test_add_regs_builds_a_pravilnik_cut_from_the_issue_pdf(tmp_path: Path) -> None:
    (tmp_path / "registry").mkdir()
    (tmp_path / "registry" / "acts.yaml").write_text(
        yaml.safe_dump({"acts": [{"slug": "zvv", "kind": "zakon", "title": "Закон за ветераните "
                                  "от войните", "short": "ЗВВ"}]}, allow_unicode=True),
        encoding="utf-8",
    )  # fmt: skip
    (tmp_path / "registry" / "consolidation.yaml").write_text("acts: {}\n", encoding="utf-8")
    e = {**_ppzvv(), "amendments": [{"idMat": 500, "idObj": 9, "date": "2007-10-01",
                                     "title": "ПМС", "short": "ПМС 246/2007"}],
         "blanket": [{"issue": "62/2007", "act": "ПМС № 168/2007"}]}  # fmt: skip
    spec = {"idFileAtt": 195489, "sha256": "x", "year": 1999, "number": 75,
            "date": "1999-08-24", "text": "dvpdf/regs/1999-075-pms168.txt"}  # fmt: skip
    am = {**spec, "number": 112, "date": "1999-12-23", "text": "dvpdf/regs/1999-112-pms237.txt"}
    pdf = {e["id"]: {"status": "ok", "base": {"pdf": spec}, "amendments": [
        {"short": "ПМС 237/1999", "act": "Постановление № 237 …", "pdf": am,
         "names": ["Правилника за прилагане на Закона за ветераните от войните"]}]}}  # fmt: skip
    held = {**_ppzvv(), "id": "held", "short": "ППЗП"}
    pdf["held"] = {"status": "held", "reason": "amending issues before 2003 not read: бр. 42/2001"}
    added, passed = dryrun.add_regs(tmp_path, [e, held], law_slugs={e["basis"]: "zvv"},
                                    as_of="2026-12-19", pdf=pdf)  # fmt: skip
    assert [a["slug"] for a in added] == ["ppzvv"]
    assert passed[0]["reason"].endswith("amending issues before 2003 not read: бр. 42/2001")
    reg = yaml.safe_load((tmp_path / "registry" / "acts.yaml").read_text("utf-8"))["acts"]
    assert reg[-1]["promulgated"]["evidence"].startswith("ДВ issue PDF idFileAtt=195489")
    rec = yaml.safe_load((tmp_path / "registry" / "consolidation.yaml").read_text("utf-8"))
    r = rec["acts"]["ppzvv"]
    assert r["base"] == {"pdf": spec}
    assert [a.get("pdf", {}).get("number") or a.get("idMat") for a in r["amendments"]] == [112, 500]
    assert "62/2007" in r["complete"]["evidence"] and "regs-pre2003" in r["complete"]["evidence"]


def test_a_paragraph_cited_at_a_line_break_goes_on_the_line_before() -> None:
    """ДВ бр. 98/2000, ППЗП: „§ 2. Правилникът се приема на основание“ / „§ 12 от преходните и
    заключителните разпоредби на Закона за пътищата.“ is one provision."""
    assert dc.tidy(
        [
            "§ 2. Правилникът се приема на основание",
            "§ 12 от преходните и заключителните разпоредби на Закона за пътищата.",
            "§ 3. Правилникът влиза в сила.",
        ]
    ) == [
        "§ 2. Правилникът се приема на основание § 12 от преходните и заключителните "
        "разпоредби на Закона за пътищата.",
        "§ 3. Правилникът влиза в сила.",
    ]


def test_the_hand_checked_decrees_and_rulings_pass_their_checks() -> None:
    """data/dvpdf/hand: the decrees and ВАС rulings on правилници read from scans (ДВ бр.
    61/2001, ПМС № 169/2001; бр. 73/2001, ВАС Решение № 6288/2001, both on the ППЗВВ)."""
    from murtvi.bulk.pre2003 import hand_texts

    hand = Path(__file__).resolve().parents[2] / "data" / "dvpdf" / "hand"
    mats = {m.act: m for hs in hand_texts(hand).values() for m in dc.hand_materials(hs)}
    vv = _ppzvv()
    pms = next(m for a, m in mats.items() if a.startswith("Постановление № 169 от 29 юни 2001"))
    assert dc.amends(pms, pms.lines, vv)
    assert dc.check(pms.lines, amending=True, signed=pms.signed) == []
    vas = next(m for a, m in mats.items() if a.startswith("Решение № 6288"))
    assert vas.kind == "ks" and dc.amends(vas, vas.lines, vv)
    assert dc.check(vas.lines, amending=True, signed=vas.signed, kind="ks") == []


def test_an_issue_explained_without_being_applied() -> None:
    """data/bulk/regs-pre2003-explained.yaml: ДВ бр. 100/2000 corrects words of чл. 15 of the
    ППЗСП that ПМС № 183/2002 replaced whole; the cutter does not read that issue."""
    from murtvi.bulk.pre2003 import IssuePdf

    class Reader:
        def __init__(self) -> None:
            self.hand: dict[str, Any] = {}
            self.pdfs: dict[Any, Any] = {}

        def issue(self, n: int, y: int) -> IssuePdf:
            assert (n, y) == (75, 1999), "only the base is read"
            return IssuePdf(n, y, "1999-08-24", 1, 2, "x", text_layer=True)

        def variants(self, ip: IssuePdf) -> int:
            return 1

        def _get(self, ip: IssuePdf, v: int) -> tuple[list[str], set[str], list[Any]]:
            raw = _raw(ISSUE)
            return raw, vocabulary(raw), []

    why = {"issue": "100/2000", "material": "Поправка", "why": "superseded"}
    c = dc.Cutter(Reader(), {"ППЗВВ": [why]})  # type: ignore[arg-type]
    r = c.build({**_ppzvv(), "noteIssues": [[75, 1999], [100, 2000]]})
    assert r.status == "ok" and r.explained == [why] and r.amendments == []


def test_every_hand_checked_decree_passes_its_checks() -> None:
    from murtvi.bulk.pre2003 import hand_texts

    hand = Path(__file__).resolve().parents[2] / "data" / "dvpdf" / "hand"
    mats = [m for hs in hand_texts(hand).values() for m in dc.hand_materials(hs)]
    assert len(mats) >= 4
    for m in mats:
        assert dc.check(m.lines, amending=True, signed=m.signed, kind=m.kind) == [], m.act


def test_an_articles_number_is_not_a_paragraph_sign_read_as_a_digit() -> None:
    """ДВ бр. 42/2001, ПМС № 101/2001 on the ППЗП: after „§ 7. Създава се глава шеста:“ the
    new „Чл. 58. Дейностите …“ is an article; „5“ is no § sign read as a digit there."""
    from murtvi.amend.ocr import repair

    lines = ["§ 7. Създава се глава шеста:", "„Чл. 57. Дейностите се финансират.",
             "Чл. 58. Дейностите, свързани с изграждането, се финансират.“",
             "58. Постановлението влиза в сила."]  # fmt: skip
    assert repair(lines) == [*lines[:3], "§ 8. Постановлението влиза в сила."]


def test_a_chapter_created_with_its_title_alone() -> None:
    """ДВ бр. 53/2012, ПМС № 142/2012 on the ППЗВВ: „§ 3. Създава се глава единадесета с
    наименование:“ / „„ПРАВО НА ЕДНОКРАТНА ЦЕЛЕВА ПОМОЩ …“.“, then „§ 4. Създава се чл. 22:“."""
    from murtvi.export.build import consolidate_sources
    from tests.test_failed_steps import TITLE, src

    base = ["ЗАКОН", "за примерните препратки", "Глава първа", "ОБЩИ ПОЛОЖЕНИЯ",
            "Чл. 1. Законът урежда реда.", "Глава втора", "ПОМОЩИ",
            "Чл. 2. Помощта е месечна.",
            "Законът е приет от ХХХVIII Народно събрание на 27 ноември 1997 г."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "§ 1. Създава се глава трета с наименование:",
           "„ПРАВО НА ЕДНОКРАТНА ЦЕЛЕВА ПОМОЩ ЗА ПОГРЕБЕНИЕ“.",
           "§ 2. Създава се чл. 3:", "„Чл. 3. Помощта за погребение е 500 лв.“",
           "Законът е приет от 38-о Народно събрание на 15 декември 1998 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 117, "1997-12-10"), base),
        amendments=[(src("zid-1998", 153, "1998-12-30", "Закон за изменение и допълнение на "
                         "Закона за примерните препратки"), zid)],
    )  # fmt: skip
    live = {s: x[-1].node for s, x in c.history.versions.items() if x[-1].node is not None}
    assert "glava-3" in live
    assert live["chl-3"].text == "Помощта за погребение е 500 лв."
    assert all(s["ok"] for s in c.step_log())


def test_new_text_opened_with_a_curly_quote() -> None:
    """ДВ бр. 37/2008, ПМС № 62/2008, § 7 on the ППЗВВ: „1. Алинея 1 се изменя така:“ /
    „“(1) Пътуването на ветераните …”“, the opening quote as the HTML of 2008 sets it."""
    from murtvi.amend.instructions import split_instructions

    (sec,) = split_instructions([
        "§ 7. В чл. 12 се правят следните изменения:", "1. Алинея 1 се изменя така:",
        "“(1) Пътуването се извършва срещу карта.”",
        "2. В ал. 2 думата “местоживеене” се заменя с “постоянен адрес”.",
    ])  # fmt: skip
    one, two = sec.children
    assert one.payload == ["„(1) Пътуването се извършва срещу карта.”"]
    assert two.text.startswith("В ал. 2 думата") and two.payload == []


def test_words_replaced_in_two_annexes_at_once() -> None:
    """ДВ бр. 112/1999, ПМС № 237/1999, § 6, т. 3 on the ППЗВВ: „В приложение № 1 към чл. 4,
    ал. 1 и в приложение № 2 към чл. 4, ал. 1 думите „…“ се заменят с „…“"."""
    from murtvi.parse.amending import _Ctx, classify_text

    ops, _ = classify_text(
        "В приложение № 1 към чл. 4, ал. 1 и в приложение № 2 към чл. 4, ал. 1 думите "
        "„Министерство на отбраната“ се заменят с „Главно управление на архивите“.",
        _Ctx(),
    )
    assert [(o.kind, [[(x.t, x.n) for x in t] for t in o.targets]) for o in ops] == [
        ("replace-words", [[("annex", 1)]]),
        ("replace-words", [[("annex", 2)]]),
    ]


def test_sections_of_no_chapter_named_and_the_zone_replaced_whole() -> None:
    """ДВ бр. 18/2006, ПМС № 31/2006 on the ППЗП: „§ 31. Раздели VI, VII и VIII се отменят.“
    (раздели of глава шеста, the one глава that has them) and „§ 32. Допълнителната
    разпоредба се изменя така:“ / „„Допълнителна разпоредба“ / „§ 1. По смисъла …“."""
    from murtvi.export.build import consolidate_sources
    from tests.test_failed_steps import TITLE, src

    base = ["ЗАКОН", "за примерните препратки", "Глава първа", "ОБЩИ ПОЛОЖЕНИЯ",
            "Чл. 1. Законът урежда реда.", "Глава втора", "ФИНАНСИРАНЕ", "Раздел I", "Общи",
            "Чл. 2. Финансирането е годишно.", "Раздел II", "Бюджет",
            "Чл. 3. Бюджетът е на агенцията.", "Раздел III", "Контрол",
            "Чл. 4. Контролът е на министъра.", "ДОПЪЛНИТЕЛНА РАЗПОРЕДБА",
            "§ 1. „Съоръжение“ е шахта.", "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 2. Законът влиза в сила.",
            "Законът е приет от ХХХVIII Народно събрание на 27 ноември 1997 г."]  # fmt: skip
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "§ 1. Раздели II и III се отменят.",
           "§ 2. Допълнителната разпоредба се изменя така:", "„Допълнителна разпоредба",
           "§ 1. По смисъла на закона:", "1. „Съоръжение“ е шахта.",
           "2. „Връзка“ е платно.“",
           "Законът е приет от 38-о Народно събрание на 15 декември 1998 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 117, "1997-12-10"), base),
        amendments=[(src("zid-1998", 153, "1998-12-30", "Закон за изменение и допълнение на "
                         "Закона за примерните препратки"), zid)],
    )  # fmt: skip
    live = {s: x[-1].node for s, x in c.history.versions.items() if x[-1].node is not None}
    assert all(s["ok"] for s in c.step_log()), [s for s in c.step_log() if not s["ok"]]
    v = c.history.versions
    assert v["chl-2"][-1].status != "repealed"
    assert v["chl-3"][-1].status == "repealed" and v["chl-4"][-1].status == "repealed"
    pts = [k for k in live if k == "dr/par-1/t-2"]
    assert pts and live[pts[0]].text == "„Връзка“ е платно."
