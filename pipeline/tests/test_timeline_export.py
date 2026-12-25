# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""In-force resolution, per-unit versions, and the export → certify round trip."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from murtvi.certify.run import certify
from murtvi.export.build import (
    build_act,
    build_graph,
    build_index,
    consolidate_sources,
    en_label,
    health,
    validate,
    write_json,
)
from murtvi.legal.paths import parse_slug, path_slug
from murtvi.model import DvIssue, Finding, dump
from murtvi.parse.amending import AmendOp
from murtvi.refs.registry import Registry
from murtvi.timeline import Source, add_months, in_force_date, resolve_in_force

TITLE = "Закон за примерните препратки"


def src(sid: str, number: int, date: str, title: str = TITLE) -> Source:
    return Source(
        id=sid,
        title=title,
        short="ЗПП" if sid == "zpp" else "ЗИД на ЗПП",
        dv=DvIssue(year=int(date[:4]), number=number, date=date),
        url=f"https://dv.parliament.bg/DVWeb/showMaterialDV.jsp?idMat={number}",
        sha256="0" * 64,
        id_mat=number,
    )


# --------------------------------------------------------------------------- timeline


def test_in_force_rules() -> None:
    # ЗНА чл. 40, ал. 1: ДВ бр. 27/27.03.2018 → 31.03.2018
    assert in_force_date("2018-03-27", None, None)[0] == "2018-03-31"
    # "три месеца след обнародването": the term ends on the corresponding date (ЗЗД чл. 60,
    # ал. 2), in force the next day. ДВ бр. 11/02.02.2023 → 03.05.2023; ДВ бр. 32/26.04.2022
    # (ЗИД на ЗСВ) → 27.07.2022, as found by the round-0 reviewers.
    assert in_force_date("2023-02-02", "promulgation+3m", None)[0] == "2023-05-03"
    assert in_force_date("2022-04-26", "promulgation+3m", None)[0] == "2022-07-27"
    assert in_force_date("2024-01-31", "promulgation+1m", None)[0] == "2024-03-01"  # Feb 29 + 1
    assert in_force_date("2023-10-06", "promulgation", None)[0] == "2023-10-06"
    assert in_force_date("2023-10-06", "date", "2024-03-01")[0] == "2024-03-01"
    assert add_months(dt_date("2024-01-31"), 1).isoformat() == "2024-02-29"


def dt_date(s: str):  # type: ignore[no-untyped-def]
    import datetime as dt

    return dt.date.fromisoformat(s)


def test_section_override_beats_whole_act_clause() -> None:
    whole = AmendOp("set-in-force", "§ 79", "", in_force_rule="promulgation")
    nine = AmendOp(
        "set-in-force",
        "§ 79",
        "",
        targets=[parse_slug("par-9")],
        in_force="2024-03-01",
        in_force_rule="date",
    )
    assert resolve_in_force("2023-10-06", [whole, nine], parse_slug("par-9"))[0] == "2024-03-01"
    assert resolve_in_force("2023-10-06", [whole, nine], parse_slug("par-77"))[0] == "2023-10-06"
    assert resolve_in_force("2023-10-06", [], parse_slug("par-1"))[0] == "2023-10-10"


# --------------------------------------------------------------------------- end to end

BASE = [
    "ЗАКОН",
    "за примерните препратки",
    "Чл. 1. (1) Мерките по ал. 2 се прилагат от органа.",
    "(2) Органът е Комисията.",
    "(3) Мерките по ал. 2 се отчитат ежегодно.",
    "Чл. 2. Срокът по чл. 1, ал. 3 е 7 дни.",
    "Чл. 3. Сигнал по чл. 9 не се разглежда.",
    "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
    "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен вестник“.",
    "Законът е приет от 44-тото Народно събрание на 1 януари 2019 г.",
]
ZID = [
    "ЗАКОН",
    "за изменение и допълнение на Закона за примерните препратки",
    "(обн., ДВ, бр. 12 от 2019 г.)",
    "§ 1. В чл. 1 се правят следните изменения:",
    "1. Създава се нова ал. 2:",
    "„(2) Нов текст.“",
    "2. Досегашните ал. 2 и 3 стават съответно ал. 3 и 4.",
    "§ 2. В чл. 2 думите „7 дни“ се заменят с „14 дни“.",
    "§ 3. В чл. 2 думите „несъществуващ текст“ се заменят с „нещо“.",
    "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
    "§ 4. Законът влиза в сила от 1 юли 2023 г.",
    "Законът е приет от 49-ото Народно събрание на 1 юни 2023 г.",
]


@pytest.fixture
def consolidated(registry: Registry):  # type: ignore[no-untyped-def]
    zid_title = "Закон за изменение и допълнение на Закона за примерните препратки"
    return consolidate_sources(
        slug="zpp",
        short="ЗПП",
        title=TITLE,
        kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), BASE),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", zid_title), ZID)],
    )


def test_versions_lineage_and_pending(consolidated) -> None:  # type: ignore[no-untyped-def]
    h = consolidated.history
    assert h.base_in_force == "2019-02-08"
    al2 = h.versions["chl-1/al-2"]
    # base text until the ЗИД takes effect, then the new ал. 2 with a fresh lineage
    assert [(v.start, v.stop, v.status) for v in al2] == [
        ("2019-02-08", "2023-07-01", "live"),
        ("2023-07-01", None, "live"),
    ]
    assert al2[0].node.lineage != al2[1].node.lineage
    al4 = h.versions["chl-1/al-4"]
    assert al4[0].status == "pending" and (al4[0].start, al4[0].stop) == (
        "2023-06-20",
        "2023-07-01",
    )
    assert al4[-1].node.lineage == h.versions["chl-1/al-3"][0].node.lineage
    failed = [s for _, s in h.steps if not s.ok]
    assert len(failed) == 1 and "несъществуващ текст" in (failed[0].reason or "")


