# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""docs/PEERS.md B, C and F: a timing case and a basis on every finding, deliberate references
listed apart from the findings, and the denominators of every act."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from murtvi.certify.run import CertifyError, certify
from murtvi.export.build import (
    LEXIFINA_KIND,
    consolidate_sources,
    finish_act,
    prepare_act,
    text_enacted,
    timing,
    totals,
)
from murtvi.legal.paths import parse_slug
from murtvi.model import DvIssue, Reference, Unit
from murtvi.parse.seed import SeedNote
from murtvi.refs.registry import Registry
from tests.test_certify import fictional_export
from tests.test_timeline_export import BASE, TITLE, src


def ref(src_slug: str, tgt_slug: str = "chl-9", *, live: str = "2010-01-01") -> Reference:
    return Reference.model_validate({
        "id": "r", "kind": "explicit", "quote": "q", "live": {"from": live},
        "src": {"act": "zpp", "path": [s.model_dump() for s in parse_slug(src_slug)],
                "label": src_slug, "slug": src_slug},
        "tgt": {"act": "zpp", "path": [s.model_dump() for s in parse_slug(tgt_slug)],
                "label": tgt_slug, "slug": tgt_slug},
    })  # fmt: skip


def unit(slug: str, starts: list[tuple[str, str]]) -> Unit:
    """Versions from each (start, cause type), the last one open."""
    ends = [a for a, _ in starts[1:]] + [None]
    return Unit.model_validate({
        "slug": slug, "path": [s.model_dump() for s in parse_slug(slug)], "label": slug,
        "versions": [{"span": {"from": a, **({"to": b} if b else {})}, "status": "live",
                      "cause": {"type": ty}} for (a, ty), b in zip(starts, ends, strict=True)],
    })  # fmt: skip


def plain(seed: Any = None, base_in_force: str = "2001-01-01") -> Any:
    return SimpleNamespace(
        seed=seed, history=SimpleNamespace(base_in_force=base_in_force),
        promulgated=DvIssue(year=2000, number=1, date="2000-12-28"),
        base_act=SimpleNamespace(units=[SimpleNamespace(slug="chl-5", line=3),
                                        SimpleNamespace(slug="chl-5/al-2", line=4)]),
    )  # fmt: skip


def test_timing_against_the_citing_units_current_text() -> None:
    c = plain()
    u = unit("chl-5", [("2001-01-01", "enacted"), ("2015-06-01", "amended")])
    r = ref("chl-5")
    assert text_enacted(c, r, u, "2026-12-14") == "2015-06-01"

    def case(broken: str | None) -> str:
        return timing(c, c, r, u, broken=broken, as_of="2026-12-14").case

    assert case("2020-01-01") == "ended-after-source"
    assert case("2015-06-01") == "born-broken"  # restated on the day the target went
    assert case("2012-03-01") == "born-broken"  # restated after
    assert case(None) == "undetermined"


def test_timing_of_a_seeds_text_and_before_coverage() -> None:
    history = [DvIssue(year=2011, number=60, date="2011-08-05"),
               DvIssue(year=2015, number=100, date="2015-12-22")]  # fmt: skip
    seed = SimpleNamespace(notes={}, date_of=lambda y, n: next(
        (d.date for d in history if (d.year, d.number) == (y, n)), None))  # fmt: skip
    c = plain(seed, base_in_force="2021-05-01")
    u = unit("chl-5/al-2", [("2021-05-01", "seed")])
    r = ref("chl-5/al-2")
    # no note: the words date from the act's promulgation
    assert text_enacted(c, r, u, "2026-12-14") == "2000-12-28"
    # the latest "Изм./Нов" note on the unit; a "Нов" note on the article that holds it
    seed.notes = {4: [SeedNote(raw="(Изм. – ДВ, бр. 60 от 2011 г.)", issue=(2011, 60))],
                  3: [SeedNote(raw="(Нов – ДВ, бр. 100 от 2015 г., в сила от 1.01.2016 г.)",
                               issue=(2015, 100), in_force="2016-01-01")]}  # fmt: skip
    assert text_enacted(c, r, u, "2026-12-14") == "2016-01-01"
    # an "Изм." note on the article alone does not restate its алинея
    seed.notes[3] = [SeedNote(raw="(Изм. – ДВ, бр. 100 от 2015 г.)", issue=(2015, 100))]
    assert text_enacted(c, r, u, "2026-12-14") == "2011-08-05"
    # the seed already shows the target gone: it broke before our history of it starts
    got = timing(c, c, r, u, broken="2021-05-01", as_of="2026-12-14")
    assert (got.case, got.enacted) == ("before-coverage", "2011-08-05")
    assert timing(c, c, r, u, broken="2023-01-01", as_of="2026-12-14").case == (
        "ended-after-source"
    )


def test_lexifina_kinds() -> None:
    assert {k: LEXIFINA_KIND[k] for k in ("dangling", "absent")} == {
        "dangling": "danglingRef", "absent": "danglingRef"}  # fmt: skip
    for k in ("repealed", "ks-voided", "act-repealed", "pending"):
        assert LEXIFINA_KIND[k] == "refToInactive"
    assert LEXIFINA_KIND["misdirected"] == "wrongReference"


