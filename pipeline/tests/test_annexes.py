# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Annexes (приложения) as units (#32), each rule with the ДВ wording that called for it."""

from __future__ import annotations

from murtvi.amend.engine import ActState, Change, apply_group, order_key
from murtvi.certify.lean import lean_seg, seg_key
from murtvi.export.build import consolidate_sources
from murtvi.legal.paths import format_path, parse_heading, parse_path, parse_slug, path_slug
from murtvi.model import DvIssue, Segment
from murtvi.parse.amending import _Ctx, classify_act, classify_text
from murtvi.parse.structure import parse_structure
from murtvi.refs.extract import extract_refs
from murtvi.refs.registry import load_registry
from murtvi.timeline import Source

TITLE = (
    "Закон за защита на лицата, подаващи сигнали или публично оповестяващи информация за нарушения"
)
ZID = f"Закон за изменение и допълнение на {TITLE.replace('Закон ', 'Закона ', 1)}"

#: ЗЗЛПСПОИН (ДВ бр. 11/2023): the end of the act and its sole annex, part I, раздели А, Б
#: and К (some букви left out: Б has а) – х), К has а) – в)), and the start of part II
ZZL = [
    "ЗАКОН",
    "за защита на лицата, подаващи сигнали или публично оповестяващи информация за нарушения",
    "Чл. 3. (1) Този закон се прилага за сигнали или публично оповестяване на информация за:",
    "ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ",
    "§ 10. Законът влиза в сила три месеца след обнародването му в „Държавен вестник“.",
    "Законът е приет от 48-ото Народно събрание на 27 януари 2023 г. и е подпечатан с "
    "официалния печат на Народното събрание.",
    "Председател на Народното събрание: Вежди Рашидов",
    "Приложение към чл. 3, ал. 1 и 3",
    "Част I",
    "A. Член 3, ал. 1, т. 1, буква „а“ – обществени поръчки:",
    "1. Правила за възлагането на обществени поръчки и на договори за концесия, за "
    "възлагането на договори в областта на отбраната и сигурността и за възлагането на "
    "договори от субекти, извършващи дейност в секторите на водата, енергетиката, транспорта "
    "и пощенските услуги, и всякакви други договори, както е посочено във:",
    "а) Директива 2014/23/ЕС на Европейския парламент и на Съвета от 26 февруари 2014 г. за "
    "възлагане на договори за концесия (ОВ, L 94, 28.3.2014 г., стр. 1);",
    "б) Директива 2014/24/ЕС на Европейския парламент и на Съвета от 26 февруари 2014 г. за "
    "обществените поръчки и за отмяна на Директива 2004/18/ЕО (ОВ, L 94, 28.3.2014 г., "
    "стр. 65);",
    "Б. Член 3, ал. 1, т. 1, буква „б“ – финансови услуги, продукти и пазари и "
    "предотвратяване на изпирането на пари и финансирането на тероризма:",
    "Правила за установяване на регулаторна и надзорна рамка и защита на потребителите и "
    "инвеститорите в областта на финансовите услуги на Съюза и капиталовите пазари, … както е "
    "посочено във:",
    "а) Директива 2009/110/ЕО на Европейския парламент и на Съвета от 16 септември 2009 г. "
    "относно предприемането, упражняването и пруденциалния надзор на дейността на "
    "институциите за електронни пари и за изменение на директиви 2005/60/ЕО и 2006/48/ЕО, и "
    "за отмяна на Директива 2000/46/ЕО (ОВ, L 267, 10.10.2009 г., стр. 7);",
    "х) Регламент (ЕС) 2020/1503 на Европейския парламент и на Съвета от 7 октомври 2020 г. "
    "относно европейските доставчици на услуги за колективно финансиране за бизнеса и за "
    "изменение на Регламент (ЕС) 2017/1129 и на Директива (ЕС) 2019/1937 (OB, L 347, "
    "20.10.2020 г., стр. 1).",
    "К. Член 3, ал. 1, т. 1, буква „к“ – защита на неприкосновеността на личния живот и "
    "личните данни и сигурност на мрежите и информационните системи:",
    "а) Директива 2002/58/ЕО на Европейския парламент и на Съвета от 12 юли 2002 г. …;",
    "в) Директива (ЕС) 2016/1148 на Европейския парламент и на Съвета от 6 юли 2016 г. "
    "относно мерки за високо общо ниво на сигурност на мрежите и информационните системи в "
    "Съюза (ОВ, L 194, 19.7.2016 г., стр. 1).",
    "Част II",
    "Член 3, ал. 3 се отнася до актове на Европейския съюз в областта на:",
    "A. Финансови услуги, продукти и пазари и предотвратяване на изпирането на пари и "
    "финансирането на тероризма:",
    "1. Финансови услуги:",
    "а) Директива 2009/65/ЕО на Европейския парламент и на Съвета от 13 юли 2009 г. …;",
    "597",
]

