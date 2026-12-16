# AI review round 2: engine causes behind false findings (379 dossiers, export-2026-12-16-49867038274)

Final tally after the НК re-judge: 342 holds, 30 false, 7 unsettled. Round 1's 4 zpkonpi-chl-108 verdicts were re-judged false: ДВ бр. 61/2025, § 55 (ЗИД на НК) changed ЗОНПИ чл. 108, ал. 1, т. 1 to cite чл. 114а – 114т, and the rebuild missed it because § 55 names the act by its current title.

## batch-0028–0029 (12/0/0, 5/3/0)
- ЗЗНН чл. 20, ал. 2: unit repealed and recreated with the same text (54/2023 → 86/2023 → 11/2024) read as misdirected.
- ЗЗНН чл. 30, ал. 2: „т. 8“ of приложение № 1 to КЗ (раздел II, буква А) read as own point.
- ЗЗНН § 1, т. 29 ДР: Combined Nomenclature ch. 27 note „т. 2, буква „е““ read as own.
## batch-0013–0015 (3/4/1, 13/0/0, 25/0/0)
- ЗКПО ДВ 110/2026 § 34: splitter lost article boundaries; text of чл. 260я42, ал. 3 (+ stray „аа)“ of 260я44) put under чл. 260я39, ал. 3 → false pending finding.
- ЗКПО чл. 43, ал. 7: range „ал. 1 - 6“ flagged after renumbering inside the range (ДВ 98/2018) though endpoints still enclose the same content.
- unsettled: ЗКПО § 1, т. 65 → НК чл. 303 old numbering (НК 55/2026).
## batch-0022–0024 (5/0/0, 22/0/0, 18/0/0)
- ЗСВ чл. 360з: rebuild dates the renumbering (ДВ 11/2023 § 21) 01.07.2025; § 25 says 01.07.2024 — check for a later deferral.
- Harness: dossiers often omit the repealing act's ДВ block (ДВ 32/2022 § 26 for ЗСВ чл. 164; ДВ 52/2007 § 7 for ЗППЦК чл. 44, 46) → reviewers can't quote the repeal. dossiers.py should include the block that repeals the target.
## batch-0025–0027 (11/6/1, 17/0/0, 11/3/0)
- ЗВД § 1а ДР: „т. 16, 17, 18, 21, 33 и 36“ of чл. 3 Регламент (ЕС) 2017/625 read as own points (6 findings).
- ЗВНАУА чл. 2, т. 2 and чл. 3, т. 1–2: citation itself marked „(отм., ДВ, бр. 44 от 2009 г.)“ → deliberate; engine should recognise the in-text marker.
- unsettled: ЗУСЕСИФ чл. 70, ал. 2 after the new т. 9 (ДВ 85/2017) — legislative intent.
- Harness: repeals by раздел/глава (ДВ 51/2020 ЗВД; 23/2024 § 21; 97/2012 § 57) missing from dossiers (same as 0022–0024).
## batch-0019–0021 (7/0/1, 4/0/0, 6/0/0)
- ЗППЦК: ДВ 8/2003 repealed чл. 18 „както и срещаните в закона позовавания на тях“ — engine doesn't apply this general "references repealed too" clause (unsettled чл. 126д, ал. 2; § 11, § 17 hold as spent anyway).
## batch-0004–0006 (7/1/0, 18/0/2, 12/0/0)
- ППЗДДС чл. 12, ал. 8: ДВ 6/2010 § 6, т. 3 replaces „по чл. 25, ал. 8“ but text reads „по реда на чл. 25, ал. 8“ → step not applied; loose match of the quoted words' tail.
- ТЗ чл. 262р, ал. 2 → „чл. 488а ГПК“ (2003 text): means ГПК 1952, engine reads ГПК 2007 — needs a time-aware act resolution (unsettled).
- unsettled: ЗАНН чл. 83а → НК чл. 303 in range 301–307 (НК 55/2026).
## batch-0010–0012: 36/0/0
## batch-0016–0018 (5/2/1, 9/1/15, 10/4/0)
- Misdirected check per range member not per range (ЗМИП чл. 96, ал. 5 → т. 2, 3; ЗОВСРБ чл. 28, ал. 5 → ал. 2) — same as ЗКПО чл. 43.
- ЗПООПЗПЕС чл. 64, ал. 3, т. 1: „по т. 2, т. 4, с изключение на буква „б“…“ — буква attached to own т. 1 instead of the т. 4 just cited (of чл. 23, ал. 1 named in lead-in).
- ЗППЦК чл. 110, ал. 8–9: ДВ 8/2003 § 8, т. 2 blanket „позовавания на тях“ not applied (same as 0019).
- Recipe: ДВ 25/2022 ЗПФИ repeals anchored to idMat 171269 (Закон за покритите облигации) not 171270; ДВ 71/2026 § 34 (ЗДКИСДПКИ чл. 222) attributed to ЗПФИ.
- ЗНАФ чл. 23: repealed by ДВ 103/2009 and again ДВ 59/2010 after КС Решение № 8/2010 (ДВ 43/2010) probably voided the 2009 law — check timeline.
- 15 unsettled are НК numbering (rule 5) → settle once whether ДВ 55/2026 kept the numbering.
## CORRECTION (main): rule 5 was wrong
data/seeds/nk.txt header: „изм. ДВ. бр.55 от 16 Юни 2026г.“ — an ordinary amendment, not a re-enactment. НК numbering unchanged (чл. 303 „отм. - ДВ, бр. 74 от 2015 г.“). Re-judge every НК-based unsettled verdict (round 2) and the 4 zpkonpi-chl-108-al-1-t-1--r1…r4 set unsettled in round 1.
## batch-0007–0009 (4/4/0, 6/0/0, 7/2/0)
- КС Решение № 3/2019 (ДВ 23/2019): voids ЗДСл чл. 84а, ал. 1, т. 1 and чл. 103, ал. 1, т. 4 only „в редакция след промените, осъществени с § 14“ → earlier wording stays; engine voids the whole unit (3 false).
- ЗК 2018 § 10 ПЗР amends § 145 of ЗИД на ИК (ДВ 39/2016); engine resolved to ЗЕУ named inside the replaced words.
- ЗК Приложение № 1 replaced by ДВ 17/2026 § 41 („Приложение I към чл. 4, т. 2“) not applied.
- ЗДДФЛ чл. 22г, ал. 7: range „ал. 1 – 6“ re-filled by new ал. 5 (2022) — same range-misdirected family.
- ЗК § 14 (ДВ 85/2020) deferral to 31.12.2023 ignored (start date 01.01.2022 wrong).
- ЗКФН чл. 17а, ал. 5: break dated 2025 (capitalisation step) instead of ДВ 34/2015.