def test_export_is_schema_valid_and_kernel_mirror_agrees(
    consolidated,
    registry: Registry,
    tmp_path: Path,  # type: ignore[no-untyped-def]
) -> None:
    act = build_act(consolidated, registry, "2026-12-10")
    doc = dump(act)
    validate(doc, "Act")
    assert act.summary.consolidation == "partial"
    kinds = sorted((f.src.slug, f.tgt.slug, f.kind) for f in act.findings)
    assert kinds == [
        ("chl-1/al-1", "chl-1/al-2", "misdirected"),
        ("chl-1/al-4", "chl-1/al-2", "misdirected"),
        ("chl-2", "chl-1/al-3", "misdirected"),
        ("chl-3", "chl-9", "dangling"),
    ]
    assert all(f.tier == "probable" for f in act.findings)
    chl2 = next(f for f in act.findings if f.src.slug == "chl-2")
    assert "непълни" in chl2.explanation.bg and "partial" in chl2.explanation.en
    assert "Art. 1(4)" in chl2.explanation.en  # where the cited text went
    assert all("Not yet reviewed" in f.explanation.en for f in act.findings)
    assert chl2.brokenSince is not None and chl2.brokenSince.date == "2023-07-01"
    # METHODOLOGY §6: 3 × misdirected 0.8 + 1 × dangling 1.0, all at tier 0.7
    live = act.summary.health.references
    assert act.summary.health.score == round(100 * (1 - (3 * 0.8 + 1.0) * 0.7 / live), 1)
    exp = tmp_path / "export"
    write_json(exp / "acts" / "zpp.json", doc)
    index, graph = dump(build_index([act], "2026-12-10")), dump(build_graph([act], "2026-12-10"))
    validate(index, "Index")
    validate(graph, "Graph")
    write_json(exp / "index.json", index)
    em = certify(exp, tmp_path / "kernel", build=False)
    assert not em.mismatches
    assert set(em.proofs) == {f.id for f in act.findings}
    assert json.loads((exp / "index.json").read_text(encoding="utf-8"))["demo"] is False


def test_health_floor_and_weights() -> None:
    f = Finding.model_validate(
        {
            "id": "x",
            "act": "zpp",
            "reference": "x",
            "kind": "dangling",
            "tier": "probable",
            "asOf": "2026-12-10",
            "anchors": [],
            "explanation": {"bg": "-", "en": "-"},
            "src": {"act": "zpp", "path": [], "label": "-", "slug": ""},
            "tgt": {"act": "zpp", "path": [], "label": "-", "slug": ""},
        }
    )
    assert health(1, [f, f]).score == 0.0
    assert health(10, [f]).score == 93.0
    assert health(0, []).score == 100.0


def test_en_label() -> None:
    assert en_label(parse_slug("chl-19/al-1/t-3"), "ЗЗЛПСПОИН") == "Art. 19(1), item 3 of ЗЗЛПСПОИН"
    assert (
        en_label(parse_slug("zr/par-9"), "ЗЗЛПСПОИН") == "§ 9 of the Final Provisions of ЗЗЛПСПОИН"
    )


def test_article_cascade_across_sections(registry: Registry) -> None:
    # ДВ бр. 51/2007, §§ 33 – 35 (ЗДвП): the new чл. 3а is created before the old чл. 3а
    # and чл. 3б move on; one cascade across three §§
    base = [*BASE[:7], "Чл. 3а. Старо а.", "Чл. 3б. Старо б.", *BASE[7:]]
    zid = [
        *ZID[:3],
        "§ 1. Създава се нов чл. 3а:",
        "„Чл. 3а. Ново.“",
        "§ 2. Досегашният чл. 3а става чл. 3б.",
        "§ 3. Досегашният чл. 3б става чл. 3в и в него думите „Старо б“ се заменят с „Б“.",
        *ZID[-3:],
    ]
    zid_title = "Закон за изменение и допълнение на Закона за примерните препратки"
    c = consolidate_sources(
        slug="zpp",
        short="ЗПП",
        title=TITLE,
        kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), base),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", zid_title), zid)],
    )
    assert all(s.ok for _, s in c.history.steps)
    final = c.history.final
    assert final is not None
    assert [final.nodes[k].text for k in ("chl-3a", "chl-3b", "chl-3v")] == [
        "Ново.",
        "Старо а.",
        "Б.",
    ]


def test_new_chapter_created_before_the_old_one_is_repealed(registry: Registry) -> None:
    # ДВ бр. 105/2014, §§ 17 – 18 (ЗДДС): "Създава се нова глава осемнадесета с чл. 152 –
    # 159и", then "Досегашната глава осемнадесета … с чл. 152 – 159 се отменя"
    base = [*BASE[:7], "Глава втора", "СТАРА", "Чл. 4. Старо.", "Чл. 5. Старо пет.", *BASE[7:]]
    zid = [
        *ZID[:3],
        "§ 1. Създава се нова глава втора с чл. 4 и 4а:",
        "„Глава втора",
        "НОВА",
        "Чл. 4. Ново.",
        "Чл. 4а. Ново а.“",
        "§ 2. Досегашната глава втора „Стара“ с чл. 4 и 5 се отменя.",
        *ZID[-3:],
    ]
    zid_title = "Закон за изменение и допълнение на Закона за примерните препратки"
    c = consolidate_sources(
        slug="zpp",
        short="ЗПП",
        title=TITLE,
        kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), base),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", zid_title), zid)],
    )
    assert all(s.ok for _, s in c.history.steps), [s.reason for _, s in c.history.steps]
    final = c.history.final
    assert final is not None
    assert final.nodes["glava-2"].status == "live"
    assert [final.nodes[k].text for k in ("chl-4", "chl-4a")] == ["Ново.", "Ново а."]
    assert final.nodes["chl-5"].status == "repealed"


