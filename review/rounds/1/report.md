# Round 1: AI reviewers (2026-12-14)

**The reviewers in this round are AI agents, not lawyers.** The round follows the protocol in
review/README.md:
- Double-blind: two reviewers answer each item.
- A third reviewer settles disagreements.
- Only official sources: dv.parliament.bg, ministry consolidated texts, and КС rulings as published in ДВ.

The round finds reading errors before lawyers see the findings. It **does not count towards the
Доказано bar**: methodology §4 requires human review, so no finding's tier changes because of
this round. The disputes it upholds are corrections like any others.

- **Export:** main at 9c23da8, data release data-v2026.12.14.2. 23 acts, judged on 2026-12-14, every finding kernel-proved.
- **Sample:** `murtvi review sample`, seed 20261214, 265 items: all 205 findings plus 60 references judged in order.
- **Files:** `sample.jsonl`, `answers.jsonl` and `score.json`. Every answer gives the reading, the facts, a reason and its sources; the adjudicator's answers also record timing and whether the reference is deliberate.
- **Reviewers:** AI-A and AI-B (each in two halves), with AI-C as adjudicator on the 75 items where they disagreed.

## Results

| Kind | Confirmed | Disputed | Precision | Wilson 95% |
|---|---|---|---|---|
| repealed | 106 | 28 | 79.1% | 71.5–85.1% |
| misdirected | 13 | 4 | 76.5% | 52.7–90.4% |
| dangling | 11 | 5 | 68.8% | 44.4–85.8% |
| absent | 1 | 1 | 50% | 9.5–90.5% |
| ks-voided | 3 | 6 | 33.3% | 12.1–64.6% |
| pending | 1 | 26 | 3.7% | 0.7–18.3% |

- **Misses:** none of the 60 references judged in order had a defect (Wilson upper bound 6.0%).
  - One in-order item, ТЗ чл. 674 („чл. 677, т. 8“), was confirmed as in order: only ал. 1 of чл. 677 has points.
- **Agreement:** the two first reviewers agreed on 71.7% of items, Cohen's κ = 0.41.
  - Within each kind except `repealed`, κ is 0.73–1.0.
  - The low overall κ comes from one policy question. 65 of the 75 disagreements are Сигнал findings on a member inside a range. One reviewer disputed them as "a gap in a range is not a defect". The other confirmed them.
  - The methodology settles it (§Ranges): a Сигнал claims only that the member is gone while the range still works. On that reading the adjudicator confirmed all 66 signals.
- **Timing** of the 75 adjudicated items, following the VLRS classes (see docs/PEERS.md):
  - 53 ended after the source took its words;
  - 20 were born broken: the range was enacted or restated after its member was already gone;
  - 2 are undetermined.

## Upheld disputes (corrections)

Both first reviewers disputed these, or the adjudicator upheld the dispute. Each class is fixed generally, with a test, on branch `review-fixes-r1`.

1. **Partial entry into force, read as whole (pending, 11 findings).**
   - The ЗИД КСО (ДВ 27/2026, § 197) brings § 170, т. 1, б. „а“ into force early only „по отношение на промяната на размера на глобата“. The new list in КСО чл. 351, ал. 1, т. 1 applies from 01.01.2027.
   - The ЗИД ЗКПО (ДВ 110/2026, § 56) puts only раздели I–II of глава 34 „н“ into force from 01.01.2026. Чл. 260я41 and 260я46 are in раздел III, in force from 01.01.2027.
   - In both cases we dated the citing text too early.
2. **No overlap (pending, 2).** КСО чл. 193, ал. 11 and чл. 193а, ал. 7: the targets begin on the same day the citing texts end.
3. **A unit dropped by a restatement is `absent`, not `repealed` (6).** The defect is real but the kind is wrong:
   - ППЗДДС чл. 73, ал. 8 and чл. 74, ал. 2, т. 1, after ЗДДС чл. 96 was restated by ДВ 115/2025;
   - СК чл. 106, ал. 3;
   - ЗДДС § 15б ПЗР;
   - ЗОП § 29, т. 5, б. „б“ ПЗР.
4. **A paragraph level added later.** These are not defects: the old wording still has exactly one meaning.
   - „чл. 325, т. 1/2 КТ“ in КСО чл. 54б, ал. 3 and чл. 287, ал. 2: КТ чл. 325 became ал. 1 with ДВ 7/2012.
   - ППЗДДС § 3, ал. 3 ПЗР → „§ 1, т. 1 ДР“: § 1 became ал. 1 with ДВ 3/2007.
5. **Deliberate references (ks-voided, 3).** КСО § 4б ПЗР (ДВ 60/2011) was enacted after § 4а was voided (ДВ 45/2011), in order to deal with its consequences.
6. **A redirect rule is not a reference.** ЗАНН § 2 ДР is addressed to other acts.
7. **Kind.** ЗСВ § 31 ПЗР → Конституция чл. 130б, ал. 3, т. 2: the point existed (ДВ 106/2023) and was voided by КС Решение № 13/2024. The kind is ks-voided, not dangling.
8. **Reading.** In ППЗДДС чл. 81, ал. 1, т. 3 the trailing „от закона“ covers the whole list, so the citation is to ЗДДС чл. 6, ал. 3.
9. **Consolidation.**
   - ДВ 59/2022, § 42 is garbled in the ДВ HTML („§ 42. 18 към чл. 3“). It amends Приложение № 18; we read it as repealing ППЗДДС чл. 3.
   - „Алинеи 1 – 13 се изменят така“ (ДВ 20/2013, ППЗДДС чл. 79а) was not applied to the units below. That left a phantom reference.

Confirmed but worth noting: ДОПК „143¹¹“ (a misprint in ДВ for 143я11), ТЗ чл. 262р → „чл. 488а ГПК“ (the repealed 1952 ГПК), and ЗОП Приложение № 14 → „чл. 144, ал. 1, т. 11“ (meant чл. 149).

## What changes next

- The fixes are re-exported and certified, then re-sampled in round 2 together with the first lawyer round.
- Following docs/PEERS.md:
  - deliberate references and range members move out of the headline into their own counts;
  - every finding gets a VLRS timing class;
  - lawyer rounds use about 73 items per class with seeded controls, signed verdicts, and κ both between the lawyers and against our verdicts.
