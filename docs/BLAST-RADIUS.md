<!--
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: CC0-1.0
-->

# Blast radius of a draft bill (#86)

`murtvi blast <bill id> --slug <act> [--as-of YYYY-MM-DD]` reads a bill from parliament.bg
(`/api/v1/bill/{id}`, then its RTF or PDF), parses the draft law's § instructions with
the parser that reads promulgated laws, and lists the references in force on the day
that the bill would break:

- a repealed unit;
- a renumbered unit (the citation would name another unit, or none);
- a part dropped from a unit's new text.

References in units the bill itself rewrites are listed separately: the bill may fix them.
An instruction the parser cannot read is listed as not checked. A bill with no readable
instruction gives no verdict. MPs' bills are often scanned PDFs with no text layer, and
they need OCR first.

## A pending bill: 52-602-01-69 (ЗИД на ЗДвП, Council of Ministers, 16.11.2026)

```
# 52-602-01-69: Законопроект за изменение и допълнение на Закона за движението по пътищата

Instructions read: 4 changes to zdvp (as of 2026-12-11).

No reference in force on that day would break.
```

## Checked against what happened: 52-602-01-10 (ЗИД на ДОПК, ДВ бр. 85/2026)

The bill read against ДОПК as it stood the day before the law took effect:

```
# 52-602-01-10: Законопроект за изменение и допълнение на Данъчно-осигурителния процесуален кодекс

Instructions read: 126 changes to dopk (as of 2025-12-31).
Not read (1), so not checked:
- § 25: В т. 50 след думите „МИП процедури“ се добавя „и „Процедури за комплексна проверка на клиента“ и навсякъде след думите „финансова институция“ се поставя запетая

References that would break and the bill does not touch: 2
- dopk/chl-142g/al-1 → dopk/dr/par-1a/t-39/b-zh: преномерирана на § 1а, т. 39, б. „з“ от ДР с § 25
- dopk/chl-143ya10/al-11 → dopk/chl-143ya10/al-5: отменена с § 21

Would break, but the bill rewrites the citing unit (check it): 1
- dopk/chl-142u/al-3 → dopk/chl-142u/al-2/t-4: преномерирана на чл. 142у, ал. 2, т. 5 с § 8
```

The two breaks the bill does not touch are findings in today's export:
- чл. 142г, ал. 1 → § 1а, т. 39, б. „ж“ is *misdirected*: a new б. „ж“ was inserted, and the
  list of excluded accounts moved to б. „з“.
- чл. 143я10, ал. 11 („по ал. 1 – 10“) → ал. 5 cites a *repealed* paragraph.

The three references in units the bill rewrote were fixed by the law itself. For
example, чл. 142у, ал. 3 went from „т. 3 и 4“ to „т. 3 – 5“. Read before the vote, the
bill text alone predicted both defects that the law then created.