def test_a_citation_the_amending_act_rewrote_means_the_unit_it_created(
    registry: Registry,
) -> None:
    # ДВ бр. 97/2017, § 7 (ЗДДС чл. 79): "Създава се нова ал. 6 … Досегашната ал. 7 става
    # ал. 8 и в нея думите „2, 3 и 5“ се заменят с „2, 3, 5 и 6“": the "6" it writes is the
    # new ал. 6, though the words of the unit were enacted before it
    base = [*BASE[:2], "Чл. 1. (1) Първа.", "(2) Стара втора.", "(3) Алинеи 1 и 9 се прилагат.",
            *BASE[7:]]  # fmt: skip
    zid = [
        *ZID[:3],
        "§ 1. В чл. 1 се правят следните изменения:",
        "1. Създава се нова ал. 2:",
        "„(2) Нова втора.“",
        "2. Досегашната ал. 2 става ал. 3.",
        "3. Досегашната ал. 3 става ал. 4 и в нея думите „1 и 9“ се заменят с „1, 2 и 9“.",
        *ZID[-3:],
    ]
    zid_title = "Закон за изменение и допълнение на Закона за примерните препратки"
    c = consolidate_sources(
        slug="zpp",
        short="ЗПП",
        title=TITLE,
        kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), base),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", zid_title), zid)],
    )
    assert all(s.ok for _, s in c.history.steps), [s.reason for _, s in c.history.steps]
    act = build_act(c, registry, "2026-12-10")
    assert [(f.src.slug, f.tgt.slug, f.kind) for f in act.findings] == [
        ("chl-1/al-4", "chl-1/al-9", "dangling")
    ]


def test_a_clause_added_after_words_of_another_clause(registry: Registry) -> None:
    # ЗИД на ЗОП (ДВ бр. 86/2018), § 141, т. 4: "параграф 19 относно чл. 36а, ал. 5 и § 23
    # относно чл. 39а, ал. 2 …, които влизат в сила от 1 януари 2021 г."; ДВ бр. 102/2019,
    # § 56, т. 4: "В § 141, т. 4 след думите „чл. 36а, ал. 5“ се поставя запетая и се добавя „която
    # влиза в сила от 1 януари 2020 г.“"
    t = "Закон за изменение и допълнение на Закона за примерните препратки"
    z1 = [
        *ZID[:3],
        "§ 1. В чл. 1 се създава ал. 4:",
        "„(4) Четвърта.“",
        "§ 2. Създава се чл. 2а:",
        "„Чл. 2а. Нов.“",
        "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
        "§ 3. Законът влиза в сила от 1 юли 2023 г., с изключение на:",
        "1. параграф 1 относно чл. 1, ал. 4 и § 2 относно чл. 2а, които влизат в сила от 1 "
        "януари 2030 г.",
        ZID[-1],
    ]
    z2 = [
        *ZID[:3],
        "§ 1. В чл. 3 думите „по чл. 9“ се заменят с „по чл. 2“.",
        "§ 2. В Закона за изменение и допълнение на Закона за примерните препратки (ДВ, бр. 50 "
        "от 2023 г.) в преходните и заключителните разпоредби се правят следните изменения:",
        "1. В § 3, т. 1 след думите „чл. 1, ал. 4“ се поставя запетая и се добавя „която влиза "
        "в сила от 1 януари 2029 г.“.",
        "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
        "§ 3. Законът влиза в сила от 1 януари 2024 г.",
        ZID[-1],
    ]
    c = consolidate_sources(
        slug="zpp",
        short="ЗПП",
        title=TITLE,
        kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), BASE),
        amendments=[
            (src("zid-zpp-2023-50", 50, "2023-06-20", t), z1),
            (src("zid-zpp-2023-90", 90, "2023-11-10", t), z2),
        ],
    )
    got = {(g.source.id, path_slug(s.op.targets[0])): g.in_force for g, s in c.history.steps}
    assert got[("zid-zpp-2023-50", "chl-1/al-4")] == "2029-01-01"
    assert got[("zid-zpp-2023-50", "chl-2a")] == "2030-01-01"


def test_ruling_voids_a_point_of_an_amending_act(registry: Registry) -> None:
    # КС Решение № 3/2026 (ДВ бр. 23/2026) voids § 45, т. 3 of the ЗИД на ЗДвП (бр. 64/2025),
    # which created чл. 147, ал. 9а before it entered into force
    zid = [*ZID[:3], "§ 1. Създава се чл. 4:", "„Чл. 4. Ново.“", *ZID[-3:]]
    ruling = [
        "РЕШЕНИЕ № 1",
        "РЕШИ:",
        "Обявява за противоконституционна разпоредбата на § 1 от Закона за изменение и "
        "допълнение на Закона за примерните препратки (ДВ, бр. 50 от 2023 г.).",
        "Председател: А",
    ]
    ks = replace(src("ks-2023-55", 55, "2023-06-25", "Решение № 1"), ks=True)
    zid_title = "Закон за изменение и допълнение на Закона за примерните препратки"
    c = consolidate_sources(
        slug="zpp",
        short="ЗПП",
        title=TITLE,
        kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), BASE),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", zid_title), zid), (ks, ruling)],
    )
    v = c.history.versions["chl-4"]
    assert [(r.start, r.stop, r.status) for r in v] == [
        ("2023-06-20", "2023-07-01", "pending"),
        ("2023-07-01", None, "voided"),
    ]


