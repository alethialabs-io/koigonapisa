# AI review round 5: causes of false findings

The dossiers came from scale run 50219637637 (pool `unreviewed`, from batch 50207362377, export-2026-12-17-50207362377).
31 findings in 5 batches. The reviewer is claude, dated 18.12.2026.

Tally: **21 holds, 9 false, 1 unsettled.**

One verdict was changed by the coordinator: `zchrb-chl-33k-al-23--r4` from holds to unsettled. The citation leaves out „т. 1“, but the addressee is clear from the context, so the citation is elliptical, not broken. The rule for doubt applies.

## Causes of the false findings

1. **ЗРА: the rebuild has no ДР § 1.** ДВ бр. 59/2012 restated the definitions and бр. 102/2012 amended them, but the rebuild holds no ДР units. Every citation into them is flagged (`zevi-chl-5-al-5-t-3--r1`).
2. **ЗЗЛД: ДВ бр. 17/2019, § 43 was never applied.** It restated § 1 ДР, so the rebuild has no § 1 at all (`zdans-dr-par-1-t-10--r1`).
3. **ЗЧРБ чл. 44: ал. 7–9 are lost.** ДВ бр. 37/2003, 36/2009, 97/2016 § 45 and 97/2017 („алинеи 8 – 10 се изменят така“) are involved. The text the rebuild shows as ал. 10 is the real ал. 8 (`zchrb-chl-46a-al-5--r5`).
4. **ЗГ: a deletion matched only the exact string.** ДВ бр. 60/2015, § 45 struck words from § 42, т. 2 ПЗР, but „чл. 183, ал. 2, т. 3“ sits between them in the rebuilt text, so the deletion was not applied (`zg-pzr-par-42-t-2--r5`).
5. **ЗНЗ чл. 30а, ал. 2: a bare „т. N“ was resolved to the wrong алинея.** The points of the алинея refer to ал. 1 („по т. 8 и 9“). The OCR also ran т. 2 and т. 3 together („З.по“) (`znz-chl-30a-al-2-t-2--r12`).
6. **ЗРА чл. 89: a range end that was already repealed when the range was written.** „чл. 56 - 78“ comes from ДВ бр. 94/2005, § 110, the same law whose § 99 repealed чл. 78. The new чл. 78 of бр. 55/2018 is not an offence, so it should not make the range misdirected (`zra-chl-89--r57`).
7. **ЗЕ чл. 152, ал. 1: a lost dash.** „т. 13, 5, 6, 8 и 9“ should be „т. 1 – 3, 5, 6, 8 и 9“: ЗЮЛНЦ чл. 18, ал. 1 never had a т. 13. The dv.parliament.bg HTML of бр. 107/2003 itself reads „т. 13“, and the printed PDF was not checked (`ze-chl-152-al-1--r3`).
8. **ЗЕС чл. 73, ал. 4, т. 1, б. „г“: the act named after a comma was attached to the range before it.** In „чл. 251б – 251и, Закона за защита на личните данни и Регламент (ЕС) 2016/679“ the articles are ЗЕС's own (`zes-chl-73-al-4-t-1-b-g--r1`, `--r2`).

## Notes

- **The ЗА (1998) renumbering in ДВ бр. 57/2016, § 3** (чл. 19, ал. 6 → ал. 7) is confirmed. The misdirected citations from ЗЛПХМ, ЗБИЯЕ, ЗП and ЗЗП hold.
- **`zf-pzr-par-6--r1` holds, but its date is wrong.** It is shown as broken since 11.07.2006, but чл. 14 ЗФ was in force from 01.01.2007 to 17.06.2008.