#: ДВ бр. 88/2023, § 30 (ЗИД на ЗЗЛПСПОИН), "бувка" as ДВ prints it
Z88 = [
    "ЗАКОН",
    "за изменение и допълнение на Закона за защита на лицата, подаващи сигнали или публично "
    "оповестяващи информация за нарушения",
    "§ 30. В приложението към закона в част I се правят следните допълнения:",
    "1. В раздел „Б“ се създава буква „ц“:",
    "„ц) Регламент (ЕС) 2023/1114 на Европейския парламент и на Съвета от 31 май 2023 г. "
    "относно пазарите на криптоактиви и за изменение на регламенти (ЕС) № 1093/2010 и (ЕС) "
    "№ 1095/2010 и на директиви 2013/36/ЕС и (ЕС) 2019/1937 (ОВ, L 150/40 от 9 юни 2023 г.)“.",
    "2. В раздел „К“ се създава бувка „г“:",
    "„г) Регламент (ЕС) 2022/1925 на Европейския парламент и на Съвета от 14 септември 2022 г. "
    "относно достъпни и справедливи пазари в цифровия сектор и за изменение на директиви (ЕС) "
    "2019/1937 и (ЕС) 2020/1828 (Акт за цифровите пазари) (ОВ, L 265/1 от 12 октомври "
    "2022 г.)“.",
    "Законът е приет от 49-ото Народно събрание на 5 октомври 2023 г. и е подпечатан с "
    "официалния печат на Народното събрание.",
]


def src(sid: str, number: int, date: str, title: str = TITLE) -> Source:
    return Source(id=sid, title=title, short="ЗЗЛПСПОИН", dv=DvIssue(year=int(date[:4]),
                  number=number, date=date), url="u", sha256="", id_mat=0)  # fmt: skip


def test_the_annex_is_a_unit_with_its_parts_sections_points_and_letters() -> None:
    act = parse_structure(ZZL)[0]
    units = {u.slug: u for u in act.units}
    annex = units["pril"]
    assert annex.label == "Приложение" and annex.heading == "към чл. 3, ал. 1 и 3"
    assert [u.slug for u in act.units if u.slug.startswith("pril")] == [
        "pril",
        "pril/chast-1",
        "pril/chast-1/razdel-a",  # "A." in Latin, раздел „А“
        "pril/chast-1/razdel-a/t-1",
        "pril/chast-1/razdel-a/t-1/b-a",
        "pril/chast-1/razdel-a/t-1/b-b",
        "pril/chast-1/razdel-b",
        "pril/chast-1/razdel-b/b-a",
        "pril/chast-1/razdel-b/b-h",
        "pril/chast-1/razdel-k",
        "pril/chast-1/razdel-k/b-a",
        "pril/chast-1/razdel-k/b-v",
        "pril/chast-2",
        "pril/chast-2/razdel-a",
        "pril/chast-2/razdel-a/t-1",
        "pril/chast-2/razdel-a/t-1/b-a",
    ]
    b = units["pril/chast-1/razdel-b"]
    assert b.label == "Приложение, част първа, раздел „Б“"
    assert b.heading is not None and b.heading.startswith("Член 3, ал. 1, т. 1, буква „б“")
    assert b.text.startswith("Правила за установяване на регулаторна и надзорна рамка")
    assert units["pril/chast-2"].text.startswith("Член 3, ал. 3 се отнася до актове")
    assert units["pril/chast-1/razdel-b/b-h"].parent == "pril/chast-1/razdel-b"
    # the number ДВ gives the material ("597") is no text of the last буква
    assert units["pril/chast-2/razdel-a/t-1/b-a"].text.endswith("…;")
    assert act.closing[-1] == "597"