def _live_on(c, slug: str, day: str) -> bool:  # type: ignore[no-untyped-def]
    return any(
        v.start <= day and (v.stop is None or day < v.stop) and v.status == "live"
        for v in c.history.versions.get(slug, [])
    )


def test_paragraphs_a_clause_leaves_out_of_a_range_stay(registry: Registry) -> None:
    # ДВ бр. 105/2018 (ЗДвП), § 14, т. 2: "Създават се ал. 3а – 3ж" and § 21, т. 2: "§ 14,
    # т. 2 относно чл. 179, ал. 3а, 3б, 3г и 3ж, които влизат в сила от 16 август 2019 г.":
    # ал. 3в, 3д and 3е are created on the § date
    t = "Закон за изменение и допълнение на Закона за примерните препратки"
    zid = [
        *ZID[:3],
        "§ 1. В чл. 1 се създават ал. 3а – 3г:",
        "„(3а) А.", "(3б) Б.", "(3в) В.", "(3г) Г.“",
        "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
        "§ 2. Законът влиза в сила от 1 юли 2023 г., с изключение на:",
        "1. параграф 1 относно чл. 1, ал. 3а и 3г, които влизат в сила от 1 януари 2024 г.",
        ZID[-1],
    ]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), BASE),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", t), zid)],
    )  # fmt: skip
    assert _live_on(c, "chl-1/al-3v", "2023-07-01")
    assert _live_on(c, "chl-1/al-3b", "2023-07-01")
    assert not _live_on(c, "chl-1/al-3a", "2023-07-01")
    for s in ("chl-1/al-3a", "chl-1/al-3b", "chl-1/al-3v", "chl-1/al-3g"):
        assert _live_on(c, s, "2025-01-01"), s


def test_lead_in_on_the_previous_article_and_sections_amending_other_acts(
    registry: Registry,
) -> None:
    # НК чл. 343а, ал. 1: "Ако деецът след деянието по предходния член …, наказанието е:
    # … в) по ал. 3, буква „а“" — чл. 343, ал. 3 (ДВ бр. 39/2024, § 14 moved "по ал. 2" to
    # "по ал. 3" when чл. 343's ал. 2 had become ал. 3). ПР of 1968, § 2: "В Закона за
    # горите:" — its points amend that act; they are not references of НК.
    from murtvi.export.build import build_references, build_units

    base = [
        "ЗАКОН", "за примерните препратки",
        "Чл. 1. (1) Първа.", "(2) Втора.", "(3) Трета:", "а) едно;", "б) две.",
        "Чл. 1а. (1) Ако деецът след деянието по предходния член е помогнал, наказанието е:",
        "а) по ал. 3, буква „а“ – глоба;", "б) по ал. 3, буква „б“ – пробация.",
        "ПРЕХОДНИ РАЗПОРЕДБИ", "§ 1. В Закона за горите:",
        "1. В чл. 52, ал. 2 думите „а“ се заличават.",
        # ЗКФН, ПЗР § 9 (ДВ бр. 8/2003): the lead in the §'s first алинея
        "§ 1а. (1) В Закона за застраховането (обн., ДВ, бр. 86 от 1996 г.) се правят следните "
        "изменения:",
        "1. Членове 17б, 17в и 18 се отменят.",
        "§ 2. Законът влиза в сила от деня на обнародването му в „Държавен вестник“.",
    ]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), base), amendments=[],
    )  # fmt: skip
    refs, _ = build_references(c, build_units(c), registry)
    got = {(r.src.slug, r.tgt.slug) for r in refs if r.tgt.act == "zpp" and r.tgt.slug}
    assert ("chl-1a/al-1/b-a", "chl-1/al-3/b-a") in got
    assert ("chl-1a/al-1/b-b", "chl-1/al-3/b-b") in got
    assert not any(s.startswith("pr/") for s, _ in got)


