# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Words changed „в изречение първо и второ“ (ДВ бр. 115/2026, § 17, т. 5, б. „з“, ЗЗО
чл. 45, ал. 29д): one op per sentence, not the first sentence only."""

from __future__ import annotations

from murtvi.parse.amending import _Ctx, classify_text


def test_words_in_two_sentences_are_two_ops() -> None:
    ops, _ = classify_text(
        "В чл. 45, ал. 29д, в изречение първо и второ думите „6 месеца“ се заменят с „18 месеца“.",
        _Ctx(),
        unit="§ 17",
    )
    got = [(o.kind, o.sentence, o.old, o.new, [str(t) for t in o.targets]) for o in ops]
    assert [g[:4] for g in got] == [
        ("replace-words", "първо", "6 месеца", "18 месеца"),
        ("replace-words", "второ", "6 месеца", "18 месеца"),
    ]
    assert got[0][4] == got[1][4]


def test_one_sentence_stays_one_op() -> None:
    ops, _ = classify_text(
        "В чл. 45, ал. 29д, в изречение второ думите „6 месеца“ се заменят с „18 месеца“.",
        _Ctx(),
        unit="§ 17",
    )
    assert [(o.kind, o.sentence) for o in ops] == [("replace-words", "второ")]
