# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""murtvi.bulk.regs: titles and texts of подзаконови актове, on lines shaped like ДВ's
(no network), and the wave-1 census entries in data/bulk."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from murtvi.bulk import regs

MC = "Министерски съвет"
MZ = "Министерство на здравеопазването"


def test_classify_decrees() -> None:
    c = regs.classify(MC, "Постановление № 306 от 9 ноември 2020 г. за приемане на Правилник за "
                          "прилагане на Закона за социалните услуги")  # fmt: skip
    assert c is not None
    assert (c.op, c.kind, c.key) == ("base", "правилник за прилагане", ("pms", "306", "2020"))
    c = regs.classify(MC, "Постановление № 257 от 22 юли 2024 г. за изменение и допълнение на "
                          "Правилника за прилагане на Закона за обществените поръчки, приет с "
                          "Постановление № 73 на Министерския съвет от 2016 г.")  # fmt: skip
    assert c is not None
    assert (c.op, c.kind, c.key) == ("amend", "правилник за прилагане", ("pms", "73", "2016"))
    c = regs.classify(MC, "Постановление № 73 от 5 април 2016 г. за приемане на нормативни "
                          "актове на Министерския съвет")  # fmt: skip
    assert c is not None and c.op == "omnibus"
    c = regs.classify(MC, "Постановление № 123 от 29 април 2024 г. за одобряване на допълнителни "
                          "разходи по бюджета на Министерския съвет за 2024 г.")  # fmt: skip
    assert c is not None and c.op == "budget"


def test_classify_ministry_acts() -> None:
    c = regs.classify(MZ, "Наредба № 26 от 17 декември 2002 г. за определяне на списъка на "
                          "заболяванията")  # fmt: skip
    assert c is not None
    assert (c.op, c.kind) == ("base", "наредба")
    assert c.key is not None and c.key[:3] == ("num", "26", "2002")
    c = regs.classify(MZ, "Наредба за изменение и допълнение на Наредба № 47 от 2010 г. за "
                          "организацията, дейността и условията")  # fmt: skip
    assert c is not None
    assert c.op == "amend" and c.key is not None and c.key[:3] == ("num", "47", "2010")
    c = regs.classify(
        "Министерство на финансите",
        "Правилник за изменение и допълнение на "
        "Правилника за прилагане на Закона за данък върху добавената стойност",
    )
    assert c is not None and (c.op, c.kind) == ("amend", "правилник за прилагане")
    assert regs.classify("Народно събрание", "Закон за изменение на Закона за X") is None
    assert regs.classify(MZ, "Споразумение между правителството на Република България и …") is None


PMS_LINES = [
    "ПОСТАНОВЛЕНИЕ № 73 ОТ 5 АПРИЛ 2016 Г.",
    "за приемане на нормативни актове на Министерския съвет",
    "МИНИСТЕРСКИЯТ СЪВЕТ",
    "ПОСТАНОВИ:",
    "Член единствен. Приема Правилник за прилагане на Закона за обществените поръчки.",
    "§ 1. Отменя се Правилникът за прилагане на Закона за обществените поръчки, приет с "
    "Постановление № 150 на Министерския съвет от 2006 г. (обн., ДВ, бр. 53 от 2006 г.; изм. и "
    "доп., бр. 84 от 2007 г. и бр. 100 от 2015 г.).",
    "§ 2. Правилникът се приема на основание § 26, ал. 1 от преходните и заключителните "
    "разпоредби на Закона за обществените поръчки.",
    "§ 3. Отменят се:",
    "1. Наредба № 3 от 2004 г. за реда за водене на регистъра (обн., ДВ, бр. 18 от 2004 г.);",
    "2. Инструкция № 1 от 2005 г. за контрола (обн., ДВ, бр. 5 от 2005 г.).",
    "§ 4. Постановлението влиза в сила от 15 април 2016 г.",
]


def test_read_material() -> None:
    r = regs.read_material(PMS_LINES)
    assert r.adopted == ["Правилник за прилагане на Закона за обществените поръчки"]
    assert r.repealed == [
        ("Правилникът за прилагане на Закона за обществените поръчки, приет с Постановление № 150 "
         "на Министерския съвет от 2006 г.", 53, 2006),
        ("Наредба № 3 от 2004 г. за реда за водене на регистъра", 18, 2004),
        ("Инструкция № 1 от 2005 г. за контрола", 5, 2005),
    ]  # fmt: skip
    assert r.basis == [("§ 26, ал. 1 от преходните и заключителните разпоредби",
                        "Закона за обществените поръчки")]  # fmt: skip


def _row(id_mat: int, number: int, year: int, issuer: str, title: str) -> dict[str, Any]:
    c = regs.classify(issuer, title)
    assert c is not None
    return {"id_mat": id_mat, "id_obj": id_mat, "number": number, "year": year,
            "date": f"{year}-01-{number:02d}", "issuer": issuer, "title": title,
            "op": c.op, "kind": c.kind, "group": c.group, "key": c.key,
            "subject": c.subject}  # fmt: skip