def test_a_break_the_legislator_made_knowingly_is_no_finding() -> None:
    from murtvi.export.build import _kept_on_purpose
    from murtvi.model import Reference, Unit

    def unit(slug: str, versions: list[tuple[str, str | None, str, str, str | None]]) -> Unit:
        return Unit.model_validate({
            "slug": slug, "path": [s.model_dump() for s in parse_slug(slug)], "label": slug,
            "versions": [{"span": {"from": a, "to": b}, "status": st,
                          "cause": {"type": ty, **({"by": {"act": by, "path": [],
                                    "label": by, "slug": ""}} if by else {})}}
                         for a, b, st, ty, by in versions],
        })  # fmt: skip

    def ref(src: str, tgt: str) -> Reference:
        return Reference.model_validate({
            "id": "r", "kind": "explicit", "quote": "q", "live": {"from": "2016-04-15"},
            "src": {"act": "zop", "path": [s.model_dump() for s in parse_slug(src)],
                    "label": src, "slug": src},
            "tgt": {"act": "zop", "path": [s.model_dump() for s in parse_slug(tgt)],
                    "label": tgt, "slug": tgt},
        })  # fmt: skip

    # ЗОП: ДВ бр. 86/2018 repeals чл. 39 (§ 22) and edits § 29, т. 1 (§ 127) the same day
    zop86 = "zid-zop-2018-86"
    art = unit("chl-39", [("2016-04-15", "2018-10-18", "live", "enacted", None),
                          ("2018-10-18", None, "repealed", "repealed", zop86)])  # fmt: skip
    cit = unit("pzr/par-29/t-1", [("2016-04-15", "2018-10-18", "live", "enacted", None),
                                  ("2018-10-18", None, "live", "amended", zop86)])  # fmt: skip
    r = ref("pzr/par-29/t-1", "chl-39")
    kw: dict[str, Any] = {"broken": "2018-10-18", "as_of": "2026-12-13", "tgt_unit": art,
          "tgt_v": art.versions[1], "src_unit": cit, "units": [art, cit]}  # fmt: skip
    assert _kept_on_purpose("repealed", r, **kw)
    other = unit("pzr/par-29/t-1", [("2016-04-15", None, "live", "enacted", None)])
    assert not _kept_on_purpose("repealed", r, **{**kw, "src_unit": other, "units": [art, other]})
    # ГПК: КС voids чл. 78а; ДВ бр. 55/2025 re-creates it (§ 3) and amends чл. 329, ал. 1
    med, gpk55 = "zid-zmed-2023-11", "zid-gpk-2025-55"
    a78 = unit("chl-78a", [("2024-07-01", "2024-07-09", "live", "inserted", med),
                           ("2024-07-09", "2025-07-12", "voided", "ks-voided", None),
                           ("2025-07-12", None, "live", "inserted", gpk55)])  # fmt: skip
    al1 = unit("chl-329/al-1", [("2025-07-12", None, "live", "amended", gpk55)])
    al2 = unit("chl-329/al-2", [("2024-07-01", None, "live", "amended", "zid-zmed-2023-11")])
    r = ref("chl-329/al-2", "chl-78a")
    kw = {"broken": "2024-07-09", "as_of": "2026-12-13", "tgt_unit": a78, "tgt_v": None,
          "src_unit": al2, "units": [a78, al1, al2]}  # fmt: skip
    assert _kept_on_purpose("misdirected", r, **kw)
    assert not _kept_on_purpose("misdirected", r, **{**kw, "units": [a78, al2]})


def test_points_a_replacement_leaves_out_are_absent_not_repealed(registry: Registry) -> None:
    # СК чл. 82, ДВ бр. 106/2023, § 6: "Алинея 1 се изменя така: „(1) Пълно осиновяване се
    # допуска, когато …“" — т. 1 and 2 of the old ал. 1 go with the old text. They were not
    # repealed ("… се отменя"): absent from that day, the rewrite their cause (#115, review
    # r1: СК чл. 106, ал. 3; ЗДДС § 15б; ЗОП § 29, т. 5, б. „б“; ЗДДС чл. 96, ДВ бр. 115/2025)
    from murtvi.export.build import build_act

    base = ["ЗАКОН", "за примерните препратки",
            "Чл. 1. (1) Допуска се, когато:", "1. едно, и", "2. друго.", "(2) Втора.",
            "Чл. 2. Срокът по чл. 1, ал. 1, т. 1 е 7 дни.",
            "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
            "§ 1. Законът влиза в сила от деня на обнародването му в „Държавен "
            "вестник“."]  # fmt: skip
    zid = [*ZID[:3], "§ 1. В чл. 1 ал. 1 се изменя така:", "„(1) Допуска се винаги.“",
           *ZID[-3:]]  # fmt: skip
    t = "Закон за изменение и допълнение на Закона за примерните препратки"
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), base),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", t), zid)],
    )  # fmt: skip
    for slug in ("chl-1/al-1/t-1", "chl-1/al-1/t-2"):
        last = c.history.versions[slug][-1]
        assert (last.stop, last.status) == ("2023-07-01", "live")
    assert c.history.versions["chl-1/al-2"][-1].status == "live"
    act = build_act(c, registry, "2026-12-10")
    f = next(f for f in act.findings if f.tgt.slug == "chl-1/al-1/t-1")
    assert f.kind == "absent"
    assert f.brokenSince is not None and f.brokenSince.date == "2023-07-01"
    assert f.brokenSince.cause is not None and f.brokenSince.cause.by is not None
    assert f.brokenSince.cause.by.act == "zid-zpp-2023-50"
    assert "Не е отменена изрично" in f.explanation.bg


