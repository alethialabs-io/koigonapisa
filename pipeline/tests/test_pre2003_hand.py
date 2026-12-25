# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""The hand-checked transcriptions of scans (data/dvpdf/hand, #138) cut cleanly."""

from __future__ import annotations

import re
from pathlib import Path

from murtvi.bulk import pre2003 as pre

HAND = Path(__file__).resolve().parents[2] / "data" / "dvpdf" / "hand"


def _cuts() -> dict[str, pre.Cut]:
    out: dict[str, pre.Cut] = {}
    for sha, hs in pre.hand_texts(HAND).items():
        raw, vocab, bs = pre.hand_variant(hs)
        for h, b in zip(hs, bs, strict=True):
            if "-pms" in h.name or "-vas" in h.name:
                continue  # a decree or a ВАС ruling on a правилник (test_regs_1c)
            law = not any(k in h.name for k in ("zid", "popr", "-ks-"))
            out[h.name] = pre.cut(raw, b, (0, 0), vocab, amending=not law)
        assert len(sha) == 64
    return out


def test_every_hand_text_cuts_cleanly() -> None:
    for name, c in _cuts().items():
        assert c.problems == [], name


def test_the_zid_of_the_za_runs_par_1_to_20() -> None:
    c = _cuts()["2001-099-zid-za.txt"]
    pars = [int(m[1]) for x in c.lines if (m := re.match(r"^§\s*(\d+)\.", x))]
    assert pars == list(range(1, 21))
    assert c.lines[-1].startswith("Председател на Народното събрание")


def test_the_zid_of_the_zchrb_runs_par_1_to_40() -> None:
    c = _cuts()["2001-042-zid-zchrb.txt"]
    pars = [int(m[1]) for x in c.lines if (m := re.match(r"^§\s*(\d+)\.", x))]
    assert pars == list(range(1, 41))


def test_the_correction_is_one() -> None:
    c = _cuts()["2001-101-popr-zid-za.txt"]
    assert c.kind == "correction" and len(c.lines) == 1
    e = pre._entry(c, {})
    assert e["short"] == "Поправка ЗИД на ЗА"
    assert pre.amends(pre.Block(0, 0, 0, c.title, True, kind="correction"), c.lines,
                      {"закон за администрацията"})  # fmt: skip


def test_the_correction_reads_par_8_otherwise() -> None:
    """ДВ бр. 101/2001: § 8, т. 4 of the ЗИД of бр. 99/2001 reads „Създава се нова ал. 6:“,
    and a т. 5 „Досегашната ал. 6 става ал. 7.“ follows it."""
    from murtvi.export.build import _CORRECTION_TEXT_RE, _correct_text

    fix = (HAND / "2001-101-popr-zid-za.txt").read_text("utf-8").strip()
    m = _CORRECTION_TEXT_RE.search(fix)
    assert m is not None and (m["n"], m["y"], m["sec"], m["pt"]) == ("99", "2001", "8", "4")
    zid = _cuts()["2001-099-zid-za.txt"].lines
    out = _correct_text(zid, m, "test")
    i = out.index("4. Създава се нова ал. 6:")
    assert out[i + 2] == "5. Досегашната ал. 6 става ал. 7."
    assert out[i + 3].startswith("§ 9.")
    assert len(out) == len(zid) + 1


def test_the_zchrb_runs_chl_1_to_53_in_order() -> None:
    """ДВ бр. 153/1998: the base of the ЗЧРБ, its text layer set in reading order."""
    c = _cuts()["1998-153-zchrb.txt"]
    arts = [int(m[1]) for x in c.lines if (m := re.match(r"^Чл\.\s*(\d+)\.", x))]
    assert arts == list(range(1, 54))
    assert pre.check(c.lines, amending=False) == []


def test_a_hand_material_beside_the_text_layer() -> None:
    """The issue's other acts stay as the layer gives them; the material replaces the act of
    its title, under a block index of its own."""
    from murtvi.parse.dvpdf import raw_lines, vocabulary

    text = "\n".join(["УКАЗ № 1", "Да се обнародва в „Държавен вестник“ Законът за А, приет",
                      "Чл. 1. А.", "Председател на Народното събрание: X", "",
                      "УКАЗ № 2", "Да се обнародва в „Държавен вестник“ Законът за Б, приет",
                      "Чл. 8. Б.", "Председател на Народното събрание: X"])  # fmt: skip
    raw = raw_lines(text)
    base = (raw, vocabulary(raw), pre.blocks(raw))
    h = pre.HandText("b.txt", "Законът за Б", "УКАЗ № 2\nЧл. 1. Б.\nПредседател на Народното "
                     "събрание: X\n")  # fmt: skip
    _, _, bs = pre.hand_variant([h], base)
    assert [(b.index, b.title, b.hand) for b in bs] == [
        (0, "Законът за А", False), (1, "Законът за Б", True)]  # fmt: skip


def test_the_zdpnzrb_with_its_annexes_after_the_chairs_line() -> None:
    """ДВ бр. 47/1998: the law, its ДР and ЗР, then приложения № 1 and 2 in reading order."""
    c = _cuts()["1998-047-zdpnzrb.txt"]
    assert c.annexed and c.problems == []
    heads = [x for x in c.lines if x.startswith("Приложение")]
    assert heads == ["Приложение № 1 към чл. 3, ал. 2", "Приложение № 2 към чл. 15, ал. 4"]
    assert any("Комитета по стандартизация и метрология" in x for x in c.lines)


def test_a_hand_material_replaces_the_act_ocr_named_a_letter_off() -> None:
    """ДВ бр. 105/1992: OCR names the ЗИД на ЗСПЗЗ „… изменение ка Закона …“; the hand-read
    material replaces it, and the issue's other act (the ЗИД на ЗДОА) stays. A title that
    differs in words is another act."""
    from murtvi.parse.dvpdf import raw_lines, vocabulary

    zid = "на Закона за собствеността и ползуването на земеделските земи"
    text = "\n".join(["УКАЗ № 304", f"Да се обнародва в „Държавен вестник“ Законът за изменение "
                      f"{zid.replace('на З', 'ка З', 1)}, приет", "§ 1. А.",
                      "Председател на Народното събрание: X", "",
                      "УКАЗ № 305", "Да се обнародва в „Държавен вестник“ Законът за изменение "
                      "и допълнение на Закона за данък върху оборота и акцизите, приет",
                      "§ 1. Б.", "Председател на Народното събрание: X"])  # fmt: skip
    raw = raw_lines(text)
    base = (raw, vocabulary(raw), pre.blocks(raw))
    assert len(base[2]) == 2
    h = pre.HandText("z.txt", f"Законът за изменение {zid}", "УКАЗ № 304\n§ 1. А.\n")
    _, _, bs = pre.hand_variant([h], base)
    assert [(b.title, b.hand) for b in bs] == [
        ("Законът за изменение и допълнение на Закона за данък върху оборота и акцизите", False),
        (f"Законът за изменение {zid}", True)]  # fmt: skip
    other = pre.HandText("o.txt", f"Законът за изменение и допълнение {zid}", "§ 1. В.\n")
    _, _, bs = pre.hand_variant([other], base)
    assert len(bs) == 3
