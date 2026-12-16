# AI review round 1: engine causes behind false findings (518 dossiers, export-2026-12-16-49827738351)

313 holds, 197 false, 8 unsettled. Each item is a cause for the engine lanes; ids are in data/review/ai.

## from review batches 0004–0006
- ЗАДС, ДВ бр. 95/2009: § 43 creates раздели VIа–VIв with a new чл. 74–76, and § 44 repeals "досегашните чл. 74, 75 и 76" in раздел VI. The engine applies the repeal to the new articles too (false: zads-pzr-par-12-t-1--r184..186). Fix: „досегашните“ scopes a repeal to the units as numbered before the same law's earlier §§ took effect.
- Same law: чл. 67–73 get the wrong repeal source (бр. 95/2009 § 44, from 2010-04-01); the real one is бр. 19/2011 § 7, т. 8 (раздел VI repealed). Findings hold anyway.
- Dossier gap: ДВ бр. 102/2022 § 7 (ЗАДС чл. 33, ал. 2 repeal) had no block in the dossier.
## from review batches 0022–0024
- ЗНФО, ДВ бр. 79/2024 § 65, т. 4: creates чл. 65, ал. 8–11, but ал. 8's text has no opening „, so the parser dropped it (9 false). Same class as „Създават се ал. 8 – 11“ without its opening quote.
- „чл. 103, ал. 3 от закона“: „от закона“ points to the act named just before it (ЗПФ), not to the citing act (ЗОД).
- A spent amending §, e.g. § 5 ПЗР ЗОД, which deleted words from ЗДД чл. 39 in 2005: the later repeal of чл. 39 breaks nothing. Keep spent amending provisions out of findings.
- „т. 1, 2 и 3, 50 на сто“: the 50 is a percentage, not a точка.
- EU acts and treaties read as the act's own: Решение № 406/2009/ЕО чл. 2; Регламент (ЕС) 1031/2010 „Член 18, параграф 3“; Хагски акт 1960 чл. 8.
- „чл. 398, ал. 2“ belongs to the ГПК, named earlier in the same sentence.
- ЗПФКПП „чл. 3, ал. 3“ is its own article, but the engine sends it to the НК (×3; known).
- Born-broken timing wrong: ЗОБВВПИ чл. 135, ал. 1, т. 8, range „т. 5 - 8“. It is broken since the 2019 repeal of т. 6–7, not since бр. 99/2026, which only renumbered.
- ЗПФ чл. 37, ал. 1, т. 4: ДВ бр. 12/2021 § 20 renumbered ал. 3 to ал. 4, so the explanation is wrong (misdirection, not gone).
## from review batches 0016–0018
- A citation inside an annex to „т. N от раздел I“ means the annex's own раздел, not an act named later in the sentence (ЗК прил. 4 ×2).
- „т. 8 и 9 от раздел I“ was resolved to раздел II (ЗК прил. 4, ×6).
- An act named only inside quoted words that are being replaced was taken as the target (ЗК2018 ДР § 10).
- Annex replacement in ДВ бр. 17/2026 § 41 („Приложение I към чл. 4, т. 2“) not applied.
- EU acts read as the act's own: „от посочената директива“ (Директива 2009/72); Делегиран регламент 2016/161 (ЗЛПХМ ×4).
- Typo „с заменят“ for „се заменят“ in ДВ бр. 62/2019 § 5, т. 4 (ЗКН).
- ЗЛПХМ чл. 228: ДВ бр. 60/2011 § 28, т. 5 quotes old words that don't match the rebuild exactly, so it was skipped and бр. 67/2020 failed after it.
- „се изменя така.“ ending in a period instead of a colon, ДВ бр. 102/2012 § 82 (ЗЛПХМ ×2).
- A unit repealed and created again before the citing text was published: the reference is live, not misdirected (ЗЛПХМ чл. 284е, 284ж ×2).
- Deferred entry into force („6 месеца след…“) ignored: wrong broken-since dates (ЗЛПХМ ПЗР § 10, § 19).
## from review batches 0013–0015
- „списъка по чл. 10, ал. 2“ is ЗЕЗР's own article, but the engine reads it as the НК's (same class as ЗПФКПП).
- EU acts read as the act's own: „параграф 2, букви б и в“ of Приложение IV, Регламент 999/2001 (ЗФ ×2); „чл. 5, точка 16, буква б“ of Регламент 952/2013 (ЗФ).
- „ал. 14“ in ЗФИ чл. 48 is a range dash lost in ДВ's electronic text (ал. 1 – 4). Flag citations to an алинея past the article's last one as possible lost dashes.
- „навсякъде“ / a repeated phrase replaced in only one occurrence: ДВ бр. 13/2017 § 56, т. 3 „а“ (ЗГ чл. 56 ×2; known).
- A deletion listing non-contiguous words: ДВ бр. 60/2015 § 45, т. 1 (ЗГ). Apply it per listed item.
- „органите по ал. 3“ is the act's own алинея, not that of an act named after it (ЗХУ чл. 82).
## from review batches 0028–0030
- ЗППК чл. 51, ДВ бр. 27/2016: points т. 1–3 are published only as an image (DVPics/2016/27_16/27_zak_rum.png), so the text cannot be parsed. Needs a manual text patch or OCR of the image.
- „(4 )“ with a space, ЗПУО чл. 283 (fixed on scale-fp / scale-precision).
- ЗЗП, ДВ бр. 57/2015: Раздел II (ADR, чл. 181а–181р) apparently not created (2 false).
- An алинея without an article inside an ЗИД: „ал. 8“ means ЗКИ чл. 56, ал. 8, created by the same ПЗР; the engine read it as the ЗПКОНПИ.
- ЗРАСРБ, ДВ бр. 30/2018 § 31, т. 2: points created inside a word replacement (20 false; scale-precision says this is healed, so verify).
## from review batches 0001–0003
- ЗЗП чл. 186, ал. 4–5 (ДВ бр. 13/2026 § 15) not applied, so ГПК findings are false (×3).
- ЗТРРЮЛНЦ чл. 19: ДВ бр. 50/2008 § 8 (creates ал. 4–5) and бр. 38/2019 § 1 (renumbering) not applied; the rebuild shows it as never amended.
- „19 г“ with a space, ЗА: ДВ бр. 97/2012 § 16 creates чл. 19б, 19в, 19г (×9 false).
- ЗАДС, ДВ бр. 95/2009: чл. 73а–73н never created (×4); together with the § 44 „досегашните“ issue, this law's rebuild is unreliable.
- ЗАДС, ДВ бр. 97/2017 § 41, т. 36 (чл. 103в becomes ал. 1, new ал. 2) not applied. Wrong start date too: only т. 17 „а“ starts on 2019-05-20; the rest starts 2018-01-01. Per-point entry into force is ignored.
- ЗАДС, ДВ бр. 98/2018 § 43, т. 29: „досегашната ал. 8 става ал. 17“ is missed, so a numbering collision is reported wrongly (×3). Also бр. 98/2018 § 43 is wrongly attributed to чл. 107ж, ал. 2.
- Dossier label: ДВ бр. 60/2019 § 3 is named „ЗИД на ЗДБРБГ“ but is the State Budget 2019 amendment law (cosmetic).
## from review batches 0019–0021, 0025–0027
- Possible curated НК bug (zpkonpi ×4): the rebuilt НК „чл. 108а“ holds the text of чл. 108, ал. 2 (герб), and чл. 108а, ал. 1–3 and чл. 109, ал. 3 are missing. Verify; this is curated data.
- A list ending at т. 25 with „… от Наказателния кодекс“: every point's citations belong to the НК, but the engine got т. 1 right and т. 4 wrong (ЗПКОНПИ).
- „§ 1, т. 6 от ДР на ЗКИ“ is § 1, ал. 1, т. 6 (fixed on scale-fp).
- ЗППК чл. 51 points published only as an image (again).
- ДВ бр. 83/2003 § 4, т. 2/3: item numbering out of order („2. В чл. 10 се създава т. 7:“ / „3. „7. …“), ЗЛЗ.
- „така.“ ending a lead-in, ДВ бр. 102/2012 § 82 (again).
- Misspelling „Кодека на труда“ is not recognised as КТ.
- Annex replaced in full, ДВ бр. 20/2012 § 3 (ЗМ2005 прил. 1).
- ЗМГО, ДВ бр. 24/2026 § 73, т. 9: a word change in a newly renumbered алинея is not applied.
- ЗМСФТ, ДВ бр. 54/2025 § 19, т. 2: „навсякъде“ change of „т. 7 и 12 – 39“ → „12 – 37“ with a deferred start (1.07.2026) not applied (×4).
- Deferral clauses (ЗППИ § 8 ПЗР, ×15): units not yet in force are pending, not broken. I set them to false. The engine should not flag references to units whose start date is still ahead.
## from review batches 0031–0034
- ЗТ2013, ДВ бр. 17/2020 § 124, т. 17–18: „чл. 80, т. 1“ → „т. 90“ in § 1, т. 67 and 68а not applied (×11).
- An act named after an „(отм., ДВ, бр. 44 от 2009 г.)“ note, ЗВНАУА → ЗАДС (×7; fixed on scale-fp).
- An act's own article read as the НК's: ЗУБ „чл. 12, ал. 1, т. 1 – 3“ (×3).
- „чл. 28, ал. 8 Закона за …“ with no „от“ (ЗТМТМ; known).
- „ал. 1, 2и 3“: a typo glued to a number.
- A bare алинея belongs to the article cited before it (ЗУО чл. 157 → чл. 133).
- „ал. 1“ is the act's own, though ЗСОМФ is named later (ЗЗ чл. 183).
- „става ал 7.“ without its dot (ЗВР; fixed on scale-fp).
- Born-broken date wrong: ЗУО чл. 81, ал. 6 has been broken since 2018/2021 under its old number ал. 5.
- Dossier gaps: ЗКПО бр. 26/2025 § 27 cut off; ЗВПКИИП чл. 74, ал. 3 cut off after т. 1.
- НК is seeded from ДВ бр. 55/2026 (new text in force 20.06.2026). Old-numbering citations to НК чл. 108а etc. in other laws (ЗПКОНПИ) need a check against the new НК.
## from review batches 0007–0012
- An act's own article read as an act named later in the sentence: ЗДДС „по чл. 46, т. 4“ (read as ЗВЕРБ); ЗЕС „по буква „б“ / „в““ (read as ДОПК).
- ЗЕ, ДВ бр. 38/2018 § 36, т. 4: „Алинея 3“ written out in words is not swapped.
- A hyphen vs an en dash when matching words: „и т. 8 – 12“ vs „8 - 12“ (ЗЕ чл. 139а). Normalise dashes when matching.
- „чл. 38г, ал. 1, 38д, 38е, 38ж или 38з“: the items after an ал. are articles (×4; known).
- A recreated article's unnumbered first paragraph is not recognised as ал. 1; the old repeal carries over (ЗЕ чл. 209).
- ЗЕ чл. 35: a move from ал. 1 to ал. 2 is missed, and ДВ бр. 49/2007 § 5, т. 5 is not applied.
- ЗЕ чл. 40: the 2006 numbering collision is carried past the full rewrite in ДВ бр. 54/2012 § 33 (×3). A full rewrite must reset the collision.
- „Чл. 251г.1“ with a dot, ЗЕС (×8; known).
- Ranges written after a member was repealed („чл. 324 – 334б“ in 2021, after чл. 332 was repealed in 2018) are not broken. Compare a range's written date with each member's repeal date.
- „ал 2, т. 4“ without its dot inside a citation (ЗЕС чл. 93).
- ТЗ чл. 655 has no text in the rebuild (a parse gap).
- Dossier gap: ДВ бр. 84/2023 § 68, т. 10 (ЗИД на ЗМИП, which repeals НК чл. 320, ал. 2) is not in the dossiers.
## from review batches 0035–0037
- ЗЗ, ДВ бр. 98/2010 § 79: „чл. 228б“ → „чл. 228в“ in чл. 229 not applied.
- A range member re-created as a new article of the same kind is not misdirected (ЗЖ чл. 53а).
- ЗЗНН, ДВ бр. 11/2024 § 2: re-creates чл. 18, ал. 1, т. 2–3 and creates ал. 3; not applied (×3).
- ЗЗП, ДВ бр. 57/2015: чл. 181м and 181н (раздел ADR) never created (×4; known).
- ЗЗП, ДВ бр. 58/2026 § 1: new раздел IV, чл. 68н–68п, not created (×4).
- ЗЗП, ДВ бр. 13/2026 § 6 repeals раздел I „с чл. 69 – 103“, but the engine also removed чл. 103б–103в, which are in раздел II (×2). A repeal of a раздел with an article range must stay within the range.
- ЗЗП, ДВ бр. 13/2026 § 15: the new чл. 186 is not applied, so a collision is reported wrongly; a new чл. 186б is not created (kind wrong).
- ЗЗНСРПЖ чл. 39: misdirected since the ДВ бр. 27/1998 renumbering, not since 2026.