def test_a_reference_into_another_act_of_the_corpus_is_judged(registry: Registry) -> None:
    # #112: ЗОП citing НК, judged against the whole corpus; the finding stays on ЗОП
    from murtvi.certify import lean
    from murtvi.export.build import finish_act, prepare_act

    sk_base = ["КОДЕКС", "Семеен кодекс", "Чл. 1. (1) Първа.", "(2) Втора.",
               "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
               "§ 1. Кодексът влиза в сила от деня на обнародването му в „Държавен "
               "вестник“."]  # fmt: skip
    sk_zid = ["ЗАКОН", "за изменение и допълнение на Семейния кодекс",
              "(обн., ДВ, бр. 47 от 2009 г.)", "§ 1. В чл. 1 ал. 2 се отменя.",
              "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 2. Законът влиза в сила от 1 юли 2023 г.",
              "Законът е приет от 49-ото Народно събрание на 1 юни 2023 г."]  # fmt: skip
    sk = consolidate_sources(
        slug="sk", short="СК", title="Семеен кодекс", kind="kodeks", genitive="Семейния кодекс",
        base=(src("sk", 47, "2009-06-23", "Семеен кодекс"), sk_base),
        amendments=[(src("zid-sk-2023-50", 50, "2023-06-20",
                         "Закон за изменение и допълнение на Семейния кодекс"), sk_zid)],
    )  # fmt: skip
    base = [*BASE[:4], "Чл. 1а. Прилага се чл. 1, ал. 2 от Семейния кодекс.", *BASE[4:]]
    zpp = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), base), amendments=[],
    )  # fmt: skip
    p_sk, p_zpp = prepare_act(sk, registry, "2026-12-10"), prepare_act(zpp, registry, "2026-12-10")
    assert any(r.tgt.act == "sk" and r.tgt.slug == "chl-1/al-2" for r in p_zpp.refs)
    corpus = lean.build_corpus([p_sk.act(), p_zpp.act()])
    targets = {"sk": (sk, p_sk.units), "zpp": (zpp, p_zpp.units)}
    act = finish_act(p_zpp, "2026-12-10", corpus=corpus, targets=targets)
    got = [(f.act, f.tgt.act, f.tgt.slug, f.kind) for f in act.findings if f.tgt.act == "sk"]
    assert got == [("zpp", "sk", "chl-1/al-2", "repealed")]
    f = next(f for f in act.findings if f.tgt.act == "sk")
    assert f.brokenSince is not None and f.brokenSince.date == "2023-07-01"
    assert "zid-sk-2023-50" in (f.brokenSince.cause.by.act if f.brokenSince.cause and
                               f.brokenSince.cause.by else "")  # fmt: skip
    # judged alone, the act does not judge references into other acts
    alone = build_act(zpp, registry, "2026-12-10")
    assert not [f for f in alone.findings if f.tgt.act == "sk"]


def test_a_citation_older_than_the_cited_act_names_its_predecessor(registry: Registry) -> None:
    # ДОПК ПЗР § 6, ал. 1 (2005): "чл. 6а, ал. 1, т. 1 от Закона за данък върху добавената
    # стойност": the ЗДДС of 1999, not the ЗДДС of 2006 in the corpus
    from murtvi.certify import lean
    from murtvi.export.build import finish_act, prepare_act

    sk_base = ["КОДЕКС", "Семеен кодекс", "Чл. 1. Първа.", "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
               "§ 1. Кодексът влиза в сила от деня на обнародването му в „Държавен "
               "вестник“."]  # fmt: skip
    sk = consolidate_sources(
        slug="sk", short="СК", title="Семеен кодекс", kind="kodeks", genitive="Семейния кодекс",
        base=(src("sk", 47, "2009-06-23", "Семеен кодекс"), sk_base), amendments=[],
    )  # fmt: skip
    base = [*BASE[:4], "Чл. 1а. Прилага се чл. 9 от Семейния кодекс.", *BASE[4:]]
    old = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2005-02-08"), base), amendments=[],
    )  # fmt: skip
    p_sk, p_old = prepare_act(sk, registry, "2026-12-10"), prepare_act(old, registry, "2026-12-10")
    corpus = lean.build_corpus([p_sk.act(), p_old.act()])
    targets = {"sk": (sk, p_sk.units), "zpp": (old, p_old.units)}
    act = finish_act(p_old, "2026-12-10", corpus=corpus, targets=targets)
    assert not [f for f in act.findings if f.tgt.act == "sk"]


def test_an_article_of_another_act_amended_by_this_one_is_spent(registry: Registry) -> None:
    # ЗАНН of 1969, § 3: "Член 271 от Наказателния кодекс се изменя, както следва: …"
    from murtvi.export.build import _OTHER_ACT_LEAD_RE

    assert _OTHER_ACT_LEAD_RE.match("Член 271 от Наказателния кодекс се изменя, както следва:")
    # ЗНА of 1973, § 4
    assert _OTHER_ACT_LEAD_RE.match("Член 2 от Закона за задълженията и договорите се отменява.")


def test_a_commencement_that_repeals_other_acts_is_spent() -> None:
    # ЗЗД, ПР § 4: "… и отменява: 1. Закона за задълженията и договорите. 2. Търговския
    # закон, с изключение на чл. 14 – 26, …": the articles of the repealed acts
    from murtvi.export.build import _REPEALS_ACTS_RE

    assert _REPEALS_ACTS_RE.match("Настоящият закон влиза в сила от 1 януари 1951 г. и отменява:")
    assert not _REPEALS_ACTS_RE.match("Законът влиза в сила от 1 януари 2027 г.")


def test_a_seeded_acts_unchanged_words_date_from_its_promulgation() -> None:
    # ДОПК ПЗР § 6, ал. 1: printed by the seed (2021) without a change note: text of 2005
    from types import SimpleNamespace

    from murtvi.export.build import _enacted
    from murtvi.model import Reference, Unit

    def unit(slug: str) -> Unit:
        return Unit.model_validate({
            "slug": slug, "path": [s.model_dump() for s in parse_slug(slug)], "label": slug,
            "versions": [{"span": {"from": "2021-05-01"}, "status": "live",
                          "cause": {"type": "seed"}}],
        })  # fmt: skip

    ref = Reference.model_validate({
        "id": "r", "kind": "explicit", "quote": "q", "live": {"from": "2021-05-01"},
        "src": {"act": "dopk", "path": [s.model_dump() for s in parse_slug("pzr/par-6/al-1")],
                "label": "x", "slug": "pzr/par-6/al-1"},
        "tgt": {"act": "zdds", "path": [s.model_dump() for s in parse_slug("chl-6a")],
                "label": "y", "slug": "chl-6a"},
    })  # fmt: skip
    parsed = SimpleNamespace(units=[SimpleNamespace(slug="pzr/par-6/al-1", line=7)])
    c = SimpleNamespace(seed=SimpleNamespace(notes={}), promulgated=DvIssue(
        year=2005, number=105, date="2005-12-29"), base_act=parsed)  # fmt: skip
    by_slug = {"pzr/par-6/al-1": unit("pzr/par-6/al-1")}
    assert _enacted(c, ref, by_slug) == "2005-12-29"  # type: ignore[arg-type]
    c.seed.notes = {7: ["(Изм. – ДВ, бр. 1 от 2020 г.)"]}
    assert _enacted(c, ref, by_slug) == "2021-05-01"  # type: ignore[arg-type]