def test_census_repeal_by_text_and_amendments() -> None:
    old = _row(1, 3, 2004, MZ, "Наредба № 3 от 1 януари 2004 г. за реда за водене на регистъра")
    am = _row(2, 5, 2006, MZ, "Наредба за изменение на Наредба № 3 от 2004 г. за реда за водене "
                              "на регистъра")  # fmt: skip
    rep = _row(3, 9, 2010, MC, "Постановление № 9 от 1 януари 2010 г. за приемане на нормативни "
                               "актове на Министерския съвет")  # fmt: skip
    reads = {
        3: {
            "adopted": ["Наредба за регистъра"],
            "repealed": [["Наредба № 3 от 2004 г. за реда за водене на регистъра", 3, 2004]],
        }
    }
    acts = {a.key: a for a in regs.census([old, am, rep], reads)}
    a = acts[tuple(old["key"])]
    assert [x["id_mat"] for x in a.amendments] == [2]
    assert a.repealed_by is not None and a.repealed_by["how"] == "text"
    assert acts[("pms", "9", "2010")].in_force


WAVE1 = Path(__file__).resolve().parents[2] / "data" / "bulk" / "regs-wave1.jsonl"


def test_wave1_entries() -> None:
    """Each wave-1 entry is a правилник за прилагане in force of a law in the census, with
    its ДВ base, and no act twice."""
    laws = {
        json.loads(x)["id"]
        for x in (WAVE1.parent / "in-force.jsonl").read_text("utf-8").splitlines()
        if x
    }
    rows = [json.loads(x) for x in WAVE1.read_text("utf-8").splitlines() if x]
    assert rows
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids))
    for r in rows:
        assert r["kind"] == "pravilnik"
        assert r["title"].startswith("Правилник за прилагане на ")
        assert r["basis"] in laws, r["id"]
        b = r["base"]
        assert b["year"] and b["number"]
        assert b["html"] == (b["year"] >= 2003)
        if b["html"]:
            assert b["idMat"] and b["idObj"]
        for am in r["amendments"]:
            assert am["idMat"] and am["date"] >= (b.get("date") or "")
    by = {r["curated"]: r for r in rows if r.get("curated")}
    assert {"ppzdds", "ppzop"} <= set(by)
    assert by["ppzop"]["base"]["idMat"] == 102518


def test_classify_court_rulings_and_corrections() -> None:
    vas = "Върховен административен съд"
    c = regs.classify(vas, "Решение № 10037 от 1 юли 2019 г. по административно дело № 10108 от "
                           "2017 г.")  # fmt: skip
    assert c is not None and c.op == "vas"
    assert regs.classify(vas, "Съобщение") is None
    c = regs.classify(MC, "Поправка в Постановление № 30 на Министерския съвет от 2019 г. за "
                          "приемане на Наредба за външните експерти (ДВ, бр. 17 от 2019 г.)")  # fmt: skip
    assert c is not None and c.op == "correction"


def test_mentions_in_another_decree() -> None:
    # ПМС № 30/2019 adopts a Наредба; its ПЗР § 2 amends the ППЗОП (ДВ бр. 17/2019)
    lines = [
        "ПОСТАНОВЛЕНИЕ № 30 ОТ 20 ФЕВРУАРИ 2019 Г.",
        "за приемане на Наредба за външните експерти при предварителен контрол на обществени "
        "поръчки",
        "Член единствен. Приема Наредба за външните експерти.",
        "§ 2. В Правилника за прилагане на Закона за обществените поръчки, приет с Постановление "
        "№ 73 на Министерския съвет от 2016 г. (обн., ДВ, бр. 28 от 2016 г.; изм. и доп., бр. 91 "
        "от 2017 г.), се правят следните изменения и допълнения:",
        "§ 5. Отменя се Наредба № 3 от 2004 г. за регистъра (обн., ДВ, бр. 18 от 2004 г.).",
        "§ 6. Съгласно Тарифата за таксите (ДВ, бр. 5 от 2010 г.) се събират такси.",
    ]
    ms = regs.reg_mentions(lines)
    assert [(m["role"], m["issues"]) for m in ms] == [
        ("amend", [(28, 2016), (91, 2017)]),
        ("repeal", [(18, 2004)]),
        ("ref", [(5, 2010)]),
    ]
    assert ms[0]["name"].startswith("Правилника за прилагане на Закона за обществените поръчки, "
                                    "приет с Постановление № 73")  # fmt: skip
    assert regs.ppz_law(ms[0]["name"]) == "закон за обществените поръчки"


def test_ruling_ops() -> None:
    lines = [
        "РЕШЕНИЕ № 10037 ОТ 1 ЮЛИ 2019 Г.",
        "по административно дело № 10108 от 2017 г.",
        "Р Е Ш И :",
        "Отменя разпоредбата на чл. 87а от Правилника за прилагане на Закона за горите.",
        "Отхвърля жалбата в останалата част.",
        "Решението е окончателно.",
    ]
    ops = regs.ruling_ops(lines)
    assert len(ops) == 1 and ops[0].startswith("Отменя разпоредбата на чл. 87а")
    assert "Отхвърля" not in ops[0]
