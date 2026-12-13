# Round 0: AI reviewers (2026-12-13)

**Reviewers in this round are AI agents, not lawyers.** The round follows the protocol
(review/README.md): double-blind, two reviewers per item, a third for disagreements. Its purpose is
to find errors in the reading before lawyers see the findings. It **doesn't count towards the
Доказано bar**: methodology §4 requires human review, so no finding's tier changes because of this
round. Its upheld disputes are corrections like any other.

- **Export:** main at 56832fe (13 acts, judged on 2026-12-13).
- **Sample:** `murtvi review sample`, seed 20261213, 125 items: all 85 findings, plus 40 references
  judged in order. Files: `sample.jsonl`, `answers.jsonl` (with reasons and sources) and
  `score.json`.
- **Reviewers:** AI-A and AI-B (one per batch each), and AI-C as adjudicator. They used only
  dv.parliament.bg and constcourt.bg.

## Results

| Kind | Confirmed | Disputed | Precision | Wilson 95% |
|---|---|---|---|---|
| repealed | 52 | 2 | 96.3% | 87.5–99.0% |
| misdirected | 8 | 1 | 88.9% | 56.5–98.0% |
| absent | 6 | 0 | 100% | 61.0–100% |
| ks-voided | 3 | 0 | 100% | 43.9–100% |
| **dangling** | **4** | **9** | **30.8%** | 12.7–57.6% |

- **Misses:** 0 of the 40 references we judge in order had a defect (Wilson upper bound 8.8%).
- **Agreement** between the two first reviewers: 97.6% raw, Cohen's κ = 0.86 (125 pairs).
- **Adjudicated:** 3 items. One was a sampler bug that gave an item no day, fixed in c02fb5a.

## Upheld disputes (corrections)

| Finding | Error | Fix |
|---|---|---|
| ППЗОП чл. 65, ал. 1, т. 2 (r1–r4) | „чл. 79, ал. 1, т. 7 и 8 и чл. 164, ал. 1, т. 9 и 10“ continues т. 1's „… от ЗОП“: these are ЗОП articles, not ППЗОП ones | When a citation without an act dangles in this act, fall back to the act the previous sibling point names |
| ЗСВ чл. 175б, ал. 2, т. 2 and т. 4 (r5, r6) | „по т. 3 – 6“ follows „имуществото по ал. 1“: it means ал. 1, т. 3–6 (ал. 2 has only т. 1–4) | When the self-reading dangles and the sentence named „ал. N“ before, read the points under ал. N |
| ГПК ПЗР § 2, ал. 5 (r4) | „чл. 218а, ал. 1, буква „а““ is a transitional reference to the repealed ГПК of 1952 („по досегашния ред“) | Transitional references „по досегашния ред“ to a unit the new code never had resolve to the repealed act (out of corpus) |
| ЗОП ПЗР § 29, т. 1 (r2) | ДВ бр. 86/2018 repealed чл. 39, and its § 127 edited § 29, т. 1 on the same day while repealing т. 2–3: the reference was kept on purpose | A unit that the act repealing its target edits on the same day is kept on purpose: not a finding. Also, the finding's ДВ anchor pointed to idMat 116448 (a ЗИД of ДОПК); the ЗОП text is idMat 100862 |
| ГПК чл. 329, ал. 2 (r3) | After КС Решение 11/2024 voided чл. 78а, ДВ бр. 55/2025 § 3 created a new чл. 78а on the same subject (mediation costs) | Not misdirected when the replacing text is enacted as a successor on the same subject. The kind needs a successor test |
| ЗСВ ПЗР § 8 (r2) | ДВ бр. 1/2011 § 44 inserted a new чл. 164, ал. 3 and renumbered the old ал. 3–4 as ал. 4–5; it didn't repeal ал. 3. The reference has been misdirected since 04.01.2011, and the new ал. 3 was repealed by ДВ бр. 32/2022 | Fix the renumbering in ЗСВ's recipe, then re-judge |

## Other errors found (not verdicts)

- **Month terms ended a day late.** „N месеца след обнародването“ was counted from the day after the
  issue. Under ЗЗД чл. 60, ал. 2 it ends on the date matching the issue date: ДВ бр. 32/2022 takes
  effect on 27.07.2022, not 28.07. Fixed on branch fix-months; it merges after its export diff.
- ДВ printing slips the findings report correctly, as written: ДОПК чл. 278д („чл. 143¹¹“, meant
  143я¹¹) and чл. 142я7, ал. 6 („чл. 142“, meant 142я). ЗЗЛПСПОИН: ДВ бр. 84/2023 § 77 creates „ал.
  1, т. 6“, where ал. 2 was meant.
- СК чл. 82, ал. 1, т. 1: the history doesn't show the ДВ бр. 106/2023 § 6 event that removed it.
- ГПК ДВ бр. 11/2023: one reviewer couldn't trace why чл. 360з takes effect on 01.07.2025 rather
  than 01.07.2024. ДВ бр. 67/2024 postponed it, as the other reviewer confirmed.

## What follows

Once the corrections are fixed, the dangling kind is re-sampled in the next round. Lawyers review
from launch, in round 1. Only their round can promote a kind to Доказано.