def test_a_range_with_a_lettered_end_holds_its_numbered_interior() -> None:
    # КТ чл. 167б, ал. 6: "по чл. 163 -167а" holds чл. 165 (repealed): a signal
    from murtvi.export.build import _between_ends
    from murtvi.model import Segment

    assert _between_ends(Segment(t="art", n=165), "по чл. 163 -167а")
    assert not _between_ends(Segment(t="art", n=163), "по чл. 163 -167а")
    assert not _between_ends(Segment(t="art", n=165), "по чл. 163 и 167а")


def test_amendments_of_an_earlier_code_are_spent() -> None:
    from murtvi.export.build import _OTHER_ACT_LEAD_RE

    assert _OTHER_ACT_LEAD_RE.match(
        "В дял III и IV от Кодекса на труда от 1951 г. се правят следните изменения:"
    )
    # ЗДСл, ПЗР § 11: the history note of the amended act holds ";"
    assert _OTHER_ACT_LEAD_RE.match(
        "В чл. 41 от Закона за здравното осигуряване (обн., ДВ, бр. 70 от 1998 г.; изм., бр. 93 "
        "и 153 от 1998 г.) се правят следните изменения и допълнения:"
    )
    # ЗДСл, ПЗР § 15, ЗМВР, ПЗР § 71: a decree
    from murtvi.parse.amending import _CTX_ACT_RE

    assert _CTX_ACT_RE.match(
        "В Указ № 2472 за административно-правното обслужване на населението (обн., ДВ, бр. 61 "
        "от 1985 г.) се правят следните изменения и допълнения:"
    )


def test_a_unit_in_force_for_no_day_is_not_a_unit() -> None:
    # ЗКПО чл. 182, т. 1–3 (бр. 105/2006, in force 1.01.2007) became ал. 1, т. 1–3 by
    # бр. 110/2007, § 39, also in force from 1.01.2007: the old points never applied
    from murtvi.amend.engine import Node
    from murtvi.timeline import History, Snap, Source, _versions

    src = Source("zkpo", "Закон", "ЗКПО", DvIssue(year=2006, number=105, date="2006-12-22"),
                 "u", "0" * 64, 3005)  # fmt: skip
    old = Node(parse_slug("chl-182/t-1"), "извършват дейност")
    new = Node(parse_slug("chl-182/al-1/t-1"), "извършват дейност")
    snaps = [
        ("2007-01-01", {"chl-182/t-1": Snap(old)}),
        ("2007-01-01", {"chl-182/al-1/t-1": Snap(new)}),
        ("2008-01-01", {"chl-182/al-1/t-1": Snap(new)}),
    ]
    got = _versions(snaps, History(sources={"zkpo": src}), src)
    assert list(got) == ["chl-182/al-1/t-1"]


def test_a_unit_the_text_calls_repealed_is_cited_on_purpose() -> None:
    # КСО ПЗР § 6а: "Пенсиите за особени заслуги, отпуснати до 31 декември 2012 г. по
    # отменения чл. 91 продължават да се изплащат в размерите, определени към тази дата
    # по досегашния ред."
    from murtvi.export.build import _kept_on_purpose
    from murtvi.model import Reference, Unit

    text = (
        "Пенсиите за особени заслуги, отпуснати до 31 декември 2012 г. по отменения чл. 91 "
        "продължават да се изплащат в размерите, определени към тази дата по досегашния ред."
    )
    cit = Unit.model_validate({
        "slug": "pzr/par-6a", "path": [s.model_dump() for s in parse_slug("pzr/par-6a")],
        "label": "§ 6а", "versions": [{"span": {"from": "2025-07-08"}, "status": "live",
                                       "cause": {"type": "seed"}, "text": text}],
    })  # fmt: skip

    def ref(quote: str, tgt: str) -> Reference:
        return Reference.model_validate({
            "id": "r", "kind": "explicit", "quote": quote, "start": text.find(quote),
            "live": {"from": "2025-07-08"},
            "src": {"act": "kso", "path": [s.model_dump() for s in parse_slug("pzr/par-6a")],
                    "label": "§ 6а", "slug": "pzr/par-6a"},
            "tgt": {"act": "kso", "path": [s.model_dump() for s in parse_slug(tgt)],
                    "label": tgt, "slug": tgt},
        })  # fmt: skip

    kw: dict[str, Any] = {"broken": "2025-07-08", "as_of": "2026-12-14", "tgt_unit": None,
          "tgt_v": None, "src_unit": cit, "units": [cit]}  # fmt: skip
    for kind in ("repealed", "dangling", "misdirected", "ks-voided"):
        assert _kept_on_purpose(kind, ref("чл. 91", "chl-91"), **kw)
    # a citation the text does not call repealed stays a finding
    text2 = "по чл. 91 продължават"
    cit2 = cit.model_copy(update={"versions": [cit.versions[0].model_copy(update={"text": text2})]})
    r2 = ref("чл. 91", "chl-91").model_copy(update={"start": text2.find("чл. 91")})
    assert not _kept_on_purpose("dangling", r2, **{**kw, "src_unit": cit2})