def test_annex_paths_round_trip() -> None:
    for slug, label in [
        ("pril/chast-1/razdel-b/b-ts", "Приложение, част първа, раздел „Б“, б. „ц“"),
        ("pril-20/t-3", "Приложение № 20, т. 3"),
        ("pril-5a", "Приложение № 5а"),
    ]:
        path = parse_slug(slug)
        assert path_slug(path) == slug and format_path(path) == label
        assert parse_path(label) == path
    assert parse_heading("раздел „Б“ се създава буква „ц“:") == (
        Segment(t="section", n=0, s=2),
        "се създава буква „ц“:",
    )
    # an annex follows the act's last zone; the kernel writes it `.annex n s`
    assert order_key(parse_slug("zr/par-10")) < order_key(parse_slug("pril"))
    assert lean_seg(seg_key(Segment(t="annex", n=0))) == ".annex 0 0"
    assert lean_seg(seg_key(Segment(t="section", n=0, s=2))) == ".section 0 2"


def test_zzlpspoin_new_letters_go_into_the_sections_of_the_annex() -> None:
    """ДВ бр. 88/2023, § 30: "В приложението към закона в част I …" names the sole annex
    and its част I; "В раздел „Б“ се създава буква „ц“" and "В раздел „К“ се създава бувка
    „г“" (sic) add the new букви to those раздели."""
    zid = next(a for a in parse_structure(Z88) if a.amending)
    ops = classify_act(zid)
    assert [(o.kind, [path_slug(t) for t in o.targets]) for o in ops] == [
        ("insert", ["pril/chast-1/razdel-b/b-ts"]),
        ("insert", ["pril/chast-1/razdel-k/b-g"]),
    ]
    c = consolidate_sources(
        slug="zzlpspoin", short="ЗЗЛПСПОИН", title=TITLE, kind="zakon",
        base=(src("zzlpspoin", 11, "2023-02-02"), ZZL),
        amendments=[(src("zid-zzlpspoin-2023-88", 88, "2023-10-20", ZID), Z88)],
    )  # fmt: skip
    assert c.failed == []
    st = c.history.final
    assert st is not None
    ts = st.nodes["pril/chast-1/razdel-b/b-ts"]
    assert ts.text.startswith("Регламент (ЕС) 2023/1114") and ts.parent == "pril/chast-1/razdel-b"
    assert st.nodes["pril/chast-1/razdel-k/b-g"].text.startswith("Регламент (ЕС) 2022/1925")
    order = [n.slug for n in st.ordered()]
    i = order.index("pril/chast-1/razdel-b/b-ts")
    assert order[i - 1 : i + 2] == [
        "pril/chast-1/razdel-b/b-h",
        "pril/chast-1/razdel-b/b-ts",
        "pril/chast-1/razdel-k",
    ]


def _zop_state() -> ActState:
    """ЗОП (ДВ бр. 13/2016): приложения № 10 and № 20, shortened."""
    act = parse_structure([
        "ЗАКОН", "за обществените поръчки", "Чл. 1. Текст.",
        "Законът е приет от 43-то Народно събрание на 4 февруари 2016 г.",
        "Приложение № 10 към чл. 115",
        "СПИСЪК НА КОНВЕНЦИИТЕ В СОЦИАЛНАТА ОБЛАСТ И В ОБЛАСТТА НА ОКОЛНАТА СРЕДА",
        "1. Конвенция № 87 за синдикалната свобода и закрилата на правото на синдикално "
        "организиране.",
        "Приложение № 20 към чл. 187, ал. 1",
        "ИНФОРМАЦИЯ, КОЯТО НАЙ-МАЛКО ТРЯБВА ДА СЪДЪРЖА ОБЯВАТА",
        "1. Наименование на възложителя.",
        "2. Обект, предмет и кратко описание на поръчката.",
        "3. Условия, на които следва да отговарят участниците, включително изискванията за "
        "финансови и икономически условия, технически способности и квалификация, когато е "
        "приложимо.",
    ])[0]  # fmt: skip
    return ActState.from_parsed(act, "zop")