def test_a_predecessor_citation_is_listed_as_deliberate(registry: Registry) -> None:
    # ДОПК ПЗР § 6, ал. 1 (2005) cites the ЗДДС of 1999, not the ЗДДС of 2006 in the corpus
    from murtvi.certify import lean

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
    kept = [(d.tgt.act, d.tgt.slug, d.kind, d.rule) for d in act.deliberate or []]
    assert kept == [("sk", "chl-9", "dangling", "predecessor-act")]
    d = (act.deliberate or [])[0]
    assert "предшественика" in d.reason.bg and "predecessor" in d.reason.en
    cov = act.summary.coverage
    assert cov is not None and cov.deliberate == 1
    assert cov.extracted == cov.inScope + cov.outside + cov.wholeAct + (cov.spent or 0)
    assert cov.inScope >= 1
    # never in the counts or the score
    assert act.summary.health.findings.probable == len(act.findings)
    t = totals([act.summary])
    assert t.deliberate == 1 and t.extracted == cov.extracted and t.checked is None


def test_findings_carry_timing_and_kind(registry: Registry) -> None:
    # ЗПП чл. 2 cites чл. 1, ал. 3, repealed from 1.07.2023
    zid = ["ЗАКОН", "за изменение и допълнение на Закона за примерните препратки",
           "(обн., ДВ, бр. 12 от 2019 г.)", "§ 1. В чл. 1 ал. 3 се отменя.",
           "ЗАКЛЮЧИТЕЛНА РАЗПОРЕДБА", "§ 2. Законът влиза в сила от 1 юли 2023 г.",
           "Законът е приет от 49-ото Народно събрание на 1 юни 2023 г."]  # fmt: skip
    c = consolidate_sources(
        slug="zpp", short="ЗПП", title=TITLE, kind="zakon",
        base=(src("zpp", 12, "2019-02-08"), BASE),
        amendments=[(src("zid-zpp-2023-50", 50, "2023-06-20",
                         "Закон за изменение и допълнение на Закона за примерните препратки"),
                     zid)],
    )  # fmt: skip
    act = finish_act(prepare_act(c, registry, "2026-12-10"), "2026-12-10")
    (f,) = [f for f in act.findings if f.tgt.slug == "chl-1/al-3"]
    assert (f.kind, f.lexifinaKind) == ("repealed", "refToInactive")
    assert f.timing is not None and f.timing.case == "ended-after-source"
    assert f.timing.enacted is not None and f.timing.enacted < "2023-07-01"
    assert f.basis is None  # proved only once the kernel's proof is attached
    assert act.deliberate == []


def _with(exp: Path, fn: Any) -> None:
    p = exp / "acts" / "zpp.json"
    act = json.loads(p.read_text(encoding="utf-8"))
    fn(act)
    p.write_text(json.dumps(act, ensure_ascii=False), encoding="utf-8")


def test_certify_accepts_a_defect_only_as_a_finding_or_a_deliberate_reference(
    tmp_path: Path,
) -> None:
    exp = fictional_export(tmp_path / "export")

    def drop(act: dict[str, Any]) -> None:
        act["findings"] = [f for f in act["findings"] if f["id"] != "zpp-phantom"]

    _with(exp, drop)
    with pytest.raises(CertifyError, match="r-phantom: defect:dangling, neither found nor kept"):
        certify(exp, tmp_path / "kernel", build=False)

    def keep(act: dict[str, Any]) -> None:
        r = next(r for r in act["references"] if r["id"] == "r-phantom")
        act["deliberate"] = [{"reference": r["id"], "src": r["src"], "tgt": r["tgt"],
                              "quote": r["quote"], "kind": "dangling", "rule": "predecessor-act",
                              "reason": {"bg": "б", "en": "e"}}]  # fmt: skip

    _with(exp, keep)
    em = certify(exp, tmp_path / "kernel", build=False)
    assert em.no_finding == ["r-phantom: defect:dangling (predecessor-act)"]


def test_the_citation_dates_from_the_first_text_that_held_its_words() -> None:
    # ЗЗНСРПЖ чл. 39, reworded by ДВ бр. 24/2026 elsewhere: „по чл. 35, ал. 2, чл. 38, ал. 4 и
    # 6“ stood in it since 1996 (AI review, sample 7)
    c = plain()
    u = unit("chl-5", [("1997-01-05", "enacted"), ("2015-06-01", "amended"),
                       ("2026-03-06", "amended")])  # fmt: skip
    texts = ["Срокът по чл. 38, ал. 4 и 6 се продължава.",
             "Срокът по чл. 3, ал. 4 и 6 се продължава.",
             "Срокът по чл. 3, ал. 4 и 6 се продължава с такса."]  # fmt: skip
    for v, t in zip(u.versions, texts, strict=True):
        v.text = t
    r = ref("chl-5").model_copy(update={"quote": "по чл. 3, ал. 4 и 6"})
    c.history.steps = []  # the 2026 change: „думите … се заменят“, other words
    assert text_enacted(c, r, u, "2026-12-14") == "2015-06-01"
    # „Член 5 се изменя така: …“ in force 2026: the whole text, the range with it, anew
    step = SimpleNamespace(ok=True, op=SimpleNamespace(kind="replace"), touched=["chl-5"])
    c.history.steps = [(SimpleNamespace(in_force="2026-03-06"), step)]
    assert text_enacted(c, r, u, "2026-12-14") == "2026-03-06"
