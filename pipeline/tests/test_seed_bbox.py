# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Seeds printed by Word to PDF, read from ``pdftotext -bbox-layout`` (ТЗ, МИИ, #13).

The lines below are the boxes of real lines of the МИИ print of the Търговски закон
(mi.government.bg, through ДВ бр. 69/2026), shortened."""

from __future__ import annotations

import re

from murtvi.parse.seed import apis_pdf_bbox_text, read_seed
from murtvi.parse.structure import parse_structure

BODY, BIG = 13.3, 19.9
RIGHT = 538.6


def _line(x0: float, x1: float, h: float, text: str, *, sup: str | None = None) -> str:
    words = []
    x = x0
    for w in text.split(" "):
        words.append(f'<word xMin="{x:.3f}" yMin="100.000" xMax="{x + 6 * len(w):.3f}" '
                     f'yMax="{100 + h:.3f}">{w}</word>')  # fmt: skip
        x += 6 * len(w) + 4
        if sup is not None and w == text.split(" ")[1]:
            # a raised digit touching the word before it ("260и" + "1")
            end = x - 4
            words.append(f'<word xMin="{end + 0.07:.3f}" yMin="100.600" xMax="{end + 4:.3f}" '
                         f'yMax="{100 + h * 0.55:.3f}">{sup}</word>')  # fmt: skip
    return (f'<line xMin="{x0}" yMin="100.000" xMax="{x1}" yMax="{100 + h:.3f}">'
            + "".join(words) + "</line>")  # fmt: skip


def _page(*lines: str) -> str:
    """A page whose lines sit on their own baselines, 20 pt apart."""
    out = []
    for k, line in enumerate(lines):
        shift = 20.0 * k

        def move(m: re.Match[str], shift: float = shift) -> str:
            return f'y{m.group(1)}="{float(m.group(2)) + shift:.3f}"'

        out.append(re.sub(r'y(Min|Max)="([\d.]+)"', move, line) if 'yMin="100.' in line else line)
    return '<page width="595" height="842"><flow><block>' + "".join(out) + "</block></flow></page>"


FURNITURE = (
    _line(82.6, 228.3, 10.9, "Информационна система АПИС"),
    _line(82.6, 157.4, 9.2, "https://web.apis.bg"),
    _line(485.5, 538.7, 11.0, "стр. 2 от 247"),
)

XHTML = (
    "<doc>"
    + _page(
        _line(206.4, 388.8, BIG, "ТЪРГОВСКИ ЗАКОН"),
        _line(
            56.6,
            RIGHT,
            BODY,
            "Обн., ДВ, бр. 48 от 18.06.1991 г., в сила от 1.07.1991 г., изм., бр. 25 от",
        ),
        _line(56.6, 300.0, BODY, "27.03.1992 г., бр. 69 от 31.07.2026 г., в сила от 2.04.2027 г."),
        _line(
            56.6,
            300.0,
            BODY,
            "(**) (Бел. ред. - относно влизането в сила на измененията на Търговския закон с",
        ),
        _line(56.6, 400.0, BODY, "ДВ, бр. 12 от 13.02.2009 г., виж Параграф единствен)"),
        _line(237.9, 357.4, BIG, "ЧАСТ ПЪРВА"),
        _line(240.4, 354.7, BIG, "ОБЩА ЧАСТ"),
        _line(245.9, 349.1, BIG, "Глава първа"),
        _line(202.4, 392.8, BIG, "ОБЩИ ПОЛОЖЕНИЯ"),
        _line(106.2, 154.0, BODY, "Търговец"),
        _line(
            106.2,
            RIGHT,
            BODY,
            "Чл. 1. (1) (Изм. - ДВ, бр. 83 от 1996 г.) Търговец по смисъла на този закон е",
        ),
        _line(56.6, 505.9, BODY, "всяко лице, което по занятие извършва някоя от следните сделки:"),
        _line(
            56.6,
            RIGHT,
            BODY,
            "1. покупка на стоки или други вещи с цел да ги препродаде в първоначален,",
        ),
        _line(56.6, 133.7, BODY, "обработен вид;"),
        _line(
            56.6,
            RIGHT,
            BODY,
            "2. продажба на стоки от собствено производство, както и всякакви други стоки;",
        ),
        _line(56.6, RIGHT, BODY, "3. покупка на ценни книги, когато срокът е по-"),
        _line(56.6, RIGHT, BODY, "дълъг от срока по чл. 17, ал."),
        *FURNITURE,
    )
    + _page(
        _line(
            56.6,
            RIGHT,
            BODY,
            "1. Това е продължение на т. 3, след думите „по чл. 17, ал.“ на предходния ред и",
        ),
        _line(56.6, 200.0, BODY, "не е точка."),
        _line(56.6, 139.5, BODY, "(2) Търговци са:"),
        _line(56.6, 235.0, BODY, "e) латинско „e“ на мястото на кирилско;"),
        _line(56.6, 441.0, BODY, "Представяне на договора, плана и доклада в търговския регистър"),
        _line(56.6, RIGHT, BODY, "(Загл. изм. - ДВ, бр. 38 от 2006 г., в сила от 1.07.2007 г. -"),
        _line(56.6, 346.0, BODY, "изм., относно влизането в сила, бр. 80 от 2006 г.)"),
        _line(
            106.2,
            RIGHT,
            BODY,
            "Чл. 260и. (Нов – ДВ, бр. 66 от 2023 г.) Общото събрание може да учреди опции.",
        ),
        _line(
            106.2,
            300.0,
            BODY,
            "Чл. 260и . (Нов – ДВ, бр. 66 от 2023 г.) Общото събрание реши.",
            sup="1",
        ),
        _line(258.2, 337.2, BIG, "Подраздел I"),
        _line(167.5, 427.3, BIG, "Общо събрание на акционерите"),
        _line(106.2, 300.0, BODY, "Чл. 221. Общото събрание реши."),
        _line(153.4, 441.7, BIG, "ДОПЪЛНИТЕЛНИ РАЗПОРЕДБИ"),
        _line(182.9, 412.4, BIG, "(Нови - ДВ, бр. 63 от 1994 г.)"),
        _line(106.2, 378.8, BODY, "§ 1. Свързани лица са съпрузите."),
        _line(89.3, 505.8, BIG, "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ"),
        _line(
            106.2, 300.0, BODY, "§ 9. (Предишен § 4 - ДВ, бр. 63 от 1994 г.) Лицата се регистрират."
        ),
        _line(
            106.2,
            300.0,
            BODY,
            "10. (Предишен § 5 - ДВ, бр. 63 от 1994 г.) Уговорките се заместват.",
        ),
        _line(106.2, 365.4, BODY, "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ"),
        _line(56.6, 365.5, BODY, "към Закона за изменение и допълнение на Търговския закон"),
        _line(56.6, 169.0, BODY, "(ДВ, бр. 63 от 1994 г.)"),
        _line(106.2, 300.0, BODY, "§ 7. Този закон отменя глава трета от Указ № 56."),
        *FURNITURE,
    )
    + "</doc>"
)


def test_bbox_lines() -> None:
    lines = apis_pdf_bbox_text(XHTML).splitlines()
    assert lines[0] == "ТЪРГОВСКИ ЗАКОН"
    assert lines[1].startswith("Обн., ДВ, бр. 48") and lines[1].endswith("в сила от 2.04.2027 г.")
    # the editor's note and the page furniture are gone
    assert not any("Бел. ред." in x or "АПИС" in x or x.startswith("стр.") for x in lines)
    assert "ЧАСТ ПЪРВА ОБЩА ЧАСТ" in lines and "Глава първа ОБЩИ ПОЛОЖЕНИЯ" in lines
    assert lines[lines.index("Търговец") + 1].startswith("Чл. 1. (1) (Изм.")
    assert lines[lines.index("Търговец") + 1].endswith("някоя от следните сделки:")
    t1 = "1. покупка на стоки или други вещи с цел да ги препродаде в първоначален, обработен вид;"
    assert t1 in lines
    # a full line that ends a sentence, then a point
    assert any(x.startswith("2. продажба") for x in lines)
    # "по-" at the end of a line keeps its hyphen; "ал." + "1. …" is not a new point
    t3 = next(x for x in lines if x.startswith("3. покупка"))
    assert "по-дълъг от срока по чл. 17, ал. 1. Това е продължение" in t3
    assert t3.endswith("не е точка.")
    assert "(2) Търговци са:" in lines
    assert "e) латинско „e“ на мястото на кирилско;" in lines
    # an article heading after a short line, with its own note on the next lines
    head = next(x for x in lines if x.startswith("Представяне на договора"))
    assert head.endswith("бр. 80 от 2006 г.)")
    assert any(x.startswith("Чл. 260и¹. (Нов") for x in lines)
    assert "Подраздел I Общо събрание на акционерите" in lines
    assert "ДОПЪЛНИТЕЛНИ РАЗПОРЕДБИ (Нови - ДВ, бр. 63 от 1994 г.)" in lines
    # an indented "10." in a zone is a § whose sign the print lost
    assert any(x.startswith("§ 10. (Предишен § 5") for x in lines)
    foreign = (
        "ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ РАЗПОРЕДБИ към Закона за изменение и допълнение на "
        "Търговския закон"
    )
    assert foreign in lines


def test_bbox_seed_structure() -> None:
    doc = read_seed(apis_pdf_bbox_text(XHTML), type_word="ЗАКОН")
    assert doc.dropped > 0  # the amending act's own ПЗР is cut
    assert [(d.number, d.year) for d in doc.history] == [(48, 1991), (25, 1992), (69, 2026)]
    act = next(a for a in parse_structure(doc.lines) if not a.amending)
    slugs = [u.slug for u in act.units]
    assert "chast-1" in slugs and "glava-1" in slugs
    assert "chl-1/al-1/t-3" in slugs and "chl-1/al-1/t-4" not in slugs
    assert {"chl-260i", "chl-260i1"} <= set(slugs)
    # the subsection heading is not text of the article before it
    art = next(u for u in act.units if u.slug == "chl-260i1")
    assert "Подраздел" not in " ".join(art.text_lines)
    assert any(u.slug.endswith("par-10") for u in act.units)


def test_subsection_heading_on_two_lines() -> None:
    # ДОПК (НАП's seed): "Подраздел II." and its title on lines of their own
    lines = [
        "КОДЕКС",
        "Чл. 142г. (1) Текст.",
        "(3) Изпълнителният директор публикува списък.",
        "Подраздел II.",
        "Процедури за комплексна проверка",
        "Общи правила за комплексна проверка",
        "Чл. 142д. (1) Друг текст.",
    ]
    act = next(a for a in parse_structure(lines) if not a.amending)
    al3 = next(u for u in act.units if u.slug == "chl-142g/al-3")
    assert " ".join(al3.text_lines) == "Изпълнителният директор публикува списък."
    art = next(u for u in act.units if u.slug == "chl-142d")
    assert art.heading == "Общи правила за комплексна проверка"


def _at(y: float, line: str) -> str:
    """The same line on baseline y (its words too)."""
    return re.sub(
        r'y(Min|Max)="([\d.]+)"',
        lambda m: f'y{m.group(1)}="{float(m.group(2)) - 100 + y:.3f}"',
        line,
    )


def test_bbox_ciela_layout() -> None:
    # МРРБ's ЗУТ (a Ciela print): every provision is indented, a point too
    src = 'Източник: Правно-информационни системи "Сиела"'
    rows = [
        (132.1, 462.9, 13.4, "ЗАКОН ЗА УСТРОЙСТВО НА ТЕРИТОРИЯТА"),
        (
            36.0,
            559.0,
            10.9,
            "Обн. ДВ. бр.1 от 2 януари 2001г., изм. ДВ. бр.41 от 24 април 2001г., изм.",
        ),
        (36.0, 124.1, 10.7, "ДВ. бр.99 от 30 октомври 2026г."),
        (36.0, 260.8, 9.1, src),
        (504.9, 559.0, 9.1, "07.12.2026 г."),
        (262.3, 332.7, 11.6, "Част първа."),
        (136.9, 458.1, 11.6, "ОСНОВИ НА УСТРОЙСТВОТО НА ТЕРИТОРИЯТА"),
        (93.8, 558.8, 10.9, "Чл. 1. (1) Територията на Република България е национално"),
        (36.0, 559.0, 10.9, "богатство и се урежда със закон, който определя ограниченията по"),
        (36.0, 185.3, 10.9, "т. 2 и 3:"),
        (93.8, 300.0, 10.9, "1. първо;"),
        (93.8, 300.0, 10.9, "2. второ."),
        (93.8, 110.0, 10.9, "(2)"),
        (121.6, 559.0, 10.9, "Разделен ред"),  # the same printed line, split by pdftotext
        (93.8, 300.0, 10.9, "§ 31. Законът влиза в сила от 31 март 2001 г."),
        (36.0, 200.0, 10.9, "-------------------------"),
        (93.8, 300.0, 10.9, "Законът е приет от ХХХVIII Народно събрание."),
    ]
    out, y = [], 100.0
    for x0, x1, h, text in rows:
        if text != "Разделен ред":
            y += 20
        out.append(_at(y, _line(x0, x1, h, text)))
    lines = apis_pdf_bbox_text("<doc>" + _page(*out) + "</doc>").splitlines()
    assert not any("Сиела" in x or x == "07.12.2026 г." or x.startswith("---") for x in lines)
    assert "Част първа. ОСНОВИ НА УСТРОЙСТВОТО НА ТЕРИТОРИЯТА" in lines
    art = next(x for x in lines if x.startswith("Чл. 1."))
    assert art.endswith("ограниченията по т. 2 и 3:")  # "т. 2 и 3:" is no point
    assert "1. първо;" in lines and "2. второ." in lines
    assert "(2) Разделен ред" in lines


def test_lead_in_force_note_before_al_1() -> None:
    text = (
        "Обн. ДВ. бр.1 от 2 януари 2001г.\n"
        "Преходни разпоредби\n"
        "§ 17. (В сила от 02.01.2001 г.) (1) С решение строежите се запазват.\n"
        "(2) Временните строежи по ал. 1 получават траен статут.\n"
    )
    doc = read_seed(text, type_word="ЗАКОН")
    act = next(a for a in parse_structure(doc.lines) if not a.amending)
    assert {"pr/par-17/al-1", "pr/par-17/al-2"} <= {u.slug for u in act.units}


def test_bbox_mtsp_layout() -> None:
    # МТСП's print of КСО: articles at 92.3, points indented further, a heading on two
    # indented lines, struck-through words between two rules, the editor's note first
    rows = [
        (180.0, 410.0, 19.4, "КОДЕКС за социално осигуряване"),
        (
            68.9,
            526.6,
            12.9,
            "Обн., ДВ, бр. 110 от 17.12.1999 г., в сила от 1.01.2000 г.; изм., бр. 64",
        ),
        (68.9, 241.5, 12.9, "от 4.08.2000 г., бр. 54 от 4.07.2025 г."),
        (
            92.3,
            526.9,
            12.9,
            "(*) (Бел. ред. - относно влизането в сила на измененията на КСО с ДВ, бр. 34 от",
        ),
        (
            68.9,
            449.1,
            12.9,
            "25.04.2006 г., виж § 56 от преходните и заключителните разпоредби на ЗТР)",
        ),
        (
            92.3,
            507.8,
            12.9,
            "Обезщетение при трудоустрояване поради бременност или кърмене или напреднал",
        ),
        (92.3, 218.8, 12.9, "етап на лечение ин-витро"),
        (92.3, 526.6, 12.9, "Чл. 4. (1) Задължително осигурени са:"),
        (97.0, 300.0, 12.9, "1. работниците;"),
        (
            97.0,
            467.6,
            12.9,
            "3. (обявена за противоконституционна от КС на РБ - ДВ, бр. 55 от 2000 г.)",
        ),
        (92.3, 466.1, 12.9, "————————————————————————————————"),
        (92.3, 417.4, 12.9, "докторантите, ако не са осигурени за пенсия на друго основание;"),
        (92.3, 466.1, 12.9, "————————————————————————————————"),
        (97.0, 300.0, 12.9, "4. земеделските стопани."),
        (184.8, 410.7, 19.4, "Допълнителни разпоредби"),
        (92.3, 300.0, 12.9, "§ 1. (1) По смисъла на този кодекс:"),
        (97.0, 300.0, 12.9, "14. „Детски заведения“ са заведенията."),
        (68.9, 526.6, 12.9, "(2) Това е алинея, отпечатана в ляво, след къс ред."),
    ]
    out, y = [], 100.0
    for x0, x1, h, text in rows:
        y += 20
        out.append(_at(y, _line(x0, x1, h, text)))
    lines = apis_pdf_bbox_text("<doc>" + _page(*out) + "</doc>").splitlines()
    assert not any("Бел. ред." in x or "ЗТР)" in x for x in lines)
    assert (
        "Обезщетение при трудоустрояване поради бременност или кърмене или напреднал "
        "етап на лечение ин-витро" in lines
    )
    assert any(x.startswith("3. (обявена") and x.endswith("друго основание;") for x in lines)
    assert not any(x.startswith("—") for x in lines)
    assert any(x.startswith("14. ") for x in lines)  # a point, not "§ 14."


def test_stop_after_a_repealed_designator() -> None:
    # "(2) (Отм. - ДВ, бр. 12 от 2007 г.)." (Конституция чл. 132): a repealed алинея, no text
    text = (
        "Обн., ДВ, бр. 110 от 17.12.1999 г., изм., бр. 67 от 29.07.2003 г.\n"
        "Чл. 139. (1) Осигуряването дава право на пенсия.\n"
        "(2) (Отм. - ДВ, бр. 67 от 2003 г.).\n"
        "3. (отм. - ДВ, бр. 67 от 2003 г.);\n"
    )
    doc = read_seed(text, type_word="КОДЕКС")
    assert doc.lines[2].startswith("(2) ") and doc.lines[2].endswith("⟨отм.⟩")
    assert doc.lines[3].startswith("3. ") and doc.lines[3].endswith("⟨отм.⟩")


def test_bbox_mtsp_ragged_page() -> None:
    # КСО ПЗР § 4 (МТСП): a page set ragged right, first-line indent 4.7 pt; "глава осма."
    # continues the sentence and is no chapter heading
    rows = [
        (92.3, 526.6, 12.9, "Чл. 1. (1) Текст на член с достатъчно дълъг ред, за да е пълен ред."),
        (97.0, 300.0, 12.9, "1. точка;"),
        (73.6, 469.2, 12.9, "(9) Сумите по ал. 2, 3 и 4 се"),
        (68.9, 503.6, 12.9, "възстановяват и могат да се обжалват по реда на"),
        (68.9, 124.8, 12.9, "глава осма."),
        (73.9, 506.5, 12.9, "§ 5. Нов параграф."),
    ]
    out, y = [], 100.0
    for x0, x1, h, text in rows:
        y += 20
        out.append(_at(y, _line(x0, x1, h, text)))
    lines = apis_pdf_bbox_text("<doc>" + _page(*out) + "</doc>").splitlines()
    assert any(x.endswith("по реда на глава осма.") for x in lines)
    assert "§ 5. Нов параграф." in lines