def _apply(st: ActState, text: str, payload: list[str] | None = None) -> list[str]:
    ops, _ = classify_text(text, _Ctx(), unit="§ 1", payload=payload or [])
    change = Change("amended", "zid", (Segment(t="sec", n=1),), "§ 1")
    steps = apply_group(st, [(o, change) for o in ops])
    assert all(s.ok for s in steps), [s.reason for s in steps]
    return [t for s in steps for t in s.touched]


def test_zop_annex_point_and_title_are_amended() -> None:
    """ДВ бр. 86/2018 (ЗИД на ЗОП): § 130 "В приложение № 20 към чл. 187, ал. 1 т. 3 се
    изменя така:" (the т. 3 of the annex, not of the ал. 1 it is attached to) and § 128 "В
    приложение № 10 думите „чл. 115“ се заменят с „чл. 72, ал. 4“" (words of its title)."""
    st = _zop_state()
    touched = _apply(st, "В приложение № 20 към чл. 187, ал. 1 т. 3 се изменя така:",
                     ["„3. Критерии за подбор, когато е приложимо.“"])  # fmt: skip
    assert touched == ["pril-20/t-3"]
    assert st.nodes["pril-20/t-3"].text == "Критерии за подбор, когато е приложимо."
    _apply(st, "В приложение № 10 думите „чл. 115“ се заменят с „чл. 72, ал. 4“.")
    assert st.nodes["pril-10"].heading == "към чл. 72, ал. 4"


def test_annex_edits_we_do_not_read_stay_unparsed() -> None:
    """ "В приложение № 4 към чл. 137, т. 3 накрая се добавя нов ред:" (ДВ бр. 108/2007,
    § 35 on ЗКПО) is an edit, not a context; "В приложение № 1 към чл. 32, ал. 1
    наименованието на колона 2 се изменя така: „Код по КН“." (ДВ бр. 14/2022, § 47 on
    ЗДДС) never replaces the whole annex: it names the column (engine round 4), which the
    engine reads as an edit not read where the annex is no table
    (``test_engine_round4.py``)."""
    ops, _ = classify_text("В приложение № 4 към чл. 137, т. 3 накрая се добавя нов ред:",
                           _Ctx(), unit="§ 1")  # fmt: skip
    assert [o.kind for o in ops] == ["unparsed"]
    ops, _ = classify_text(
        "В приложение № 1 към чл. 32, ал. 1 наименованието на колона 2 се изменя така: "
        "„Код по КН“.",
        _Ctx(),
        unit="§ 1",
    )
    assert [(o.kind, [path_slug(x) for x in o.targets]) for o in ops] == [
        ("replace", ["pril-1/kol-2"])
    ]


def test_an_amending_acts_annex_is_no_unit() -> None:
    act = parse_structure([*Z88[:-1], "Приложение към § 30", "1. Текст.", Z88[-1]])[0]
    assert act.amending and not any(u.slug.startswith("pril") for u in act.units)
    assert [x.title for x in act.annexes] == ["Приложение към § 30"]


