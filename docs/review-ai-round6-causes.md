# AI review round 6: causes of false findings

The dossiers came from scale run 50269772257 (pool `unreviewed`, from batch 50236156328, export-2026-12-17-50236156328).
7 findings in 1 batch. The reviewer is claude, dated 18.12.2026.

Tally: **3 holds, 4 false, 0 unsettled.**

## Causes of the false findings

1. **ЗРА § 11 ПЗР: an amending provision lost its article, and its instructions were read as citations.** In ДВ бр. 41/2001 the OCR reads „511. Вчл. 60 от Закона за стоковите борси и тържищата …“ for „§ 11. В чл. 60 …“. Because „В“ is glued to „чл.“, the lead-in's чл. 60 is lost. Its points „Създава се нова ал. 4“ and „Досегашната ал. 4 става ал. 5“ were then read as citations of a bare ал. 4 and ал. 5 of ЗСБТ, which match no unit. They are instructions that create and renumber алинеи of чл. 60 ЗСБТ, not references to them. Two fixes would each remove the findings: split „Вчл.“ into „В чл.“, and never cite the unit that a „създава се“ or „става“ instruction acts on (`zra-pzr-par-11-t-1--r1`, `zra-pzr-par-11-t-2--r1`, `zra-pzr-par-11-t-2--r2`).
2. **ЗРА § 5, т. 1 ПЗР: an OCR'd алинея number was dropped, and the next citation's алинея was attached to the article before it.** ДВ бр. 41/2001 reads „наредбите по чл. 18, ал. |ичл. 21, ал. 5“ for „чл. 18, ал. 1 и чл. 21, ал. 5“. The engine read the target as чл. 18, ал. 5. The наредба is in чл. 18, ал. 1 of 2001, and ал. 5 has none. „|“ for „1“ and „и“ glued to „чл.“ are both common OCR errors in this issue (`zra-pzr-par-5-t-1--r2`).

## Notes

- **The three holds are spent provisions.** § 5, т. 2 ПЗР ЗРА cites чл. 18, ал. 3, repealed by ДВ бр. 59/2012, § 16. Here the engine read the OCR'd „ал. З“ correctly as ал. 3. § 3, ал. 6 ПЗР ЗЗЛД cites чл. 3, ал. 1 and чл. 22, ал. 1, whose articles were repealed by ДВ бр. 17/2019, § 2 and § 24. ДВ бр. 17/2019 does not amend § 3 ПЗР of the 2002 law (checked on dv.parliament.bg, idMat=135056).
- **`zzld-pzr-par-3-al-6--r1` targets the whole чл. 3.** The OCR „ал. Ге“ (for „ал. 1 е“) lost the алинея. The finding is still right, because the whole article is repealed.
- The text of § 5 and § 11 ПЗР ЗРА was read in `data/dvpdf/auto/2001-041-15.txt`, the OCR of ДВ бр. 41/2001 already in the repo.