def test_annex_steps_are_scoped_for_acts_whose_annexes_are_not_modelled(tmp_path: Any) -> None:
    # ППЗДДС (#28): forms, tables and file layouts are not consolidated
    from murtvi.export.build import is_annex_op, load_recipes
    from murtvi.parse.amending import AmendOp

    assert is_annex_op(AmendOp("replace-words", "§ 15", "В приложение № 10 към чл. 113, ал. 2 "
                               "в колона 12 думите „к.12“ се заменят с „к.11“."))  # fmt: skip
    assert is_annex_op(AmendOp("replace", "§ 1", "", targets=[parse_slug("pril-10/t-5")]))
    # "§ 22. В приложения № 13 и 19 се правят следните изменения: 1. Ред „Дата на
    # съставяне: …“ се изменя така: …" (ДВ бр. 58/2018): the lead-in names the annexes
    row = AmendOp("unparsed", "§ 22, т. 1", "Ред „Дата на съставяне: …“ се изменя така: „…“.")
    assert not is_annex_op(row)
    assert is_annex_op(row, ["§ 22. В приложения № 13 и 19 се правят следните изменения:"])
    # ЗКФН's tariff (ДВ бр. 101/2018, § 99; бр. 15/2018, § 16): its rows and Roman points
    assert is_annex_op(AmendOp("insert", "§ 99, т. 6", "В т. I се създава ред 35а:"))
    assert is_annex_op(AmendOp("insert", "§ 16, т. 12", "В раздел IV се създава т. XI:"))
    body = "В чл. 28, ал. 1 думите „а“ се заменят с „б“."
    assert not is_annex_op(
        AmendOp("replace-words", "§ 3", body, targets=[parse_slug("chl-28/al-1")])
    )
    p = tmp_path / "consolidation.yaml"
    p.write_text("acts:\n  x:\n    annexes: not-modelled\n    base: {}\n    amendments: []\n",
                 encoding="utf-8")  # fmt: skip
    assert load_recipes(p)["x"].annexes == "not-modelled"


def test_a_citation_written_ahead_of_the_renumbering_of_the_same_law(
    registry: Registry,
) -> None:
    # ДВ бр. 26/2020 (ЗППЦК): § 18 (in force on promulgation) makes чл. 221 cite "чл. 115,
    # ал. 13"; § 9 (in force five months later) renumbers чл. 115, ал. 11 as ал. 13. The
    # words mean the unit the same law moves there, not the one there before
    base = [*BASE[:2], "Чл. 1. (1) Първа.", "(2) Втора.", "(3) Трета.",
            "Чл. 2. Глоба за нарушение по чл. 1, ал. 2.", *BASE[7:]]  # fmt: skip
    zid = [
        *ZID[:3],
        "§ 1. В чл. 1 се правят следните изменения:",
        "1. Създава се нова ал. 2:",
        "„(2) Нова втора.“",
        "2. Досегашните ал. 2 и 3 стават съответно ал. 3 и 4.",
        "§ 2. В чл. 2 думите „чл. 1, ал. 2“ се заменят с „чл. 1, ал. 3“.",
        "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
        "§ 3. Законът влиза в сила от деня на обнародването му в „Държавен вестник“, с "
        "изключение на § 1, който влиза в сила от 1 януари 2024 г.",
        ZID[-1],
    ]
    zid_title = "Закон за изменение и допълнение на Закона за примерните препратки"
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), base),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", zid_title), zid)],
    )  # fmt: skip
    assert all(s.ok for _, s in c.history.steps), [s.reason for _, s in c.history.steps]
    act = build_act(c, registry, "2026-12-10")
    assert [(f.src.slug, f.tgt.slug, f.kind) for f in act.findings] == []


def test_a_citation_written_ahead_stays_meant_after_other_words_change(
    registry: Registry,
) -> None:
    # ЗППЦК чл. 221, ал. 1, т. 4: бр. 26/2020 writes "чл. 115, ал. 13" ahead of its own
    # renumbering, in force months later; бр. 64/2020, in force before it, edits the list
    base = [*BASE[:2], "Чл. 1. (1) Първа.", "(2) Втора.", "(3) Трета.",
            "Чл. 2. Глоба за нарушение по чл. 1, ал. 2 и 3.", *BASE[7:]]  # fmt: skip
    zid = [
        *ZID[:3],
        "§ 1. В чл. 1 се правят следните изменения:",
        "1. Създава се нова ал. 2:",
        "„(2) Нова втора.“",
        "2. Досегашните ал. 2 и 3 стават съответно ал. 3 и 4.",
        "§ 2. В чл. 2 думите „ал. 2 и 3“ се заменят с „ал. 3 и 4“.",
        "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА",
        "§ 3. Законът влиза в сила от деня на обнародването му в „Държавен вестник“, с "
        "изключение на § 1, който влиза в сила от 1 януари 2024 г.",
        ZID[-1],
    ]
    zid2 = [*ZID[:3], "§ 1. В чл. 2 думите „ал. 3 и 4“ се заменят с „ал. 1, 3 и 4“.",
            "§ 2. Законът влиза в сила от 1 септември 2023 г.", ZID[-1]]  # fmt: skip
    zid_title = "Закон за изменение и допълнение на Закона за примерните препратки"
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), base),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20", zid_title), zid),
                    (src("zid-zpp-2023-60", 60, "2023-08-01", zid_title), zid2)],
    )  # fmt: skip
    assert all(s.ok for _, s in c.history.steps), [s.reason for _, s in c.history.steps]
    act = build_act(c, registry, "2026-12-10")
    assert [(f.src.slug, f.tgt.slug, f.kind) for f in act.findings] == []