def test_an_annex_that_is_no_list_is_one_unit() -> None:
    """ЗОП (ДВ бр. 13/2016), приложение № 4: its "ЧАСТ А", "ЧАСТ Б" are no headings we read,
    so the points of част Б would follow those of раздел II of част А, numbered from 1
    again. Not a list: the annex is one unit with all its lines."""
    lines = [
        "ОБЯВЛЕНИЯ НА ПУБЛИЧНИ ВЪЗЛОЖИТЕЛИ",
        "ЧАСТ А",
        "ИНФОРМАЦИЯ, СВЪРЗАНА С ОБЯВЛЕНИЯТА ЗА ПРЕДВАРИТЕЛНА ИНФОРМАЦИЯ",
        "Раздел I",
        "Информация, която най-малко трябва да съдържат обявленията за предварителна информация",
        "1. Наименование, идентификационен номер (ЕИК/БУЛСТАТ), адрес, …",
        "2. Адрес на електронната поща или интернет адрес, …",
        "ЧАСТ Б",
        "ИНФОРМАЦИЯ, КОЯТО НАЙ-МАЛКО ТРЯБВА ДА СЪДЪРЖА ОБЯВЛЕНИЕТО ЗА ОБЩЕСТВЕНА ПОРЪЧКА",
        "1. Наименование, идентификационен номер (ЕИК/БУЛСТАТ), адрес, …",
    ]
    act = parse_structure([
        "ЗАКОН", "за обществените поръчки", "Чл. 1. Текст.",
        "Законът е приет от 43-то Народно събрание на 4 февруари 2016 г.",
        "Приложение № 4 към чл. 23, ал. 5, т. 2, буква „а“", *lines,
    ])[0]  # fmt: skip
    (annex,) = [u for u in act.units if u.slug.startswith("pril")]
    assert annex.slug == "pril-4" and annex.heading == "към чл. 23, ал. 5, т. 2, буква „а“"
    assert annex.text_lines == lines


def test_whole_annexes_are_repealed_by_their_numbers() -> None:
    """ "Приложение № 1 към чл. 100, т. 1 и приложение № 2 към чл. 100, т. 3 и чл. 108, ал.
    2, т. 1 се отменят." (ДВ бр. 69/2008, § 6, т. 5 on ЗКПО): both annexes, not the units
    they are attached to. "Приложение № 1, т. 3" would name a point: not read."""
    text = (
        "Приложение № 1 към чл. 100, т. 1 и приложение № 2 към чл. 100, т. 3 и чл. 108, "
        "ал. 2, т. 1 се отменят."
    )
    ops, _ = classify_text(text, _Ctx(), unit="§ 6")
    assert [(o.kind, [path_slug(t) for t in o.targets]) for o in ops] == [
        ("repeal", ["pril-1", "pril-2"])
    ]
    ops, _ = classify_text("Приложение № 1, т. 3 се отменя.", _Ctx(), unit="§ 6")
    assert [(o.kind, o.note) for o in ops] == [("unparsed", "annex")]
    st = _zop_state()
    _apply(st, "Приложение № 20 към чл. 187, ал. 1 се отменя.")
    assert {n.status for n in st.subtree(parse_slug("pril-20"))} == {"repealed"}
    assert st.nodes["pril-10"].status == "live"


def test_a_bare_point_in_an_annex_is_a_point_of_the_annex() -> None:
    """ППЗОП (ДВ бр. 28/2016), приложение № 1, т. 1: "… увеличена с предвидената от
    възложителя печалба и с всички други разходи по т. 5." names its т. 5, not т. 5 of the
    act; in an annex read as one unit such a point is not cited at all (ЗОП, приложение № 5:
    "т. 6, 9 и 11")."""
    reg = load_registry()
    refs = extract_refs(
        "Цената на договора се определя въз основа на необходимите разходи (себестойността) за "
        "изпълнение на възлаганите дейности, увеличена с предвидената от възложителя печалба и "
        "с всички други разходи по т. 5.",
        act="ppzop", src=parse_slug("pril-1/t-1"), registry=reg, exists=lambda p: True,
    )  # fmt: skip
    assert [(r.act, path_slug(r.path)) for r in refs] == [("ppzop", "pril-1/t-5")]
    refs = extract_refs("информацията по т. 6, 9 и 11", act="zop", src=parse_slug("pril-5"),
                        registry=reg, exists=lambda p: True)  # fmt: skip
    assert refs == []
