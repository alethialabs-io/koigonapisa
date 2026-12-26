# Scale: every law in force

Milestone M7, issue #137. Curated acts (a person writes the recipe and checks the engine's
work) stay as they are. Next to them, every other law in force with a ДВ HTML base is built
automatically and published as **automatic**.

## Numbers

Batch of 2026-12-15 (export and certify: scale run 49682329454, prerelease
`export-2026-12-15-49682329454`, named by `data/export.json`; per act:
`data/bulk/batch-report.md`).

| | |
|---|---:|
| Laws and codes in force (census, ДВ law index of bulk run 49656831806) | 358 |
| matched to a curated act (the 34 curated acts include 2 правилници) | 32 |
| built automatically (ДВ HTML base, not curated; ЗС left to `corpus-zs`) | 190 |
| held back: more than 10 % of steps not applied | 20 |
| held back: a § outside any zone (4), build error (1, a ЗИД the census took for a law) | 5 |
| **published automatic** | **165** |
| not built: promulgated before ДВ HTML (2003) / promulgation not found | 131 / 4 |

The census of the first batch had 371: it missed repeals written as a list, „Този закон
отменя: 1. Закона за … (обн., …);“ (the acts in the accusative). Read since bulk run
49656831806, 13 laws leave it, among them the ЗОПДНПИ of 2012 (repealed by ЗПКОНПИ, ДВ бр.
7/2018, § 3, т. 1: 13 of the 40 findings of the first sample were its чл. 22, a list of НК
articles) and the Закон за управление при кризи (repealed by ЗОВСРБ, ДВ бр. 35/2009, § 2,
т. 3), the election laws the Изборен кодекс repealed, ЗПЧП and ЗПРКИ. The ЗПКОНПИ itself is
in force under the title ДВ бр. 84/2023 gave it (Закон за отнемане в полза на държавата на
незаконно придобито имущество); no ДВ note names it so yet, so the census keeps its old
title (known limit).

Automatic acts published: 111,254 units, 80,808 references, 29,062 amendment steps; failed
steps per act median 0.8 % (74 acts 0 %, max 10.0 %). Findings 461: repealed 240, dangling
152, misdirected 37, absent 24, ambiguous 7, КС-voided 1; all „За проверка“ (the cap; 80
of the findings that involve an automatic act would be „Вероятно“ under the finer rule),
„Потвърдено от юрист“ 0. A § cited without its zone: 25 placed, 4 left unresolved.

Whole corpus (199 acts): 747 findings and 126,155 reference verdicts kernel-checked,
0 unchecked; 4,762 Lean modules (181 MiB).

Curated acts, against main's export: 7 new findings, all „За проверка“, where a citation
that used to point outside the corpus now resolves into an automatic act (ГПК → ЗТР чл. 19,
ал. 6 and ЗЗП чл. 186, ал. 4–5 ×3; ЗДДС § 15е → ЗВЕРБ чл. 46, т. 4; ЗДДФЛ § 10а, ал. 2 → ЗЗ
§ 3 ПЗР), one ЗКИ finding whose reference id moved (чл. 76, ал. 9, r3 → r5), and the 8
findings the resolver fixes healed. Against the batch before them (d149efa, scale run
49653142030, compare run 49691400665): 0 new, 8 healed, 0 changed:

| finding | was | why it is gone |
|---|---|---|
| ЗПФИ чл. 191к r8, r17, r18, r19 → чл. 192а; чл. 222, ал. 3; чл. 231, ал. 3, 4 | dangling / repealed, „Вероятно“ | the list „не се прилагат чл. 72, …, чл. 231, ал. 3 и 4 и разпоредбите относно преобразуване съгласно глава шестнадесета, раздели II и V от Търговския закон“ is the ТЗ's: the act after parts of it closes the list |
| ЗПФИ ДР § 1, ал. 1, т. 14 → чл. 4, ал. 1, т. 6 | dangling, „Вероятно“ | ЗПФИ чл. 4 has points and no алинеи: „чл. 4, ал. 1, т. 6“ is чл. 4, т. 6, which exists |
| ЗПФИ ДР § 1, ал. 2 → § 1, ал. 1, т. 42 | repealed, „За проверка“ | deliberate (`repealed-together`): the ДВ issue that wrote ал. 2 repealed т. 42 |
| ЗКИ чл. 103б, ал. 4 → чл. 103, ал. 3 | repealed, „Вероятно“ | deliberate (`repealed-together`): the ДВ issue that wrote чл. 103б, ал. 4 („чл. 103, ал. 3 – 6 и 19“) repealed ал. 3 |
| ЗМИП чл. 123а, ал. 2 → чл. 14 | repealed, „За проверка“ | deliberate (`repealed-together`): the ДВ issue that wrote ал. 2 („чл. 12 – 15“) repealed чл. 14 |

The last three are a judgement: the rule `repealed-together` now also covers a citing unit
written by the ДВ issue that repealed the cited one (the legislator wrote both at once). A
reviewer who reads such a list as a slip rather than intent can narrow it back
(`_kept_on_purpose` in `export/build.py`). Round 2 had also added three ЗДДФЛ findings („т.
23, 24, 27 от КСО“ in чл. 73, ал. 1, т. 4, really ЗДДФЛ чл. 13, ал. 1's points); round 3
removed them again and they are not in this export.

Wall time on free runners (16 per sharded stage):

| Stage | 34 curated acts | 230 acts (first batch) |
|---|---:|---:|
| plan + prefetch (raw cache hit) | 0.5 min | 1.5 min |
| prepare (rebuild from ДВ), 16 shards | 1 min | 3 min |
| judge, 16 shards + index | 4 min | 11 min |
| certify plan (emit Lean, one runner) | 6 min | 16 min |
| layer 1 / Facts / layer 3 | 7 / 1 / 3 min | 13 (cold) / 3 / 12 min |
| **export + certify** | **15 min** (one runner: 86 min) | **about 1 h** |

The final batch (199 acts, scale run 49682329454): 56 min from request to published asset.

Short names (first census): 109 of 371 laws get their form from ДВ texts; 10 differ from the initials
(ЗДвП, ЗДСл, ЗДДС, ЗДДФЛ, ЗСмП, ЗОбС, ЗИНЗС, ЗЗДете, ЗОАРАКСД, ЗЗЛЗНП). Forms seen only in
правилници, наредби or court practice (e.g. ЗСч) are not in the crawl, which read laws and
КС decisions only; such acts keep their initials, marked `from: initials` in `shorts.json`.

Known limits: the census took one ЗИД for a law; the renamed ЗПКОНПИ keeps its old title;
a step the rebuild misses (a „навсякъде“ replacement applied once, points after a „:“ lost,
„(4 )“ with a space) still makes a few dangling findings; the web loads every act into memory (bounded loading is on
`web-scale`); held-back acts are listed in `index.heldBack`, not yet on /pokritie.

## Precision of the automatic findings

Four samples, each of 40 findings drawn at random (`scripts/precision-sample.py`, scale.yml
`job=sample`), each finding read by an AI reader (no lawyer) against the ДВ lines the job
prints: the citing provision, the target article in the promulgated text and in every
amending law of the target act's recipe. Unsettled counts as false. Nothing becomes
„Потвърдено от юрист“. Rounds 1–3 draw from what would be „Вероятно“ under the **finer
rule** (below), computed from the export's step logs with the cap on (`pool=finer`), and
20 more from the other findings that involve an automatic act, „За проверка“ either way
(`n_signal`).

| Round | Export (scale run) | Seed | Pool | „Вероятно“: true / 40 | „За проверка“: true / 20 |
|---|---|---|---|---:|---:|
| 0 | 49639880833 (first batch) | 20261215 | 279 „Вероятно“, citing act automatic | **7** (17.5 %) | — |
| 1 | 49657484113 (census fixed, resolver round 1) | 20261216 | 144 finer, 366 other | **18** (45 %) | 11 (55 %) |
| 2 | 49669929607 (resolver round 2) | 20261217 | 86 finer, 387 other | **28** (70 %) | 13 (65 %) |
| 3 | 49682329454 (resolver round 3, published) | 20261218 | 80 finer, 387 other | **35** (87.5 %) | 11 (55 %) |
| 4 | 49707107166 (cross-act misdirection, #143) | 20261219 | 102 finer, other | **35** (87.5 %) | 7 (35 %) |
| 5 | 49791664849 (held-back laws, 177 automatic) | 20261220 | finer, other | **31** (77.5 %) | 8 (40 %) |
| 6 | 49810066946 (laws before 2003, 190 automatic) | 20261221 | finer, other | **33** (82.5 %) | 8 (40 %) |
| 6b | 49837124565 (round-5 fixes, held-back phase 4, on a750d03) | 20261222 | 148 finer, 369 other | **29** (72.5 %) | 11 (55 %) |
| 7 | 49907600692 (round 2 of precision, on 2956e0e) | 20261223 | 60 finer, 302 other | **36** (90 %; 0 false, 4 unsettled) | 17 (85 %) |
| pre-2003 r2 | 49963538539 (44 laws from the PDFs, 217 automatic, on 92e787f) | 20261225 | finer, other | **37** (92.5 %; 0 false, 3 unsettled; 33 if the 4 verdicts on cut-off ДВ text are left out) | 18 (90 %) |

Sample runs: 49652184560, 49668414486, 49680690388, 49691396452, 49762525555, 49801051726, 49823721438 (artifact
`precision-sample`, 30 days). **Round 3 is below 90 %, after three rounds: the cap stays,
every finding that involves an automatic act is „За проверка“** (`AUTOMATIC_PROBABLE =
False`).

What each round found and what changed after it:

- **Round 0** (table below): 27 of 30 false ones were another act's provisions read as the
  citing act's own. Fixed for round 1: the census reads repeal lists (ЗОПДНПИ, ЗУК and 11
  more out); a list closed by parts of another act („… и глава шеста на Закона за
  концесиите“) or by „от същия закон“ after a proposal is that act's; points under a
  lead-in naming one other act or crimes („престъпление по:“), and before a last point
  ending in an act, are that act's; EU annexes („Приложение І на Регламент …“), parts
  named after „приложение № 2, раздел IV,“, „Конвенция FUND'92“, „Митническия кодекс на
  Съюза“ and every law of the census outside the registry are out of scope; a repealed
  act's name stops before the next citation (ЗПУО); „ВЗакона за …“ (a space lost in ДВ's
  HTML) still amends another act (ЗНСО).
- **Round 1**: 20 false, 2 unsettled. Points of another act lost their article („т. 10 – 13
  и 17 от същия закон“ after „чл. 5, ал. 2“ of the ЗОП, 3; ТЗ чл. 165, 4); lead-ins naming a
  law outside the corpus (ЗООС, 2); a chapter of the АПК taken to close a list it did not
  (ЗРАСРБ); „букви е, както следва“ read as a буква (ЗТ); a § of the ДР cited from the ПЗР
  (ЗПО); „чл. 27, ал. 1, т. 3“ of an article without алинеи (ЗКС); transitional rules of a
  law that repealed what they name (ЗПК, 2); a point recreated after a failed step (ЗЗНН);
  and 5 of the 40 were range members, already „За проверка“ (a pool bug, fixed). Fixed for
  round 2, and the finer rule now also leaves out findings on partial facts.
- **Round 2**: 8 false, 4 unsettled (three because the sample cut long ДВ texts: it shows
  up to 4,000 characters since). False: „от същата наредба“ read as the law cited in
  between; „чл. 44, втори параграф“ of an EU regulation; „по ал. 1 съгласно този закон“ not
  completed to the citing article; a bare „е“ after quoted letters read as a буква; three
  rebuild faults (a renumbering read as a drop, a recreation). Fixed for round 3, except the
  rebuild faults.
- **Round 3**: 5 false, none unsettled. One is the resolver („наредбата по чл. 28, ал. 8
  Закона за насърчаване на заетостта“, no „от“); four are the rebuild: a „навсякъде“
  replacement applied to one occurrence (ЗГ чл. 56), points after a „:“ lost (ЗППК чл. 51),
  „(4 )“ with a space not read as ал. 4 (ЗПУО чл. 283), a unit the citing law itself
  recreates from a later date (ЗЕВИ чл. 67а). 25 of the 35 true ones are spent transitional
  or entry-into-force provisions.
- **Round 4** (the batch with cross-act misdirection, phase 3): 5 of 40 not true, 1
  unsettled. Rebuild: a „навсякъде“ replacement applied to one occurrence (ЗГ чл. 56), the
  points of a 2016 rewrite missed (ЗППК чл. 51); resolver: „чл. 28, ал. 8 Закона за
  насърчаване на заетостта“ without „от“, „§ 1, т. 6“ of ЗКИ meaning § 1, ал. 1, т. 6;
  unsettled: the ДВ text of a 2026 КМЧП amendment not shown. „За проверка“ 7 of 20: 5 range
  members with a gap already there when the range was written, 5 rebuild misses (points
  created inside a word replacement, ЗРАСРБ ×3; a re-creation, ЗЗНН; ЗЕС чл. 251г1), one §
  of the citing act read as another's, one article list read as алинеи, one НК seed number.
  Below 90 %: the cap stays.
- **Round 5** (the batch with 14 laws no longer held back): 9 of 40 not true, 2 of them
  unsettled. Five are rebuild or parse faults where the cited unit exists: „става ал 7“
  without its dot (ЗВР чл. 24, a newly published act), „(4 )“ (ЗПУО), ЗППК чл. 51's points
  after a „:“ (×2), ЗКИ's § 1 without its „ал. 1“. Two cite another act: ЗВНАУА чл. 3 cites
  ЗАДС чл. 76г, ЗЕЗР чл. 16 its own чл. 10 list, not the НК. Unsettled: the inserting text of
  two misdirections not shown (ЗНФЛ, КМЧП). „За проверка“ 8 of 20: points created inside a
  word replacement (ЗРАСРБ ×4), an insertion without opening quotes (ЗНФО), two EU
  regulations read as the act's own, three range members whose gap predates the range. The
  newly published acts add false findings of the kinds already known; below 90 %, the cap
  stays.
- **Round 6** (13 laws from the issue PDFs added): 7 of 40 not true, one unsettled. Five
  are one ЗВНАУА fault (ЗАДС articles quoted with an „(отм., ДВ, бр. 44 от 2009 г.)“ note,
  read as ЗВНАУА's: the round-5 lane's fix), one the ЗНЗ наредба without „от“ (ЗТМТМ), one
  unsettled (a ТЗ seed text not shown). One finding involves a law cut from the PDFs (ЗЗНСРПЖ
  § 3, ал. 3 → ал. 10, renumbered in 1998): it holds. 13 of the 40 are ЗППИ „pending“
  findings, 8 of them its own deferral clause: true, by design, until 28.12.2026. „За
  проверка“ 8 of 20: 6 units the rebuild missed (ЗРАСРБ ×3, ЗА чл. 19г, ЗЕС чл. 251г1, НК
  чл. 108а), 2 range members, 2 EU acts read as the act's own, one false „ambiguous“, one
  unsettled. Below 90 %: the cap stays.
- **pre-2003 round 2** (seed 20261225, run 49973831702): the 3 unsettled are ЗППИ „pending“
  findings whose deferral clause is not among the lines shown; „За проверка“: one repeal
  clause of ЗНЗ read as ЗНЗ's own (it repeals articles of the Закон за закрила при
  безработица …), one re-created unit of the same subject (ЗАДС). 10 findings involve laws
  cut from the PDFs; 9 hold, the false one is that ЗНЗ attribution, not the cut. Whether
  this lifts the cap is for the precision lane to decide: 37 of 40 rests on 4 verdicts
  whose ДВ text the sample cut at 4,000 characters.
- **„За проверка“**: 11, 13 and 11 of 20 hold (round 3: 9 false, none unsettled: 4 units
  the rebuild missed, 2 paths that dropped „от раздел I“ of an annex, one law's own чл. 3
  read as the НК's, one citation a later law struck, one garbled range „ал. 14“).

The finer rule (behind `AUTOMATIC_PROBABLE`, `build.finer_rule_holds`): a finding that
involves an automatic act may be „Вероятно“ only when no amendment step failed for the
citing or the cited unit or a parent of either, no fact of it is partial, it is no range
member, and no automatic act involved has an unresolved history issue.

### Round 0

Sample of 2026-12-15, before publishing: the certified batch of scale run 49639880833, every
„Вероятно“ finding whose citing act is automatic (279), sorted by id,
`random.Random(20261215).sample(…, 40)` (`scripts/precision-sample.py`, scale.yml
`job=sample`, run 49652184560). Each was read by an AI reader (no lawyer) against the ДВ
lines the job printed: the citing provision, the target article in the promulgated text and
in every amending law of the target act's recipe. Question: is the cited unit really gone,
absent or misdirected on that date? Nothing becomes „Потвърдено от юрист“.

**Precision 7/40 = 17.5 %** (30 false, 3 unsettled; counting the unsettled as
true, 25.0 %). Below 90 %, so every finding that involves an automatic act is
„За проверка“ (`AUTOMATIC_PROBABLE = False` in `export/build.py`).

Why the false ones are false: 27 of 30 are another act's provisions read as the citing act's
own: a list that names its act only at the end or in its chapeau (ЗОПДНПИ чл. 22 lists
crimes of the НК: 13 of the 40), „от същия закон“ after a citation of another act, EU
regulations, a convention, the Union Customs Code, an annex. One provision was created again
by a later law the rebuild missed (ЗЗНН), one lost its article (ЗПУО), one is an amending
instruction for another act (ЗНСО). The sample clusters (13 from one article) because
`sample` draws findings, not acts.

| # | finding | kind | holds | what the ДВ text shows |
|---|---|---|---|---|
| 1 | `zopdnpi-chl-22-al-1-t-24--r8` | dangling | false | НК чл. 346 (list of crimes under the Наказателен кодекс) read as ЗОПДНПИ's own |
| 2 | `zh-pzr-par-7-al-1--r3` | absent | true | ЗХ чл. 22, ал. 1 rewritten by ДВ бр. 69/2020 § 19 without т. 2 |
| 3 | `zvpkiip-dr-par-3--r14` | dangling | false | ТЗ чл. 199 („… от Търговския закон“ at the end of the list) |
| 4 | `zopdnpi-chl-22-al-1-t-17--r2` | dangling | false | НК чл. 244 |
| 5 | `zvsn-chl-129--r1` | dangling | false | т. 3 of Annex I to Regulation (EC) No 110/2008 |
| 6 | `zvsn-chl-129--r7` | dangling | false | as above, т. 9 |
| 7 | `zopdnpi-chl-22-al-1-t-23--r3` | dangling | false | НК чл. 321 |
| 8 | `zzmfoshtpzn-dr-par-1-t-1--r1` | dangling | false | чл. 1, ал. 3 of the FUND’92 Convention |
| 9 | `zidpu-pzr-par-4-al-4--r1` | dangling | false | буква „а“ of приложение № 2, раздел IV |
| 10 | `zopdnpi-chl-22-al-1-t-11--r2` | dangling | false | НК чл. 214 |
| 11 | `zekpsoitdu-dr-par-2-t-7a-b-a--r1` | dangling | false | член 226 of the Union Customs Code |
| 12 | `zopdnpi-chl-22-al-1-t-15--r16` | dangling | false | НК чл. 235 |
| 13 | `zevi-pzr-par-25-t-4--r5` | repealed | true | ЗЕВИ чл. 23 repealed, ДВ бр. 86/2023 § 30 |
| 14 | `zznn-chl-18-al-4--r2` | repealed | false | т. 2 и 3 of чл. 18, ал. 1 repealed by ДВ бр. 86/2023, created again by ДВ бр. 11/2024 § 2 |
| 15 | `zopdnpi-chl-22-al-1-t-17--r9` | dangling | false | НК чл. 252 |
| 16 | `zee-chl-30a-al-1--r4` | dangling | false | ЗОП чл. 5 („от същия закон“) |
| 17 | `zopdnpi-chl-22-al-1-t-15--r11` | dangling | false | НК чл. 233 |
| 18 | `zh-chl-8-al-3--r2` | absent | true | ЗХ чл. 8, ал. 1 rewritten by ДВ бр. 49/2025 § 38 with т. 1–3 only |
| 19 | `zzk-chl-118-al-1-t-3--r3` | dangling | unsettled | чл. 118 (ДВ бр. 2/2018) as rebuilt has no text; whether ал. 9 exists not shown |
| 20 | `zppm-pzr-par-6-al-1--r1` | repealed | true | ЗППМ чл. 15 repealed, ДВ бр. 17/2018 § 10 |
| 21 | `zvpkiip-dr-par-3--r12` | dangling | false | ТЗ чл. 196 |
| 22 | `zinzs-pzr-par-11--r1` | repealed | true | ЗИНЗС чл. 43, ал. 3 repealed, ДВ бр. 13/2017 § 7 |
| 23 | `zuchk-chl-8m-al-4--r3` | dangling | false | Закон за концесиите чл. 117 |
| 24 | `zopdnpi-chl-22-al-1-t-18--r1` | dangling | false | НК чл. 253 |
| 25 | `zekpsoitdu-dr-par-2-t-6-b-v--r1` | dangling | false | член 259 of the Union Customs Code |
| 26 | `zvsn-chl-129--r8` | dangling | false | Annex I to Regulation (EC) No 110/2008, т. 10 |
| 27 | `zekpsoitdu-dr-par-2-t-6-b-a--r2` | dangling | false | член 269 of the Union Customs Code |
| 28 | `znso-pzr-par-4-t-1-b-a-b-bb--r1` | dangling | false | буква „д“ of the act this § amends |
| 29 | `zopdnpi-chl-22-al-1-t-15--r14` | dangling | false | НК чл. 234а |
| 30 | `zuk-pzr-par-14-al-3--r6` | repealed | unsettled | no ДВ line of the recipe names чл. 67 |
| 31 | `zpk2025-pzr-par-3-al-1--r1` | repealed | true | ЗМИП чл. 4, т. 38 repealed from 01.07.2026 (ЗПК, ДВ бр. 54/2025 § 18) |
| 32 | `zikkbkzisptpmtu-chl-11-al-1-t-8-b-v--r2` | dangling | false | ЗООС чл. 116ж |
| 33 | `zuchk-chl-8m-al-4--r1` | dangling | false | Закон за концесиите чл. 116 |
| 34 | `zopdnpi-chl-22-al-1-t-4--r7` | dangling | false | НК чл. 158а |
| 35 | `zevi-pzr-par-25-t-4--r3` | repealed | true | as no. 13, ал. 3 |
| 36 | `zpuo-pzr-par-8-al-4--r2` | dangling | false | „чл. 38, ал. 1, т. 4 от този закон“ read without its article |
| 37 | `zopdnpi-chl-22-al-1-t-12--r2` | dangling | false | НК чл. 215 |
| 38 | `zopdnpi-chl-22-al-1-t-10--r5` | dangling | false | НК чл. 212 |
| 39 | `zopdnpi-chl-22-al-1-t-13--r1` | dangling | false | НК чл. 219 |
| 40 | `znfl-zr-par-2-al-4--r1` | misdirected | unsettled | the ДВ бр. 87/2025 text that renumbered § 2 not among the lines shown |

## Cross-act misdirection (#143)

A citation of another corpus act's unit is now read, like one within an act, as the unit
that stood at the cited number on the day the citing words were enacted
(`intend_cross_act` in `export/build.py`; the day is kept per reference at prepare time,
`Prepared.since`, and read against the cited act's history when every act is rebuilt).
When that unit has since been renumbered and another holds the number, the reference is
**misdirected**; when nothing holds the number, the finding (absent) names where the text
went. A unit repealed with another later created at its number keeps the old reading (only
a renumbering moves the intent). Words older than the cited act (its predecessor) are left
alone. The kernel's `misdirected` check never looked at which act a reference is in; certify
emits the intended lineage for every reference, so the new findings are proved like the
others.

Batch of scale run 49707107166 (`export-2026-12-16-49707107166`) against main's export
(`export-2026-12-16-49693418292`, compare run 49762078096): 100 references got an intended
unit; **6 new findings, 0 healed, 0 changed**, all misdirected:

| finding | tier | where the cited text is now |
|---|---|---|
| ЗКИ чл. 62, ал. 12, т. 4, б. „г“ → ЗБН ДР § 1, т. 6 | Вероятно | now т. 7 (ДВ бр. 62/2015, from 14.08.2015): the case of #143 |
| ЗДДС чл. 188, ал. 1 → АПК чл. 60, ал. 6 | За проверка (range member, „ал. 1 – 7“) | now ал. 8 (ДВ бр. 63/2025, from 05.08.2025) |
| ЗДДС чл. 188, ал. 1 → АПК чл. 60, ал. 7 | Вероятно | now ал. 9 (same law) |
| ППЗДДС чл. 12, ал. 8 → ЗДДС чл. 25, ал. 8 | Вероятно (a curated правилник's rule: partial facts noted) | now ал. 9 (ДВ бр. 95/2009, from 01.01.2010) |
| ЗМДВИПОРНСМГ чл. 8, ал. 2 → ЗМВР чл. 187, ал. 7 | За проверка (automatic) | now ал. 8 (ДВ бр. 60/2020, from 11.07.2020) |
| ЗЗНН чл. 39, ал. 1, т. 5 → ЗАРИДСНПНП чл. 23, ал. 4 | За проверка (automatic) | now ал. 5 (ДВ бр. 9/2020, from 25.01.2020) |

The other acts whose files differ carry only the new `intended` of their references (and
the index and graph their counts).

## Held-back automatic laws, phase 3

Of the 25 automatic laws held back in the published batch, 14 now clear the bar (batch of
scale run 49791664849, `export-2026-12-16-49791664849`; 177 automatic laws published, 36
curated). Engine fixes, each general and tested:

- **An act-wide change of words the act does not hold** („Навсякъде в закона думите
  „Министерството на земеделието, храните и горите“ се заменят …“ in an act that still
  reads the ministry's earlier name, renamed by a general rule and not by a ДВ amendment of
  the act; or one case form of several) is applied as nothing, with a warning in the step
  log, and touches no unit. A targeted change of missing words still fails, and so does a
  quote the parser cut wrongly. ЗЦОРХВ, ЗЕЗР, ЗДПД, ЗК (2018).
- **Word lists whose items close an inner and the outer quote with one “** („думите
  „председателя на Държавна агенция „Електронно управление“ и „Държавна агенция …“ се заменят
  съответно с …“), and plain old words with new ones that do so (ЗВНАУА, ЗЕИ, ЗК (2018)).
  Read only where the strict patterns fail.
- „се заменят „X““ without the „с“, or with it inside the quote; „индексът“; a word and an
  index deleted in one list (ЗУЗСО); „накрая се добавя числото“; a quoted dash without its
  space (ЗНО); „– отпада“ for a repeal or a deletion (ЗКПОМОДРДПУ); „Навсякъде в закона
  думите:“ with points that begin with the quoted words (ЗП (2007)).
- **Zone headings** split over two lines („ПРЕХОДНИ И ЗАКЛЮЧИТЕЛНИ“ / „РАЗПОРЕДБИ“) or glued
  to „разпоредби“: ЗМ, ЗГВРСНР and ЗОМРБ had §§ outside any zone. The same fix moves § 2
  of ЗЗ, ЗОД, ЗООРПСМ and ЗПУПС from the ДР to the ПЗР, where ДВ prints them.
- **The census** takes „Закон изменение и допълнение на Закона за отбраната …“ (ДВ бр.
  24/2015, the „за“ left out) for the amending law it is, not a law in force (ЗИДЗОВСРБ).

Still held back (11), with the reason in `index.heldBack`: ЗДКИСДПКИ (55 %: its 2011 base
lacks many алинеи the amendments name), ЗОАРАКСД (51 %: points of an annex attached to a
point of an article), ЗУЗСО (41 %: columns of the zones' table), ЗИФОДРЮПДРСТЛТДС (41 %),
ЗРЖМ (1 of 3: a zone's heading renamed), ЗПООПЗПЕС (30 %), ЗНАФ (29 %: a КС decision
voided a whole amending law), ЗВД (20 %), ЗПК (14 %), ЗПП (2005) (13.5 %) and ЗЗБ (a §
outside any zone from an amendment).

Against main's export (`export-2026-12-16-49707107166`, compare run 49800480799):

- **Curated acts:** no finding new or changed; ЗДДФЛ § 10а, ал. 2 → ЗЗ § 3 ПЗР (dangling,
  „За проверка“) is healed, the ЗЗ § now being in its ПЗР. Steps now applied: ЗОВСРБ
  (ДВ бр. 69/2020, § 29: „служба „Военна информация““, shared quotes; 13 provisions read
  the new name), ЗП (бр. 66/2013 and 98/2014: a ministry's earlier names, act-wide), ЗДСл
  (бр. 85/2023: „служебна книжка“, act-wide), ЗОП (бр. 102/2019, § 33), ЗПФИ (бр.
  104/2026, § 23, „с“ inside the quote), АПК (бр. 63/2025, § 12, „се заменя „двумесечен““),
  ППЗДДС (бр. 101/2006, a dash in an annex table); ЗДвП's бр. 43/2002, § 77 lead-in line is
  no longer a failed step of its own. Failed steps: ЗОВСРБ 7 → 6, ЗП 11 → 9, ЗДСл 2 → 1, ЗОП
  14 → 13, ЗПФИ 32 → 31, ППЗДДС 363 → 362, ЗДвП 36 → 35.
- **Automatic acts:** besides the 13 newly published, findings move from the ДР to the
  ПЗР of ЗЗ, ЗОД, ЗООРПСМ and ЗПУПС (same targets, new ids); ЗПУПС § 28 now reads ЗПКОНПИ's
  ПЗР and 6 dangling findings into it are gone.

## Laws promulgated before ДВ HTML (phase 3)

ДВ publishes its materials as HTML from 2003; older issues only as the PDF of the whole
issue. `bulk.pre2003` (scale.yml `job=pre2003`) builds the laws in force from those PDFs
without a person, as ЗАНН (#138) and ЗБН (#141) were built by hand:

1. **The issue PDF.** An issue's contents page links no file. The issue list's „Изтегли
   броя“ is a JSF postback that answers with a redirect to
   `fileUploadShowing.jsp?idFileAtt=…`: the redirect is read, not followed (бр. 92/2002 →
   138024, the file ЗБН's recipe pins), and the PDF fetched cache-first, at the polite rate,
   pinned by sha256 (`data/bulk/pre2003-fetches.jsonl`). It must name its issue („БРОЙ
   92“).
2. **The act.** `pdftotext -tsv` as `parse.dvpdf` reads it. Each act of the Народно
   събрание opens with its УКАЗ („Да се обнародва … Законът за …, приет …“) and ends with
   the chair's line; the law is the block whose promulgated name is one of its names (a
   law renamed since: the issue's one new law, „Законът за нотариусите“). Its amending acts
   before 2003 are the blocks of its history note's issues whose title or text amends it.
3. **Checks.** A cut is used only if its articles, and its §§ within each zone, run 1, 2,
   3, …; a cut that fails in pdftotext's order is read again in column order
   (`tsv_text_columns`). The texts go to `data/dvpdf/auto`, pinned by sha256 in
   `data/bulk/pre2003.json`, which also gives each law held back its reason (shown in
   `index.heldBack`). A law is held back when more than a third of its amending issues
   before 2003 cannot be read, like an HTML-based law with too many failed steps.

Run 49806112053 (pre2003): of 133 laws without an HTML base, **21 cut**; held back: 36 with
more than a third of the amending issues before 2003 not read, 25 a cut that fails the
checks (articles out of order, the act running into the next), 19 a scan without a text
layer, 4 the УКАЗ not found, 1 no PDF; 11 promulgated before 1989 (the oldest issue
dv.parliament.bg lists), 16 with no promulgation found in ДВ at all. OCR of the scans
(`bulk.ocr`, tesseract on the runner, `ocr=true`) made the issues of 1990–1993 readable as
text, but the УКАЗ blocks were not found in it; it is off.

Batch of scale run 49827738351 (`export-2026-12-16-49827738351`, on main with ЗППЦК
curated): of the 21, **13 are published** (ЗДД, ЗКСНС, ЗЛЗ, ЗНЦАН, ЗПД, ЗРКЗГТ, ЗСБТ,
ЗТДСОГГ, ЗТИС, ЗУБ, ЗЖ, ЗЗНСРПЖ, ЗЗТ: 21 findings, all „За проверка“), 8 held back with
more than 10 % of steps not applied (ЗДПНЗРБ, ЗЕЗ, ЗИ, ЗМ, ЗПСК, ЗСКИ, ЗЗДПДПОРДМУ,
ЗЗВВХВС). 190 automatic laws published, 37 curated. Against main (compare run
49844988457): no curated finding new, healed or changed; one automatic finding new, ЗОД § 5
ПЗР → ЗДД чл. 39 (repealed, „За проверка“), the cited law now in the corpus. (The precision
sample below, round 6, is of the same build before the rebase, scale run 49810066946.)

### Round 2 (`scale-pre2003-b`)

Cut run 49926101317 (with OCR): of 132 laws without an HTML base, **44 cut** (26 before);
held back: 28 with more than a third of the amending issues before 2003 not read, 16 a cut
that fails the checks, 15 the УКАЗ not found, 1 no PDF, 1 a scan OCR could not read; 11
promulgated before 1989, 16 with no promulgation found in ДВ. What changed:

- **Amending issues read.** The history note lists every issue that changed the law; when
  no act of such an issue amends it by its title or by a „В Закона за … (обн., …)“
  sentence, an act that names the law next to an amending verb is taken („Отменят се: … 2.
  Алинея 2 на чл. 25 от Закона за тютюна и тютюневите изделия (ДВ, бр. 101 от 1993 г.)“,
  ДВ бр. 19/1994, in the Закон за акцизите).
- **Cuts.** „За председател на Народното събрание:“ ends an act (ДВ бр. 23/1999); articles
  of another act quoted as new text are not checked as the law's own (ДВ бр. 104/1996, the
  ЗННД's ПЗР), and a quote a misprint leaves open ends at the law's next §.
- **Renamed laws.** The base issue's one new law is taken only when its name is like the
  law's (ratio ≥ 0.55) or starts it („Законът за патентите“, бр. 27/1993); before, the one
  new law of the issue was taken whatever its name.
- **OCR** (`bulk.ocr`, tesseract with the Bulgarian model on the runner, 300 dpi) reads the
  scans of 1990–1993 well; the УКАЗ finder now takes „№“ as OCR gives it („Ж“, „N“, „No“) and
  the chair of the Великото народно събрание. A law built on OCR says so (`ocr: true` in its
  recipe's PDF entry); its cut passes the same checks.
- **Slugs.** A law cut from a PDF comes after the laws with an HTML base, so a short name
  both share keeps its slug for the law already published (the older one gets its year).

Batch of scale run 49963538539 (`export-2026-12-16-49963538539`, on main 92e787f): of the 44,
**31 are published** (12 before), 13 held back with more than 10 % of steps not applied
(ЗДПНЗРБ, ЗЕЗ, ЗИ, ЗННД, ЗОСОИ, ЗПСК, ЗПЗП, ЗСКИ, ЗСОЛЛДМ, ЗВСГЗГФ, ЗВВ (1998), ЗЗКИ,
ЗЗВВХВС): their failures are engine cases (chapters renumbered, „досегашният § 1 става
параграф единствен“, a zone's heading renamed, annexes) left to the engine lane. 217
automatic laws published (198 on main), 39 curated. Against main (compare run 49973806838):
no curated finding healed or changed; new findings into laws now in the corpus, all „За
проверка“: ТЗ чл. 614, ал. 5 → ЗПБ чл. 63а, ал. 2 (dangling), ЗДвП чл. 151, ал. 1, т. 7–10 →
ЗАП чл. 7б, ал. 5 (misdirected ×4); and in automatic acts ЗЛПХМ → ЗЗО чл. 45, ал. 19
(misdirected ×2), ЗОД → ЗОЗ чл. 3, ал. 4, ЗУБ → ЗНЗ чл. 70 (repealed ×2). КТ (1), ТЗ (4) and
ЗТИС (1) show provisions with a new version; their findings are as listed.

A generated recipe now records the issues of its history note it could not match
(`complete.unresolved`); the finer rule reads them (they were never set before, so the
rule's „unresolved history issue“ condition never held).

### Round 3 (`scale-pre2003-d`, plan round R2 of `docs/research-heldback.md`)

The 44 class E laws (cut fails, amending issues unread) failed on reading. Each rule is
general and tested (`pipeline/tests/test_pre2003_round3.py`):

- **Quoted articles and §§.** An amending act's own articles come before its §§; an article
  after one is new text it quotes, whose „ the text layer set as „““ before a letter-spaced
  heading or dropped („чл. 18а after чл. 0“, ДВ бр. 110/1996; 12 of the 24 E1 laws). A § that
  breaks the numbering is another act's quoted § when the act's own numbering goes on below,
  before a § 1 starts it anew (ЗГР's § 5 sets out §§ 13 – 22 of the ЗБДС, ДВ бр. 67/1999;
  „§ 4б“ between § 21 and § 22, бр. 27/2000). A „ opened inside a provision ends with it:
  an OCR stain no longer hides the rest of a law from the checks.
- **Columns by their gutters.** A column starts after a strip no line crosses (two lines,
  or one in thirty, may: the masthead, „ОФИЦИАЛЕН РАЗДЕЛ“), each column with lines of its
  own; before, a centred heading or the running head bridged the gap between left edges
  (ВЗ, ЗБР, ЗЛР, ЗПУ, ЗБГ, ЗНАП, ЗБЖИРБ, ЗАЗ, ЗСПД, ЗЗДПДПОРДМУ). OCR writes its word boxes
  from the same tesseract pass, so a scan is read in column order too when tesseract's
  order fails; pages are rendered in parallel.
- **The УКАЗ.** An УКАЗ whose decree the text layer sets 50 lines away is named by the
  act's own heading („УКАЗ № 135“ / „ЗАКОН“ / „за изменение и допълнение на …“, ДВ бр.
  44/1999); OCR's „Да се обнародвав“ (бр. 108/2001); the running head inside a decree's
  title is dropped.
- **Amendments elsewhere in the issue.** An item of a long repeal list („Отменят се: 1. …
  2. Член 9 от Закона за здравословни и безопасни условия на труд …“, бр. 86/1999); „Този
  закон отменя глава … от Закона за …“; a name misprinted by a letter or with another
  ending („пристанища“, „Закона за Конституционния съд“); a ruling of the Конституционен съд
  („РЕШЕНИЕ № 8 … по конституционно дело № 7 от 1996 г.“, its „РЕШИ:“ to its chair) and a
  „Поправка. В Закона за …“ paragraph, cut from the issue's text (ЗАТУРБ, ЗРТ, ЗОСОИ, ЗДВ,
  ЗЧАВ, ЗНИ).
- **Designators.** „Ч л . 2 0 . (1)“, „§ 7 .“, „§ 17.(1)“ as a text layer spaces them (ЗПУ);
  OCR's „51.“, „8 18.“ for an amending act's §§ (бр. 25/2001); OCR lookalike digits a run
  wants („Чл. 8.“ between чл. 5 and чл. 7), a speck read as a quote, „Чая. 22.“, „Чл. о8.С“,
  „Чл. 12 (1)“ (ЗСММ, ЗСПЗЗ, ЗПРПМ, ЗАПСМП), each only when the articles around it run.
- **Scans.** An OCR'd issue is known by its date when its number is lost (бр. 17/1991); a
  scan's other acts are read by OCR beside its hand-checked material (бр. 42/2001: the Закон
  за занаятите beside the ЗИД of the ЗЧРБ).

- **One block, two texts.** A block cut in column order for one law and in pdftotext's for
  another, or as a base and (its §§ read anew by OCR) as an amending act, gets a file per
  text; one law's pinned sha256 no longer fails on the other's file (ДВ бр. 34/2001,
  41/2001). „ВАЛУТЕН ЗАКОН“ and „ЗАКОН ЗА ПАТЕНТИТЕ“ open a law in the parser (no base act
  was found in the ВЗ and ЗПРПМ cuts).
- **History issues of the recipes** (from ЗБЛД's unresolved issues): an issue of the
  history note that no act amends by role takes the one act of it that names the law with
  its note (ДВ бр. 82/2006, „§ 12. В § 21 от преходните и заключителните разпоредби на
  Закона за българските документи за самоличност …“); the КС's older „Установява
  противоконституционност на чл. 75, т. 5 и 6 …“ voids (бр. 32/2011); the scanner reads
  „В § 21 от … разпоредби на Закона за …“ as an amendment for the next crawl. ЗБЛД's бр.
  67/1999 and 108/2000 (as the ЗБДС) are read by the cut rules above; бр. 101/2019 has no
  act that names it.

Cut on the worker VM (OCR, 129 laws): **98 cut** (56 on main), none lost; 42 newly cut.
On Actions after held-back round 1 (cut run 50402418982, census of 127 laws): **97 cut**
(55 on main), none lost. On main after census R1 (cut run 50616240764, 109 entries): **96
cut, 9 partial** (before 1989), 4 held (ЗИБКП: бр. 105/1991 „чл. 5 after чл. 3“; ЗМДТ; ЗДЛ;
ЗСА); 41 newly cut, none lost. The judge of a batch on the earlier cut (run 50605831078,
cancelled in certify) held back 19 of the newly cut laws, 16 over the 10 % bar of failed
steps (ЗСММ, ЗУКТС, ЗСПЗЗ, ЗУПГМЖСВ, ЗБАН, ЗВСВОНИ, ЗПРПМ, ЗАПСМП, ЗОЗЗ, ЗЧАВ, ЗАЗ, ЗНИ, ЗБГ,
ЗРТ, ЗС, ЗБР) and 3 on the zone „Допълнителни и заключителни разпоредби“, which the kernel
does not know (ЗТТСТИ, ЗЗРН; ЗПГРРЛ as before): engine round R3.

Batch on main 21359f3 (scale run 50640954026, `export-2026-12-19-50640954026`, as of
19.12.2026; compare run 50651267680 against `export-2026-12-19-50615322441`): **308 acts
published (285), held back 34 (57)**. 25 laws newly published, all automatic, 60 findings,
all „За проверка“: ВЗ, ЗАТУРБ, ЗБЧК, ЗБЖИРБ, ЗДВ, ЗЕДЕУУ, ЗГР, ЗИОНК, ЗКИР, ЗКС (1991), ЗЛОД,
ЗЛР, ЗМПВВППРБ, ЗМСМА, ЗНАП, ЗНИ, ЗОСОИ, ЗПУ, ЗСН, ЗСПД, ЗЗ (2001), ЗЗБУТ, ЗЗДПДПОРДМУ,
ЗЗХОКТХВТП, ЗЖТ. Held back now that were published: ЗВСГЗГФ (16 of 108 steps: its бр.
26/2001, a scan, now read, its OCR „В чл. Шал. 4“, „чл. За“ not parsed) and ЗДТ (a partial
act before 1989: its amendments of 1995 – 2002, cut for the first time, leave a § 2 outside
a zone). Curated acts: headline 188 „Вероятно“ as before; 2 new „За проверка“ (ЗДвП чл. 91,
ал. 4а → ЗНАП чл. 3, ал. 5; ЗП ПЗР § 4 → ЗМСМА ПЗР § 7, т. 4). Automatic: ИК → ЗБЛД ПЗР § 9а ×3
healed (ЗБЛД's бр. 67/1999 and 108/2000 read), ЗБЛД 8 healed; ЗВД's ПЗР § 27, т. 3 – 4 take
ДВ бр. 88/2006, read for the first time, so 13 AI verdicts on it are stale („Вероятно“ 241 →
228 until they are read again); ЗГ ПЗР § 9 → ЗЛОД (25, a law now in the corpus).

Sample (seed 20261231, sample run 50651470595; an AI reader against the dossiers' ДВ lines):
**31 of 40 „Вероятно“ under the finer rule hold, 4 false, 5 unsettled.** Of the round's laws:
ЗЖТ ПЗР § 6 → чл. 8, ал. 2 holds; ЗСН чл. 77 → чл. 77, ал. 3, т. 2 is false — OCR's „ибичл.“
for „и 6 и чл.“, read since as such (`dvpdf.ocr_glue`). The other false are a renumbering by
the very law that wrote the reference (ЗА (1998) ДР § 1, т. 5; ЗИСС чл. 13, ал. 1, т. 7) and
a reference re-enacted in 2026 (ЗЗНСРПЖ чл. 39); unsettled: ЗН чл. 91 (a partial act), ЗО
чл. 15, ал. 4, ЗДРДОПБГДСРСБНА чл. 9, т. 7 ×2, ЗОНПИ чл. 108, ал. 1, т. 4.

AI review round 7 (`scale-aireview-7`, dossiers run 50653883636, pool `unreviewed` of
`export-2026-12-19-50640954026`): the 23 ЗВД findings on ПЗР § 27, т. 4 whose verdicts went
stale when ДВ бр. 88/2006 was read (its § 8 only adds „чл. 56“ and „чл. 61, ал. 1“ to the
list, and moves чл. 56 and 61 out of т. 3) were read again against ДВ: **23 hold, none false
or unsettled** — a spent entry-into-force provision whose articles were repealed (чл. 60, 61,
89, 112, 195, 382, 401, 410, 343, ал. 5) or replaced with other text by ДВ бр. 23/2024 (чл. 289,
330 – 339, 342). The other 190 findings of that pool were not read in this round.

AI review round 8 (`scale-aireview-8`, dossiers run 50719241811, pool `unreviewed` of
`export-2026-12-19-50704046568`): the five findings precision round 8 dated anew were read
again against ДВ: **5 hold, none false or unsettled**, and each new broken-since date is right.
ЗА (1998) ДР § 1, т. 5 → т. 3: 13.06.2008 (ЗЕУ § 7, a year after ДВ бр. 46 of 12.06.2007).
ЗАДС ПЗР § 12, т. 1 → чл. 33, ал. 1, т. 6: 20.07.2010 (ДВ бр. 55/2010, § 10, in force on
promulgation, § 44). ЗОД ПЗР § 2, ал. 1 and 3 → чл. 12, ал. 1: 1.01.2014 (ЗПФ § 123; § 21 is
no exception). ЗЗП ПЗР § 34 → чл. 186, ал. 2, т. 9: repealed from 3.02.2026 (ДВ бр. 13/2026,
§ 14, in force on promulgation) is right, but the words have pointed at another point since
5.03.2011 (ДВ бр. 18/2011, § 39: „Досегашната т. 9 става т. 10“), the start date left in
precision round 7. The other 199 findings of that pool were not read in this round.

AI review round 9 (`scale-aireview-9`, dossiers run 50738120081, pool `unreviewed` of
`export-2026-12-19-50719329612`, 320 findings in 26 files, the whole pool): each finding read
against the ДВ lines of its dossier and, where a repeal or renumbering was not in it, the
dv.parliament.bg page (the reason names that §; quotes stay within the dossier). **157 hold,
160 false, 3 unsettled.** Holds lift to „Вероятно“ with the next batch (range members stay
„За проверка“). As in rounds 5 – 8, a spent transitional or entry-into-force § whose target was
repealed or renumbered holds; a spent amending § is false (not a citation). Of engine round 3's
laws: ЗРТ 14 hold / 3 false, ЗС 11 / 1, ЗЛС 6 / 7, ЗПСК 6 / 6, ЗТТСТИ 3 / 12 (2 unsettled),
ЗУПГМЖСВ 3 / 0, ЗБР 3 / 0, ЗАПСМП 2 / 14, ЗЧАВ 0 / 7, ЗУКТС 0 / 2, ЗПРПМ 0 / 1, ЗПЗП 0 / 1.

False, for the precision lane (by cause):
- **Rebuild missed a step** (the unit is there): ЗАПСМП чл. 26б, ал. 1, т. 6 and ал. 4, т. 5, чл.
  91, ал. 3 and 4 (ДВ бр. 28/2000, § 36, new чл. 91, ал. 1 not applied); чл. 41, ал. 3 and чл. 78,
  ал. 3 (OCR „(Г)“ for „(1)“ in the 1993 text); чл. 77, ал. 1 (ДР § 5); чл. 95б, ал. 2 (т. 4 run
  into т. 5). ЗРТ чл. 30, ал. 4 and чл. 38, ал. 2 ×2 (ДВ бр. 96/2001, § 11 rewrites only the
  lead-in of чл. 30, ал. 2; its points dropped). ЗС чл. 10, ал. 1 (ДВ бр. 98/2008, § 10, чл. 9's
  т. 9 dropped). ЗТТСТИ чл. 27, ал. 1, чл. 36, ал. 1, чл. 37, ал. 1, 5, 7, чл. 38, ал. 1, чл. 40
  (ДВ бр. 50/2012, § 10 repeals глава седма „с чл. 19 и 19а“ only; the rebuild repeals чл. 21 too).
  ЗУКТС чл. 14, ал. 3 (чл. 4а of ДВ бр. 25/2001, § 113 missing). ЗПСК чл. 32, ал. 1, т. 6 (КС
  Решение № 5/2003 voids чл. 35г and 35е, not чл. 35б). ЗВ чл. 146г, ал. 2, чл. 155, ал. 1, т. 12,
  чл. 155а, ал. 1, т. 5 (ДВ бр. 65/2006, § 70, letters „с – я“ of чл. 151, ал. 2, т. 2). ЗПУ чл.
  20, ал. 1 (ДВ бр. 26/2003, § 11 is on чл. 23), чл. 59, ал. 5 ×6 (ал. 5 – 12 of 2003 run together;
  ДВ бр. 87/2009, § 67 replaced them). ЗМСМА чл. 9, ал. 4 (ал. 1 – 3 merged). ЗЕС чл. 261а, ал. 4,
  т. 1 (ДВ бр. 51/2020, § 30, т. 6 word change). ЗЕДЕУУ чл. 27, ал. 3, т. 5 (moved by ДВ бр.
  85/2017, repealed with its target). ЗБЛД чл. 18, ал. 5 and чл. 61а, ал. 4 (ДВ бр. 14/2018, § 10
  dated by its § 12). ЗРАСРБ чл. 31, ал. 1 (ДВ бр. 30/2018, § 31, т. 6 „Досегашната ал. 5 става ал.
  12“). ЗЗВВХВС чл. 35, ал. 1, т. 31 (new чл. 11 of ДВ бр. 63/2010). ЗТТСТИ ДР § 1, т. 46а (rewritten
  by the same ДВ бр. 54/2025). ЗПСК чл. 26, ал. 1 (чл. 5, ал. 2 back since ДВ бр. 96/2017).
- **Another act**: ЗЧАВ чл. 9а ×4, 10а, 34е ×2 („от наредбата“); ЗПРПМ чл. 72к, ал. 5, ЗГВ чл. 19,
  ал. 6, ЗЗВВХВС чл. 14, 15, ал. 4, 17ж ×2, ЗПЗП ДР § 1, т. 54 (EU acts); ЗПСК чл. 32, ал. 1, т. 5
  (ЗППЦК), ДР § 11в (ДОПК), ПЗР § 17, ал. 4 (repealed ЗППДОП); ЗКС (1991) чл. 12 (Constitution);
  ЗПК приложение № 3, т. 23 and № 2, т. 27 (the form's „част“); ЗЗМФОШТПЗН ДР § 1, т. 6 (ЗСВТС); ЗПУ
  ДР § 1, т. 39 ×3 (ЗПУ's own, not ЗМИП); ЗСН ПЗР § 4, ал. 1 (OCR „8 3“ for „§ 3“); ЗРВКУ чл. 13
  (§ 139 of the amending law's ПЗР); ЗПГРРЛ ДЗР § 1, т. 1 – 3 (a Решение's „Точка 5“).
- **Unit under another provision or annex**: ЗГ ПЗР § 9, ал. 2 ×25 (приложение № 2 to ЗЛОД, т. 1 –
  25); ЗЛС чл. 165 ×5 (§§ of the Закон за брака); ЗАПСМП чл. 26б, ал. 4, т. 4, чл. 57 ×2, чл. 94у1,
  ал. 4 ×2, чл. 102, ал. 1; ЗПК приложения № 2 – 3 ×12; ЗВ чл. 194, ал. 7 ×2 („Таксата по ал. 5:“),
  чл. 201, ал. 11 ×5 (чл. 200, ал. 1, т. 38 – 42), ПЗР § 5, ал. 1 (приложение № 2); ЗОСОИ чл. 4, ал.
  3 ×2; ЗЗДН ДР § 1, т. 5; ЗГВ чл. 148 ×4 (чл. 143, ал. 1); ЗПУ чл. 54 (чл. 77, ал. 2).
- **Words of an amending instruction / spent amending §**: ЗИСС ПЗР § 6 ×2, ЗСН ПЗР § 7 ×3, ЗПУ чл. 20,
  ал. 1, т. 9 ×4, ЗРА ПЗР § 10 ×2, ЗЗКИ ПЗР § 15.
- **Written with the renumbering or after the repeal**: ЗВ чл. 140, ал. 2 and чл. 201, ал. 1 (ДВ бр.
  58/2015), ЗГВ чл. 64б, ал. 2, т. 7 (range after т. 4's repeal), ЗЛС чл. 159, ал. 1 ×2 (on the
  repeal itself), ЗТТСТИ чл. 19а ×3 (citing article repealed by ДВ бр. 50/2012).
- **OCR and other readings**: ЗПК чл. 4, ал. 3 („2024“ for „20 – 24“); ЗСН чл. 13, ал. 2; ЗУКТС чл.
  16; ЗЗ (2001) ПЗР § 3, ал. 2; ЗТТСТИ чл. 44, ал. 1 („и 15“ is чл. 15); ЗПСК ДР § 4 (§ 10 is in the
  ДР; §§ run on across zones); ЗУСЕФСУ чл. 70, ал. 2 (the new т. 9 is meant; a reading of the law).
Unsettled: ЗТТСТИ ПЗР § 3 → чл. 18а, ал. 1 and 2 (чл. 18а, created by ДВ бр. 110/1996, § 12 and
rewritten by ДВ бр. 33/2000, § 16, is not in the rebuild at all; its later fate not settled — ал. 4
and 5 hold, gone since 25.04.2000); ЗГВ чл. 16у → чл. 12, ал. 3 (rebuilt чл. 12 truncated).
Hold with a wrong start date: ЗЗР чл. 115 → ЗЗВВХВС чл. 7е, ал. 9 (there from ДВ бр. 82/2007, § 8
until ДВ бр. 53/2018, § 15; the rebuild lacks чл. 7е, dates it 29.07.2014).

Signal pool of sample run 50651470595 (20 „За проверка“ under the finer rule; a note only,
tiers unchanged): **15 hold, 4 false, 1 unsettled.**
- False: ЗЗВВХВС чл. 36, ал. 1 → чл. 43 („чл. 35, ал. 1, т. 1 – 38, 40, 41, 43 – 47“: т. 43 of
  чл. 35, ал. 1, read as an article; the resolver cause of round 6). ЗГР ПЗР § 22 → § 12 and
  § 16, § 22, б. „б“ → § 12 (×3): § 22 and its „б) досегашният § 12 става § 23“ are the ЗБДС's
  ПЗР that ЗГР § 5 sets out in quotes (ДВ бр. 67/1999), not ЗГР's own §§; its own ПЗР goes on
  with § 6 and § 7. This export still reads them as ЗГР's (a cause for the next round).
- Unsettled: ЗПФ (1996) чл. 10а, ал. 3 → ТЗ чл. 170, ал. 3 (no ДВ block for the repeal by ДВ
  бр. 84/2000 in the dossier; „broken since“ is the curated ТЗ's first day, 31.07.2026).
- Hold: ЗВД ПЗР § 27, т. 4 → чл. 332 (range member, ДВ бр. 23/2024); ИК чл. 434, ал. 2 → ал. 1,
  т. 10 and т. 12 (ДВ бр. 88/2020, § 13; not recreated in 2021); ЗОБВВПИ чл. 17, ал. 1, т. 14 →
  чл. 58, ал. 1, т. 6 (ДВ бр. 37/2019); ЗЗДН ЗР § 4 → ЗЮЛНЦ чл. 45 (ДВ бр. 74/2016) and ЗСП чл.
  18, ал. 3 (ДВ бр. 24/2019, whose § 5 amends ЗЗДН чл. 6 and 13 but not § 4); ЗАДС ПЗР § 12, т. 1
  → чл. 63; ЗРБ чл. 10, ал. 2 → чл. 3, ал. 1, т. 2; ЗХУ ПЗР § 28, т. 3 → § 13 (ДВ бр. 8/2023);
  ЗЕВИ ПЗР § 25, т. 4 → чл. 23, ал. 3; ЗЗП ПЗР § 34 → чл. 186, ал. 2, т. 9 (spent; the т. 9 of
  2006 is т. 10 since ДВ бр. 18/2011, and the whole ал. 2 went with ДВ бр. 13/2026, so the
  rebuild follows the wrong line and dates it 2021, but the finding stands); ЗДС (1996) чл.
  34в, ал. 3 → АПК чл. 61, ал. 3; ЗДКИСДПКИ ДР § 1, т. 31 → т. 29 (ДВ бр. 76/2016 renumbered
  т. 28 – 37 without changing „т. 29“: the feeder fund is т. 30 since); ЗКВНВП чл. 36д, ал. 1
  → чл. 36а, ал. 2, т. 2 (ДВ бр. 22/2010 prints „чл. 36а, ал. 2, т. 1 – 8, 11 и 16“, meant
  чл. 36, ал. 2); ЗПБ ДР § 1, т. 60 → ЗК ДР § 1, т. 16 („Свързани лица“ is т. 23 since ДВ
  бр. 17/2021, § 70).
Still held among the E laws: ЗМДТ (9 of its 21 amending issues name it nowhere in the
issue's text), ЗДЛ (бр. 20/1999 has no PDF; its contents page links no file), ЗСА and ЗСПЗЗ
(бр. 34/1991): ЗСПЗЗ is a census duplicate of the law of бр. 17/1991, ЗСА probably the ЗНЦАН
of бр. 113/1999 under its later title (both for the census round).

## Round 5's false findings and held-back laws, phase 4

Fixed after sample round 5 (each general and tested, `pipeline/tests/test_sample_round5.py`):

- **Rebuild and parse.** „става ал 7“ without its dot (ЗВР); „(4 )“ with a space (ЗПУО); new
  words that open a list with its points in one quote („думите „…“ се заменят със
  „заинтересовано лице, като обхваща:“ + т. 1 – 4, ЗРАСРБ чл. 30); a lead „В останалите
  текстове на закона:“ / „Навсякъде в закона:“ over points that change words throughout
  the act (ЗВД); „1 . В чл. 257 …“, a point's number apart from its dot, run in after „се
  правят следните изменения:“ (ЗВД); a zone's heading made plural („Допълнителна
  разпоредба“ → „Допълнителни разпоредби“, a zone is no unit: ЗРЖМ, ЗЗБ); an annex
  attached to a point named after the act („В Закона за … (обн., …) в приложението към
  чл. 9, ал. 1, т. 2, в т. 25 …“) or after the point („Точка 28 от приложението към …“,
  ЗОАРАКСД).
- **An own amending law named by another form of the act's title.** The census sorts an
  automatic act's forms and the first is its genitive; ЗПП (2005)'s is „Закона за правна
  помощ“, so its own ЗИД „… на Закона за правната помощ“ was read as another act's law and
  gave **no step at all**. The title is now matched against every form. 4 laws of ЗПП
  (2005), 9 of ЗВД, 5 of ЗДКИСДПКИ, 2 of ЗПООПЗПЕС and one of ЗИФОДРЮПДРСТЛТДС were missing
  whole; other automatic acts gain the steps of theirs. (`scripts/failed-steps.py` now
  lists a recipe's materials that give an act no step.)
- **A name whose inner and outer quotes close with one mark** („Главна дирекция „Национална
  служба „Гражданска защита“ осъществява:“, ЗЗБ чл. 71) opened a quoted block that took the
  rest of the law (42 units under a § outside any zone, the ДР lost). A quote left open
  starts new text only after an instruction's verb.
- **A КС ruling that voids a whole amending law** („Обявява за противоконституционен
  Закона за изменение на Закона за Националния архивен фонд (обн., ДВ, бр. 103 от 2009 г.
  …)“): the units that law changed take back their earlier words, those it created are
  voided (ЗНАФ).
- **Resolver.** A note between a citation and its act („по чл. 76г, ал. 1 (отм. – ДВ, бр.
  95 от 2015 г.) от Закона за акцизите …“, ЗВНАУА); „престъпление от списъка по чл. 10, ал.
  2“ is the act's own list (ЗЕЗР); „§ 1, т. 6“ of a § whose ал. 1 is the definitions is §
  1, ал. 1, т. 6 (ЗКИ); an EU act's Roman sub-point and its delegated and implementing
  regulations („чл. 4, буква б), подточка i) от Делегиран регламент (ЕС) 2016/161“,
  ЗЛПХМ).
- **A point of a lead-in whose list the text lacks** (ЗППК чл. 51: „… предшестващи датата
  на издаване на свидетелството:“, the points a picture in ДВ's HTML): a citation of such a
  point rests on partial facts („За проверка“, out of the finer rule's pool).
- **The sample** shows an amending law's § past the new article text it gives (ЗНФЛ, ДВ бр.
  87/2025, § 14) and finds a code named „Кодекса …“ in another act's law (КМЧП): the two
  unsettled of round 5.

Batch of scale run 49837124565 (`export-2026-12-16-49837124565`, on main a750d03): **7 of
the 11 held-back laws clear the bar** and are published: ЗИФОДРЮПДРСТЛТДС (2 of 70 steps not
applied, was 9 of 22), ЗЗБ (4 of 378), ЗВД (16 of 1446, was 59 of 298), ЗПООПЗПЕС (12 of
517), ЗРЖМ (0 of 3), ЗПП (2005) (0 of 145, was 7 of 52) and ЗНАФ (0 of 52). Still held
back (4): ЗДКИСДПКИ (27.4 %: ДВ бр. 109/2013 repeals a дял and creates it anew and renumbers
дялове and глави, which the engine did not do; addressed on `scale-precision-2`), ЗОАРАКСД (27
%: points of its annex), ЗУЗСО (41 %: 64 of its 70 failed steps are columns of the zones'
table, an annex the engine does not model) and ЗПК (13.8 %: 9 of its 13 are columns of
annex tables).

Against a750d03's export (`export-2026-12-16-49811449036`, compare run 49852403881):
**curated acts: no finding new, healed or changed.** Two curated provisions read better:
ЗСВ чл. 149 (ДВ бр. 62/2016, § 74: „в чл. 149, ал 2 се създава изречение второ“, the dot of
„ал.“ left out, now puts the sentence in ал. 2, not in the article's own text) and ЗДвП
чл. 99а, ал. 1 (ДВ бр. 17/2018, § 8 changes words „в приложението към чл. 99а, ал. 1, т.
2“: the annex, not the алинея, which no longer gets a version from a step not applied).
Automatic acts: 15 findings new, 38 healed, 5 changed, in 11 acts (ЗРАСРБ 23 healed: the
points created inside a word change; ЗВНАУА, ЗК (2018), ЗЗНН, ЗАРПТОДМДНСОАПСМП, ЗЛПХМ,
ЗЕС, ЗЕЗР, ЗПО, ЗПУО, ЗВР), besides the 7 newly published laws.

Precision sample on this batch (seed 20261222, sample run 49851998756; an AI reader, no
lawyer): **29 of 40 „Вероятно“ under the finer rule hold, 9 false, 2 unsettled; „За
проверка“ 11 of 20.** Below 90 %: the cap stays (`AUTOMATIC_PROBABLE = False`). The false
ones: another act's units read as the citing act's own (5: „т. 2, буква „е“ от
допълнителните забележки на глава 27 от Комбинираната номенклатура“, ЗЗНН; „наредбата по
чл. 28, ал. 8 Закона за насърчаване на заетостта“ without „от“, ЗТМТМ; „престъпленията по
чл. 3, ал. 3“, the act's own чл. 3 read as the НК's, ЗПФКПП ×2; „чл. 5, точка 16, буква
„б“ … съгласно Регламент (ЕС) № 952/2013“, ЗФ); a „навсякъде“ change applied to one of two
places (ЗГ чл. 56 ×2); an annex replaced as „Приложенията … се изменят така“ (ЗК (2018));
identical words put back read as a new text (ЗЗНН, misdirected). Unsettled: a renumbering
whose new ал. 9 is not shown (ЗК (2018)), an НК repeal that rests on a seed's note (ЗПТ).
„За проверка“, false: range members whose gap predates the range (3), „Чл. 251г.1“ with a
dot and „Създават се ал. 8 – 11“ without opening quote (missed amendments), „ал 2“ without
its dot in a citation, „чл. 38г, ал. 1, 38д“ read as алинеи, a буква attached to the wrong
point. A preliminary sample of the batch before the rebase (run 49836323043, seed 20261221)
was read 39 of 40 by another reader: the readers differ, and the stricter reading counts.

Final batch on main 20f2440 (with AI review round 1): scale run 49867038274,
`export-2026-12-16-49867038274`; compare run 49878745542 against main
(`export-2026-12-16-49827738351`). The same 7 laws clear; still held back: ЗДКИСДПКИ,
ЗОАРАКСД, ЗУЗСО, ЗПК (annex-table steps keep counting toward the 10 % threshold), and the
pre-2003 laws main already held back. **Curated acts: no finding new or changed;** 5 healed,
each a finding AI review round 1 judged false (`data/review/ai`, applied from this batch on:
ГПК → ЗТР чл. 19, ал. 6 and ЗЗП чл. 186, ал. 4 – 5 ×3; ЗДДС § 15е → ЗВЕРБ чл. 46, т. 4); the
two curated provisions that read better are those above (ЗСВ чл. 149, ЗДвП чл. 99а, ал. 1).
Automatic acts: 15 new, 188 healed, 202 changed in 80 acts, most of the healed and changed
the review's verdicts (a false one removes the finding, a holding one changes its tier).
(The cancelled batch 49855503574 on e428666 still published `export-2026-12-16-49855503574`;
it is superseded.)

## Round 2 of precision: AI review round 1's causes (`scale-precision-2`)

Fixed, each general and tested (`pipeline/tests/test_sample_round5.py`), from sample 6b and
`docs/review-ai-round1-causes.md`:

- **Units never created.** „Създават се чл. 19б, 19в и 19 г:“ (ЗА); „Чл. 251г.1“ with a dot
  (ЗЕС); new алинеи without their opening quote, „Създават се ал. 8 – 11:“ + „(8) …“ (ЗНФО);
  „се създават раздели VIа, VIб и VIв:“ (ЗАДС); раздели renumbered within a глава, with a
  new title (ЗЗП, чл. 181а – 181ц); a дял repealed with its articles and created anew, and
  дялове and глави renumbered, the articles following their heading (ЗДКИСДПКИ); creating
  and renumbering headings is one cascade across the §§ of a law; units repealed by their
  old numbers („досегашните чл. 74, 75 и 76“) go before new раздели take the numbers
  (ЗАДС); a point of an annex attached to a point, after a comma („в приложението към чл.
  9, ал. 1, т. 2, т. 26 се отменя“), not the whole annex; „… се отменя т. 30“, „т. 39 „…“ се
  заличава“ and „в т. 16 на приложението към …“ (ЗОАРАКСД).
- **Steps not applied.** A later „навсякъде“ reads an earlier change made at the first of
  several occurrences as made everywhere (ЗГ чл. 56); a sentence of a point whose words are
  in its букви (ЗТ (2013), § 1, т. 67, 68а); „Приложенията към чл. 4, т. 2 се изменят така“
  is the annexes, not чл. 4, т. 2 (ЗК (2018)); „с заменят“, „се изменя така.“ misprints.
- **Another act read as the citing act's own.** „чл. 28, ал. 8 Закона за …“ without „от“;
  crimes are defined in НК's special part (from чл. 95): „престъпленията по чл. 3, ал. 3“ is
  the act's own (ЗПФКПП, ЗУБ); notes of the Combined Nomenclature; „…, с изключение на …,
  съгласно Регламент (ЕС) № 952/2013“; „от посочената директива“, „от Хагския акт“; „ал 2“
  without its dot in a citation; „чл. 38г, ал. 1, 38д“ (articles); „50 на сто“ (no point);
  the буква of the point just cited („…, с изключение на буква „б““); an exception after an
  act named is that act's („… от Закона за задълженията и договорите, с изключение на чл.
  359, ал. 2“, „по чл. 3 от Регламент (ЕС) 2017/625, с изключение на т. 16“).
- **Not defects.** A range written across a gap already there (deliberate rule
  `range-gap`); a unit not yet in force cited by words of the same ДВ issue (`deferred-together`,
  ЗППИ ПЗР § 8, 15 findings); the same words put back at the cited number (ЗЗНН).

Tried and left out: a раздел repealed „с чл. 69 – 103“ keeping to the listed articles (ЗЗП
чл. 103б – 103в): it contradicts ДВ бр. 32/2010 (ЗПП), where the глава's repeal took чл. 369а.

Batch of round 2: scale run 49907600692, `export-2026-12-16-49907600692`, on main 2956e0e
(AI review rounds 1 and 2); compare run 49923061349 against 2956e0e. **Held back now only
ЗУЗСО and ЗПК** (annex-table steps count) of the 11: ЗДКИСДПКИ 32 of 1319 steps not applied
(was 362), ЗОАРАКСД 4 of 89 (was 24), both published. **Curated acts: no finding new or
changed, no provision with a new version.** Healed in curated acts: findings the AI review
judged false (ЗДСл ×3, ЗКПО чл. 43 and 260я39, ППЗДДС чл. 12, ЗППЦК чл. 110, ЗОВСРБ, ЗДДФЛ
чл. 22г, ЗМИП чл. 96) and range members whose gap predates the range (`range-gap`: ЗМИП ×37,
КСО, КЗ, ЗКИ, ЗПФИ, ЗСВ, ЗППЦК чл. 221, ЗДвП). One new: ЗМИП ПЗР § 22 → ЗДКИСДПКИ чл. 197,
ал. 13 (misdirected, „За проверка“), the newly published law. Automatic acts: 14 new, 63
healed, 28 changed in 20 acts.

Sample on it (seed 20261223, sample run 49923092039; an AI reader): **36 of 40 „Вероятно“
under the finer rule hold, none false, 4 unsettled** (ЗДСл and ТЗ rebuilt from a seed: a
citation older than the seed called dangling where the unit probably existed; an НК repeal
resting on a seed's note; ЗДД чл. 40а whose amendment is not shown); „За проверка“ 17 of
20 (false: „по буква „й“ от същия параграф“ of a directive; „т. 1 – 3 и буква „б““ inside
т. 4, б. „а“ read as т. 3, б. „б“). At the bar, not above it: the cap stays, for the
coordinator to decide.

## Round 3 of precision: AI review rounds 2 and 3 (`scale-precision-3`)

Fixed, each general and tested (`pipeline/tests/test_sample_round5.py`,
`test_refs_sample.py`), from `docs/review-ai-round2-causes.md` and `review-ai-round3-causes.md`:

- **Not defects.** A range member whose text moved but stays inside the range (rule
  `moved-within-range`: ЗКПО чл. 43, ЗМИП чл. 96, ЗОВСРБ чл. 28, ЗДДФЛ чл. 22г, ЗКИ чл. 64,
  ал. 4); a citation carrying its own „(отм. …)“ note (ЗВНАУА); a repeal that strikes the
  act's references too, „… както и срещаните в закона позовавания на тях“ (ЗППЦК,
  `repealed-together`).
- **Engine.** Replaced words whose preposition the text places elsewhere („по чл. 25, ал.
  8“ in „по реда на чл. 25, ал. 8“, ППЗДДС); a КС ruling that voids one wording of a unit does
  not void the unit (ЗДСл); a later law that moves the day the base puts units in force (ЗК
  (2018), § 14 ПЗР to 31.12.2023; ЗОП чл. 39 and 41, postponed by ДВ бр. 63/2017, § 68 to
  18.10.2018, the day they were repealed: never in force); an in-force clause that takes
  articles out of a large insert keeps a formula's lines and „аа)“ with their article (ЗКПО
  чл. 260я42, 260я44, ДВ бр. 110/2026, § 34); „Досегашният чл. 195 става чл. 264 и в него в
  ал. 1 …“ (ЗДКИСДПКИ; also КСО чл. 123з2 „… и в нея в т. 1:“); a finding's anchor is the
  material that made the change when two laws of one issue amend the act (ДВ бр. 25/2022,
  ЗПО and ЗИД на ЗПФИ).
- **Citations.** „съгласно <act>“ after a bare алинея names a procedure (ЗОАРАКСД); an act
  named for a term („по смисъла на Закона за туризма, с изключение на чл. 47“) owns no
  exception (ЗЗП); a sanction's points are the obligation's the lead-in cites (ЗПООПЗПЕС чл.
  64, ал. 3); „Законът за задълженията и договорите, с изключение на чл. 359“ in the
  nominative; „от същото приложение“; „на§ 1,ал. 1“; „т. 1 – 3 и буква „б““ (a sibling
  letter); „по буква „й“ от същия параграф“ (an EU act's).
- Dossiers: an article's алинеи when it has no words of its own; the ДВ block that repealed
  the target with its глава or раздел.

Left: ЗК Приложение № 1 replaced by ДВ бр. 17/2026, § 41 (annexes are not modelled).

Batch: scale run 49948017513, `export-2026-12-16-49948017513`, on main 3c1efcf; compare run
49959781779. Curated acts: no finding new; healed ЗКИ чл. 64, ал. 4 ×8 (`moved-within-range`)
and ЗППЦК ×3 (`repealed-together`); ЗМИП ПЗР § 22 → ЗДКИСДПКИ чл. 197, ал. 13 now
„Вероятно“; provisions with a new version: ЗКПО чл. 260я42, ал. 3 and 260я44 (the § 34
split), КСО чл. 123з2 (two steps of ДВ бр. 27/2026 now applied), ЗОП чл. 39 and 41, ал. 1 – 2
(never in force, see above). Automatic acts: 0 new, 34 healed, 14 changed. Held back: ЗУЗСО
and ЗПК, as before.

Sample on it (seed 20261224, sample run 49960401723; an AI reader against ДВ): **39 of 40
„Вероятно“ under the finer rule hold, 1 false, none unsettled**; „За проверка“ 20 of 20. The
false one (ЗНСО чл. 48, ал. 3 → ЗДСл чл. 29, ал. 3) is a dead citation called dangling: ЗДСл
is rebuilt from a 2020 seed, and ал. 3 probably existed when ЗНСО cited it in 2015 (ДВ бр.
7/2018 made чл. 29 one paragraph). Above the bar; the cap stays as the coordinator decided.

## Round 4 of precision: sample 7 and AI review round 4 (`scale-precision-4`)

Fixed, each general and tested:

- **Never in force.** A unit of the base postponed to the day of its repeal is pending, with
  the base's text, until then (ЗОП чл. 39, 41).
- **Before the seed.** A unit missing from a seeded act's text, cited by words older than the
  seed, is „За проверка“: it may have stood then (ЗНСО чл. 48, ал. 3 → ЗДСл чл. 29, ал. 3;
  КСО чл. 122а, 192б).
- **When the citation was written.** From the first text of an unbroken run that held its
  words (ЗЗНСРПЖ чл. 39, 1996 not 2026). A whole restatement of the unit or one that holds it
  („… се изменя така:“) enacts it anew; a change of other words in it does not (coordinator,
  17.12.2026). So a range written before its gap is no `range-gap`: ЗПФИ чл. 276, ал. 9 and
  17, ЗППЦК чл. 221, ЗМСФТ, ЗЧОД, ЗРБ come back as range signals.
- **Explanations.** A point whose алинея number went to another, renumbered text (ЗФ чл. 34б,
  ал. 8).
- **AI review round 4.** „Алинея 5 се изменя така:“ + a new алинея without its opening quote,
  „в )“ (ЗНЗ, ДВ бр. 101/2015); a lead-in's single anchor in another article owns the points an
  item names after „по“ (ЗНЗ чл. 19, ал. 2), one in the same article only those an item opens
  with (not ЗУТ чл. 147, ал. 2, т. 10); a буква does not take the act of the буква before (ЗАП
  чл. 2, ал. 5, т. 6а); curly “…” quotes (ЗКВНВП, ДВ бр. 55/2007); „ал. 19“ inside „ал. 10, 13
  и 19“ (ЗЛПХМ); a citation's „обн., ДВ, бр. 90 от 1979 г.“ that is not the named act's
  promulgation names an act we do not hold (ЗМ 1998 ПЗР § 7; not ЗВО for бр. 112/1995).

Left: ЗПБ points printed without a dot („1 незамърсени …“).

Batch: scale run 50025312394, `export-2026-12-17-50025312394`, on main 99fc3cd, as of
17.12.2026; compare run 50038980227. Curated acts (46): ЗПФИ ×6 and ЗППЦК ×1 new as range
signals (above); КСО ×2 „Вероятно“ → „За проверка“ (before the seed); ЗОП чл. 39, 41 pending
again. Headline („Вероятно“ in curated acts): 186 → 184, median 6,9 → 7,2 years, over 10 years
78 → 78. Automatic: 14 new (range signals and ЗГ, ЗНЗ), 0 healed, 0 changed.

Sample (seed 20261226, sample run 50039226787; an AI reader against ДВ): **39 of 40
„Вероятно“ under the finer rule hold, none false, 1 unsettled** (ЗЗНСРПЖ чл. 39, whose rewording
by ДВ бр. 24/2026 the reader could not see); two hold with the wrong state (ЗПФ чл. 37: a
renumbering read as a new text; ЗНСО → ЗДСл: „never existed“ before the seed, now „За проверка“
in the export). „За проверка“: 13 of 20 hold, 5 are range members with live ends (signals by
design), 2 unsettled (ЗПФ (1996) → ТЗ, a seed note).

## Round 5 of precision: AI review round 5 (`scale-precision-5`)

Fixed, each general and tested, from `docs/review-ai-round5-causes.md`:

- **A § the OCR read as a digit.** „61. По смисъла на този закон:“, „… лодка. 5 2. Лицата …“
  in the final zones of a pre-2003 PDF cut are § 1, § 2, numbered on from the last; the
  committed cut is read so too (ЗЗЛД, ЗРА: their ДР § 1 is back; causes 1, 2).
- **New алинеи opened on the instruction's line.** „В чл. 44 се създават ал. 7, 8 и 9: „(7) …“
  with „(8) …“ below (ДВ бр. 37/2003, ЗЧРБ; cause 3).
- **Words struck from a list another law added to.** Each citation struck, the list keeping
  its „и“ (ЗГ ПЗР § 42, т. 2; cause 4).
- **The points of ал. 1.** „З.по т. 8 и 9“, a „3.“ read as „З.“, after „по“ (ЗНЗ чл. 30а, ал. 2;
  cause 5).
- **A range written across an end already repealed.** Not misdirected by a later unit at
  that number (ЗРА чл. 89, „чл. 56 - 78“; rule `range-gap`; cause 6).
- **A lost dash.** „т. 13, 5, 6“ where the unit has fewer points and the list goes on higher
  is „За проверка“ (ЗЕ чл. 152, ал. 1; cause 7).
- **An act after a comma in a list of acts.** „чл. 251б – 251и, Закона за защита на личните
  данни и Регламент …“: the articles are the citing act's (ЗЕС; cause 8).
- **Points printed without their dot** in new text („1 незамърсени почви …;“, ЗПБ чл. 22б).

Batch: scale run 50236156328, `export-2026-12-17-50236156328`, on main 3b46868, as of
17.12.2026; compare run 50248023204. Curated acts (49): no finding new; ЗДАНС ДР § 1, т. 10
healed (ЗЗЛД's ДР § 1 back); ЗП чл. 21б → ЗА чл. 19, ал. 6 lifted by its AI verdict.
Headline: 187 → 188 „Вероятно“, median 7,5 → 7,5 years, over 10 years 80 → 81 (the lifted
finding). Automatic: 7 new „За проверка“ (ЗРА and ЗЗЛД provisions now rebuilt), 8 healed (the
round-5 false findings), 12 changed (AI verdicts).

Sample (seed 20261227, sample run 50248380167; an AI reader against ДВ): **37 of 40
„Вероятно“ under the finer rule hold, 1 false, 2 unsettled**. False: ЗФ чл. 34в, ал. 3, whose
„ал. 8“ ДВ бр. 21/2024, § 19 replaced „навсякъде“ in чл. 34в. Unsettled: ЗНСО → ЗДСл and ЗДРДОПБГДСРСБНА → ТЗ,
cited before the seed (both „За проверка“ in the export). „За проверка“: 19 of 20 hold (false:
ЗАДС ПЗР § 12 → чл. 73, the раздел VI repeal of чл. 74 – 76).

## Round 6 of precision: sample 9 and AI review round 6 (`scale-precision-6`)

Fixed, each general and tested:

- **„навсякъде“ inside citations of another unit.** „В чл. 34в навсякъде думите „ал. 8“ се
  заменят с „ал. 10““ also in „по чл. 34б, ал. 8, т. 3“ (ДВ бр. 21/2024, § 19, ЗФ).
- **A раздел named as context.** „В глава четвърта, раздел VI досегашните чл. 74, 75 и 76 се
  отменят.“ repeals the articles, not the раздел (ДВ бр. 95/2009, § 44, ЗАДС). ЗАДС ПЗР § 12 →
  чл. 73 stays: ДВ бр. 19/2011, § 7 repealed раздел VI „с чл. 67 – 73“.
- **OCR glue in a PDF cut**, read when the cut is loaded: „Вчл. 60“, „ал. |ичл. 21“, „ал.
  Зичл. 22“, „ал. Ге длъжен“, „ал. 1и 2“ (ЗРА ПЗР § 5, § 11; ЗЗЛД ПЗР § 3; AI review round 6).

Batch: scale run 50271855037, `export-2026-12-17-50271855037`, on main f58e88d; compare run
50286062824. Curated acts: no change. Headline: 188 „Вероятно“, median 7,5 years, over 10 years
81, as before. Automatic: ЗФ чл. 34в, ал. 3 and ЗРА ПЗР § 11 ×3 healed; ЗРА ПЗР § 5 now read as
чл. 18, ал. 1 и чл. 21, ал. 5 (two misdirected, one repealed, all „За проверка“); one new ЗИСС
signal.

Sample (seed 20261228, sample run 50286581956; an AI reader against ДВ): **39 of 40 „Вероятно“
under the finer rule hold, none false, 1 unsettled** (ЗНСО → ЗДСл, before the seed);
„За проверка“ 20 of 20.

## Held-back laws, round 1 (`scale-heldback-1`)

Held back on main (export-2026-12-17-50271855037): 92 — 17 with more than 10 % of their
amendment steps not applied, 2 build errors, 4 with no promulgation, 69 promulgated before
ДВ HTML and not cut. Fixed, each general and tested (`pipeline/tests/test_heldback_round1.py`):

- **Engine.** „в изречение първо … текстът до края се заличава, а изречение второ се изменя“:
  the end of that sentence, not of the unit (ЗВВ (1998)); „на края“ for „накрая“; a new unit on
  the instruction's own line („се създава т. 15: „15. …““); a zone created in quotes („се
  създават „Допълнителни разпоредби“ с нови § 1 и 2“) beside a ПЗР with the same §§, and
  „досегашните § 1 и 2“ then the ones the law found (ЗСКИ); „Параграф 3 се изменя така:“ over
  lettered changes, read as „се правят следните изменения“ (ЗВСГЗГФ); „параграф единствен“ is
  the zone's § 1, and a point named under a zone in the singular („В допълнителната
  разпоредба: … Точка 2 се изменя така“) is of it (ЗЕЗ); a глава's heading struck (its
  articles go on in the глава before) and a zone's title struck (nothing to apply); a глава or
  раздел replaced whole with every unit under it (ЗИ); the act's title changed (no unit,
  nothing to apply); the second edit of a heading set in capitals; two §§ that trade two
  articles' numbers run as one cascade (ЗЗВВХВС).
- **Census.** A renamed law is one act: the amendments made under its former title are its own
  and its former titles are forms of its name, never its title (ЗБДС merged into ЗБЛД, ЗОДОВ's
  former title; ЗСОЛЛДМ and ЗЗВВХВС gain their old-title amendments).
- **Pre-2003 cuts.** A law's annexes printed after the chair's line are cut with it, up to the
  issue's next section heading, in a file of their own (`…a.txt`; the same block as another
  law's amending act stays without them); an annex's раздели by their Roman numbers (ЗЗКИ,
  ЗСОЛЛДМ). Cut run 50309900361.

Final batch: scale run 50338893673, `export-2026-12-17-50338893673`, on main 322f744, as of
17.12.2026. **Held back 92 → 81**: failed steps 17 → 7, not cut 69 → 68 (ЗОДОВ's duplicate).
Newly published (9, all „автоматично“, every finding „За проверка“): ЗБЛД (8.5 % of 610 steps;
8 dangling, 1 misdirected), ЗЕЗ (1.5 %; 11 dangling), ЗИ (2.0 %), ЗСКИ (0 %), ЗСОЛЛДМ (1.1 %),
ЗВСГЗГФ (8.4 %), ЗВВ (1998) (4.2 %), ЗЗКИ (9.0 %; 1 repealed), ЗЗВВХВС (9.9 %; 21 dangling,
2 misdirected, 17 repealed). 226 automatic laws published (217), 49 curated. Still held back:
ЗУЗСО, ЗПК, ЗМСМА, ЗННД, ЗОСОИ, ЗДПНЗРБ, ЗПСК (failed steps), ЗПГРРЛ, ЗВ (a § outside any zone).

Against main (compare run 50361472007): **curated acts: no finding new, healed or changed**;
provisions with a new version where a step now applies (ЗАНН ДР § 1, т. 2 – 3; ЗЧРБ чл. 8,
ал. 6; ЗДОИ, ЗДД, ЗМ (1998) ДР § 1; ЗОЗ чл. 19а; ЗЗК). Automatic: 3 new into ЗБЛД (ИК → ПЗР
§ 9а, dangling: an issue ЗБЛД's history leaves unresolved) and 4 into ЗЗВВХВС (ЗЗР), all „За
проверка“; annexes of ИК, ЗГМО, ЗКВНВП, ЗВСН, ЗЗТ in раздели.

Sample (seed 20261229, run 50361486382): 5 of the 40 „Вероятно“ under the finer rule are ЗЕЗ's
and false — „т. 14 – 16 от Общите принципи по приложение № 2“ read as points of чл. 6, ал. 2 and
чл. 7, ал. 3 (a resolver cause for the next round); the other 35 are of acts published before.

## Census round R1 (`scale-census-2`)

The census of `docs/research-heldback.md`, classes A–D, settled from ДВ and kept as data
(`data/bulk/census-facts.yaml`, `data/bulk/seeds.yaml`; decisions below, „Census facts“,
„Partial acts“, „Starting texts“).

**Census: 357 → 341 laws in force** (bulk index of run 49656831806; the committed file had
358, ЗИДЗОВСРБ already out on main):

| | |
|---:|---|
| −15 | **renamed duplicates merged.** Nine laws published under a former title: ЗТР → ЗТРРЮЛНЦ (ДВ бр. 74/2016, § 27, т. 1), ЗПКОНПИ → ЗОНПИ (бр. 84/2023, § 3, т. 1), ЗУСЕСИФ → ЗУСЕФСУ (бр. 51/2022), ЗНФО → ЗНФОИСУ (бр. 79/2024), ЗМСФТ → ЗМСФТРОМУ (бр. 49/2025), ЗАИБСА → ЗНАООС (бр. 41/2010), ЗСОМСААМС → ЗСОМСААМСЗПФ (бр. 91/2018), ЗАРПТОДМДНСОАПСМП → ЗАРПОДМ (бр. 26/2020), ЗМДВИПОРНСМГ → …ПП (бр. 44/2020, § 12, т. 1 of the ЗИД на ЗЗдр). Six pre-2003 pairs: ЗБДС → ЗБЛД (бр. 82/2009), ЗЧИ → ЗНИ (бр. 37/2004), ЗТТИ → ЗТТСТИ (бр. 28/2016), ЗОДВПГ → ЗОДОВ (бр. 30/2006, АПК § 98, т. 1; not 1993 as the research said), ЗМТА → ЗА (бр. 63/2025), and ЗСПЗЗ, whose бр. 34/1991 is a misprint of бр. 17/1991 in two notes (the PDF of бр. 34/1991 holds no УКАЗ). Every renaming provision was read on dv.parliament.bg. |
| −1 | Указ № 904 за борба с дребното хулиганство (ДВ бр. 102/1963), a decree (`notLaws`) |
| −1 | ЗЗППТ: repealed by the ЗЗП, ДВ бр. 99/2005, § 14 (its one note left out the „за“) |
| +1 | **ЗЛС** (ДВ бр. 182/1949), in force and missing: a law last amended before the index (бр. 120/2002) is seen only in citations; such a law cited with its full history note, never repealed, is now in force („only cited“ took it out). A repeal printed „отм., Изв., бр. …“ is read too. |

Also settled: the four class B laws keep their promulgated material (the act of the later
title absorbed the base of the former as another spelling and lost it); ЗИОНК is
promulgated in ДВ бр. 95/1997 and ЗИБКП… in бр. 105/1991, both read in their issue PDFs
(scale run 50314513537, `pre2003 --show`): they wait for the next pre-2003 cut.

**Final batch, on main 82598d8 (held-back round 1 and the AI step applier in)**: scale run
50605797339, `export-2026-12-19-50605797339`, as of 19.12.2026. **285 published** (49 curated,
236 automatic) against main's 275 (`export-2026-12-19-50374380106`: 49 + 226); **held back or not
built 57** against 81 (9 failed steps, 2 build errors, 46 without an HTML base). New: КТК, ЗА
(1988), ЗБСППМН, ЗДТ, ЗОСИ (partial), ЗН, ЗОДОВ, ЗГВ (starting texts), ЗЗДН, ЗЗДискр,
ЗПИИАКОРНФС, and nine renamed laws under their titles today; gone from the site: their nine
former slugs, which redirect (`formerSlugs`: 14 old slugs, the 8 published ones and six former
titles' slugs never published), and ЗМДВИПОРНСМГ (held back, below). Compare (run 50614046811):
curated, nothing healed or changed; ГПК чл. 536, ал. 3 → ЗТРРЮЛНЦ чл. 19, ал. 6 (the ЗТР finding
under its target's new slug); ЗПУПС ПЗР § 28, т. 3 → ЗОНПИ, new, „За проверка“. Sample (seed
20261230, run 50614073664; AI readers against ДВ): **36 of 40 „Вероятно“ under the finer rule
hold, 2 false, 2 unsettled**; the two false are ЗЕЗ's „т. 14 – 16 / 15 – 22 от Общите принципи по
приложение № 2“, the resolver cause already listed for the next round. „За проверка“: 14 of 20
hold; the 5 false are signals by design or known causes (three EU regulation articles read as
the law's own, a range of points read as an article, ЗГВ's ambiguous алинея).

The first batch of the round, before the rebase:

**Batch** (scale run 50336235107, `export-2026-12-18-50336235107`, published to this branch):
**276 acts published** (49 curated, 227 automatic; main 266: 49 + 217), **held back or not
built 66** (main 92): 18 failed steps, 2 build errors, 46 without an HTML base.

- **Newly built (19 slugs):** ЗБЛД (its 2003 – 2009 amendments under ЗБДС now its own: 9.2 %
  of steps failed, was 50.8 %), ЗЗДН, ЗЗДискр (`zzd2003`); ЗН and ЗОДОВ from mjs.bg, ЗГВ
  from caa.bg (starting texts); partial acts КТК, ЗА (1988), ЗБСППМН, ЗДТ, ЗОСИ (no
  references, no verdicts); and eight of the nine renamed laws under their titles today
  (`ztrryulnts`, `zonpi`, `zusefsu`, `znfoisu`, `zmsftromu`, `znaoos`, `zsomsaamszpf`,
  `zarpodm`), which replace their former slugs (`ztr`, `zpkonpi`, …).
- **Held back now, published before:** ЗМДВИПОРНСМГ(ПП), 13 of 65 steps (20 %): its
  amending laws under the later title (бр. 98/2020 – 53/2022) were missing from it before
  and now fail on its ПЗР § 51а and § 4а and on units the ЗИД of бр. 34/2020 creates
  (engine). ЗПИПАОИ (8 of 54: its annex) and ЗПИИАКОРНФС (3 of 22) are built but over the
  bar; their rename steps fail on main's engine („Наименованието на закона …“, handled on
  `scale-heldback-1`).
- **Compare with main** (compare run 50356341583, against main's
  `export-2026-12-19-50314922683`): curated acts, no finding healed or changed; one moves
  to the renamed target, ГПК чл. 536, ал. 3 → чл. 19, ал. 6 от ЗТРРЮЛНЦ (misdirected,
  signal; before, ЗТР). New automatic signals into the newly built ЗБЛД (ИК чл. 25, ал. 5;
  чл. 263, ал. 1; ДР § 1, т. 8, б. „б“ → ЗБЛД ПЗР § 9а, dangling) and into ЗОНПИ (ЗПУПС ПЗР §
  28, т. 3 → ал. 8, dangling). ЗСч's 71 new versions are main's later as-of, not this branch.

**Sample** (seed 20261229, sample run 50356369658; an AI reader against ДВ, no lawyer):
**35 of 40 „Вероятно“ under the finer rule hold, 3 false, 2 unsettled**; „За проверка“ 20
of 20 hold. The three false are one cause, in the ЗГВ (built from the caa.bg text): ЗГВ
чл. 148, ал. 1 and 4 cite „чл. 143, т. 17 – 19“ without the алинея; чл. 143 has points
in ал. 1 (т. 1 – 21) and in ал. 3, so the rule that supplies an elided алинея when one
алинея holds the point (`refs.extract`, `export.build`) finds two and leaves the
citation dangling. A range whose last point only ал. 1 holds would settle it (left to the
precision lane). Unsettled: ЗГВ чл. 16у → чл. 12, ал. 3 (the caa.bg text prints чл. 12 with
letters and no алинеи, though ДВ бр. 87/2025 cites „по чл. 12, ал. 3“) and ЗДРДОПБГДСРСБНА
чл. 3, ал. 2, т. 14 → ТЗ чл. 655 (ТЗ's text before its seed). One holding finding has the
wrong kind: ЗНСО чл. 48, ал. 3 → ЗДСл чл. 29, ал. 3 is absent since ДВ бр. 7/2018, not
dangling (ЗДСл's seed starts in 2020).

Fixed after the sample:

- **An ambiguous алинея is a signal.** A point cited without its алинея where more than one
  алинея of the article has that point (ЗГВ чл. 143, т. 17: ал. 1 and ал. 3) is „За
  проверка“, with the explanation „нееднозначна алинея“ (`build._ambiguous_para`). The
  three false findings become signals.
- **The sample's finer pool** now leaves out every finding `build.tier` makes a signal: a
  citation older than a seed, a lost dash, an ambiguous алинея (it left out only the „not
  online“ ones; ЗНСО → ЗДСл and the ЗГВ findings were drawn though their tier was signal).
  ЗНСО → ЗДСл stays „dangling“: the kind is the kernel's, read from the records, and ЗДСл
  has none before its 2020 seed; it is „За проверка“ (before the seed) already. Making it
  „absent“ needs ЗДСл's history before the seed, not a rule.
- **Renamed acts keep their URLs.** The registry's former titles carry the slug the act had
  (`former[].slug`, from the census facts), the export index maps it to the slug now
  (`formerSlugs`), and the site answers `/akt/<old>`, its pages and its `.md` twin with a 308
  to the new slug (`apps/web/lib/former-slugs.ts`, next.config `redirects`).

**Known item for the next engine round:** ЗМДВИПОРНСМГ(ПП), published on main, is held back
here (13 of 65 steps, 20 %): with its amending laws under the later title now in its recipe,
their steps fail on its ПЗР § 51а (бр. 98/2020, § 4) and § 4а (бр. 14/2021, § 6), on чл. 26б
and чл. 15а (бр. 14/2021) and on чл. 26, ал. 1 (бр. 14/2022); the units the ЗИД of бр.
34/2020 creates are not there. Its old slug `zmdvipornsmg` has no page until it is built.

## Round 7 of precision: sample 11 (`scale-precision-7`)

Fixed, each general and tested:

- **A document in an annex.** „в т. 14 - 16 от Общите принципи по приложение № 2“: points of
  that document, not of the citing article (ЗЕЗ чл. 6, ал. 2, чл. 7, ал. 3).
- **A list in an EU act's numbering.** „чл. 40 (4), чл. 41 (4), чл. 46 (2), чл. 49 и чл. 50 (2)
  и (3) от Регламент (ЕО) № 1907/2006“, „… от Регламент (ЕС) № 528/2012“: every article of the
  list is that act's (ЗЗВВХВС чл. 15, 17л, 35).
- **The sample** writes a `range-interior` line for a member inside a range whose ends work,
  and lists them in `sample.json` (`rangeInterior`).
- **ЗЗ (#170).** Recipe: КС Решение № 21/2026 (ДВ бр. 114/2026, 18.12.2026) voids чл. 113а, in
  force three days after promulgation (Конституция чл. 151, ал. 2): from 22.12.2026.

Left: ИК → ЗБЛД ПЗР § 9а (ДВ бр. 108/2000, a ЗИД of ЗБЛД under its former name, in a PDF-only
issue) to the pre-2003 lane; ЗЧРБ чл. 33к, ал. 23 (a citation that leaves out „т. 1“) stays
unsettled.

Batch: scale run 50615322441, `export-2026-12-19-50615322441`, on main 01a04f9 (census R1),
as of 19.12.2026; compare run 50625472860 against `export-2026-12-19-50605797339`. Curated acts:
no finding new, healed or changed; ЗЗ чл. 113а has a new version (voided from 22.12.2026).
Headline: 188 „Вероятно“, median 7,5 years, over 10 years 81, as before. Automatic: 32 healed
(ЗЕЗ ×11, ЗЗВВХВС ×21), none new or changed.

Sample (seed 20261231, sample run 50625811092; an AI reader against ДВ): **35 of 40 „Вероятно“
under the finer rule hold, 4 false, 1 unsettled** (НК чл. 320, ал. 2, repealed only by the seed's
note); „За проверка“ 19 of 20, 7 of them range-interior members, all gone. False, causes for the
next round: a spent amending § of another law's ПЗР whose points cite the act (ЗНЦАН § 3 ×2);
„относно ал. 8“ after a § of the citing law that creates it in another act (ЗПУПС § 28); an act
named once after a list's last point (ЗОНПИ чл. 108, ал. 1, НК); „т. 1 – 38, …, 49 – 52“ read as
articles at the end (ЗЗВВХВС чл. 36).

## Engine round 2 (`scale-engine-2`)

Held back on main (`export-2026-12-19-50605797339`): 57 (9 failed steps, 2 build errors, 46
without an HTML base). Fixed, each general and tested (`pipeline/tests/test_engine_round2.py`):

- **Census: a title with a date in words.** „Закона за мерките и действията по време на
  извънредното положение, обявено с решение на Народното събрание от 13 март 2020 г., и за
  преодоляване на последиците (обн., …)“: the „г.“ of the date ended the name, so no
  amendment in another law's ПЗР reached ЗМДВИПОРНСМГ(ПП) (бр. 38, 44, 55, 60, 64, 71, 92,
  103, 105, 107/2020, 23, 36, 77/2021, 32/2022). The cause of the 20 % regression on its ПЗР §
  51а and § 4а: they are created by бр. 44/2020 (ЗИД на ЗЗдр, § 12) and бр. 64/2020. A date
  „от <ден> <месец> <година> г.“ is part of a law's title (not of a numbered act's, „Наредба №
  10 от …“, nor of words that are no law's title). The index's mentions are read at crawl time;
  `bulk remention` (batch plan, before the census) reads them again from the stored bytes and
  adds the mentions of a title with a date in words, only those (bulk run 49656831806: 23
  materials, all of this act); the rest of today's reading waits for the next crawl (a first
  version took it all and let three non-laws into the census: „Закона за собствеността и
  Правилника за вписванията“ and two more).
- **Annex forms as units** (decision 18.12). A form's guide („УКАЗАНИЯ ЗА ПОПЪЛВАНЕ НА
  ПРИЛОЖЕНИЕ № 2:“) ends its части and its points are the annex's own; points under a буква
  that leads them („а) по отношение на кредитора:“ then „1. …“, cited „част V, буква „а“, т.
  1“); букви written „(а)“ when the annex writes them so; „4. 3.“ after „4.1.“ is words of т. 4;
  inside an annex a буква that holds points keeps them in context („в буква „е“: … в т. 1
  буква „б“ се отменя“). Their steps count toward the 10 % bar as every step. A table's cell is
  not a unit: „т. 4 колона втора се изменя така:“ is left unparsed rather than replacing the
  row (ЗПК бр. 91/2012), and a point numbered „2.2“ is refused, not read as т. 2.
- **Laws of one ДВ issue in the order passed.** ДВ бр. 104/2020 printed the budget law for 2021
  (passed 26.11.2020; repeals ЗПК чл. 19, ал. 7 and чл. 4, ал. 1, т. 14) before the ЗИД на ЗДДС
  (passed 19.11.2020, § 93: creates that ал. 7, rewrites т. 14), both in force 1.01.2021; read
  from the УКАЗ or the closing line, only when every law of the issue says it.
- **„В останалите текстове на закона“** leaves the units the same law names for the same words
  (ДВ бр. 16/2018, § 4, т. 9 and т. 10 on ЗПИПИАОИ's annex).
- **An unclosed quote** ends before „§ 57. Членове 128 и 129 се отменят.“ (ДВ бр. 65/2006, ЗВ:
  the § outside any zone that held ЗВ back).
- **The zone „Допълнителни и заключителни разпоредби“** (ДЗР, `dzr`): in the model, the
  schema, the kernel (`Zone.dzr`, `Zone.idx` 5) and the site. ЗПГРРЛ (ДВ бр. 50/1991: „В
  допълнителните и заключителните разпоредби се създава § 3а“, бр. 29/2005), ЗТТСТИ and ЗЗРН
  were held back with a § outside any zone.
- **A renamed law cut under its former title** takes that cut (`bulk batch`): ЗСА's cut is
  the ЗНЦАН's of ДВ бр. 113/1999; `zntsan` redirects to the act's slug.
- **Definitions after the articles are the ДР**: „§ 1. По смисъла на този закон:“ after a
  law's articles, its heading „Допълнителна разпоредба“ lost in the cut (ЗЗРН, ДВ бр.
  50/1999), is ДР § 1, not a § outside any zone.
- **Census fact.** ЗСА is the Закон за Националния център за аграрни науки of ДВ бр. 113/1999,
  renamed by ДВ бр. 43/2008, § 1 (idMat 5127): „В наименованието на закона думите
  „Националния център за аграрни науки“ се заменят със „Селскостопанската академия“.“ One
  act: the census goes 341 → 340.
- **References.** „чл. 4 (1), (2) и (3)“, „чл. 65 (3) от същия регламент“ are EU articles
  (ЗЗВВХВС чл. 35, ал. 1, т. 34 and т. 44, чл. 19а); „по чл. 35, ал. 1, т. 39, 48 – 52“ and
  „т. 1 – 38, …, 43 – 47 и 49 – 52“ go on with points (ЗЗВВХВС чл. 36; they read articles); a
  lead-in that lists crimes („… обвиняем за престъпление по:“) makes its points' bare
  articles НК's, though the act has articles of those numbers (ЗОНПИ чл. 108, ал. 1); „§ 16 …
  относно ал. 8“ is the ал. 8 that § 16 creates in the act it amends, not one we can name
  (ЗПУПС ПЗР § 28, т. 3). The ЗЕЗ annex points („т. 14 – 16 от Общите принципи по приложение
  № 2“) are precision round 7's rule; the test here covers the longer title too.
- **OCR damage in a scanned amending act, repaired from context** (`amend.ocr`, for an
  amendment read from an issue PDF). ДВ бр. 26/2001 (ЗИД на ЗВСВГЗГФ, newly read in pre-2003
  round 3) failed 12 of its 22 steps and put ЗВСВГЗГФ over the bar (16 of 108). Repaired: a
  preposition glued to a designator („Вчл. 3“, „Вал. 7“, „вт. |“); „Ш“ for 11, „|“ for 1, „З“
  among digits for 3 in a designator's number („чл. Шал. 4“ is чл. 11, ал. 4); designators of
  created units taken from the new text when what OCR kept ends them („чл. За“ over „Чл. 1За.“
  is чл. 13а); a renumbered pair that keeps its step („ал. 10 и 11 … ал. Зи 14“ is 13 и 14);
  § signs read as „5“, „6“, „8“ where the act's own numbering calls for the next §; the § of a
  zone in the singular („В допълнителната разпоредба …: 2. В 1 …“ is § 1); „0)“ after „а)“
  is „б)“. What context does not settle stays as read and fails (`tests/test_engine_round2.py`).
  Locally, on the round-3 cuts: ЗВСВГЗГФ 9 of 110 steps fail (8.2 %); ЗБГ, ЗОЗЗ, ЗЛОД, ЗГР
  and ЗВ fail fewer steps.
- **New §§ set out in quotes stay quoted.** „а) създават се § 12, 13, … 21 и 22: „§ 12. …“
  (ДВ бр. 67/1999, ЗГР ПЗР § 5 on the ЗБДС): a closing quote OCR read inside them no longer
  ends the quote before the last § the instruction announced, so §§ 12 – 22 are not the ЗГР's
  own (AI review round 7: ЗГР ПЗР § 22 → § 16, § 12, 3 false findings). ЗЗП ПЗР § 34's start
  date after ДВ бр. 18/2011 (the numbering line it follows) is left for the next round.
- **A § zone named after its sentence**: „в § 2, изречение второ от преходните разпоредби“
  (ДВ бр. 104/2020 and 16/2021 on ЗДТ) is ПР § 2; read without its zone it was the § outside
  any zone that stopped the partial ЗДТ from building.
- **Words put before the lead-in** („в ал. 1 в текста преди т. 1 в началото се добавя …“, ДВ
  бр. 44/2020 on ЗМДВИПОРНСМГ чл. 13) open the lead-in, not т. 1.

Preview batches on main 21359f32 (precision round 7 in): scale run 50643518512, compare run
50651335803 against `export-2026-12-19-50615322441`: **288 published** (49 curated, 239
automatic; main 285), held back or not built 53 (6 failed steps, 1 build error — ЗВ, fixed
after it: the instruction splitter, `amend.instructions`, did not end the open quote — 46
without an HTML base). Curated acts: no finding new or changed; provisions with a new version
where a rule here reads the text otherwise, each checked against ДВ:

- **ЗКПО** приложение № 1 (52 units): the list of companies in букви „(а)“ … „(щ)“ is units
  now; the annex was repealed from 1.01.2009 (ДВ бр. 69/2008) and its units with it.
- **КСО** чл. 176, ал. 1, т. 1, б. „в“, т. 2, б. „б“ and т. 12: ДВ бр. 104/2026 capitalises
  „комисията“ „в останалите текстове“ from 21.11.2026 and rewrites these units by name from
  1.01.2027; they are not remaining texts, so until 1.01.2027 they keep „комисията“.
- **ЗКИ** чл. 79, ал. 3: „в текста преди т. 1 в началото се добавя „В съответствие с чл. 5 от
  Регламент (ЕС) № 1024/2013““ (ДВ бр. 70/2024) opens the lead-in, not т. 1 („… 1024/2013 при
  упражняване …“).

Findings the rules here remove (all automatic acts): spent amending §§ — ЗДД ПЗР § 2 → ал. 3 от
ЗППЦК (dangling), ЗОД ПЗР § 3 → ЗОЗ чл. 3, ал. 4 (repealed), ЗУБ ПЗР § 9 → ЗНЗ чл. 70 and чл.
70, ал. 3 (repealed); the crimes lead-in — ЗОНПИ чл. 108, ал. 1, т. 4 → чл. 158а, ал. 2 and чл.
159, ал. 5 of ЗОНПИ (НК's); „относно ал. 8“ — ЗПУПС ПЗР § 28, т. 3 → ЗОНПИ ал. 8; ЗЗВВХВС ×14
(EU paragraphs in brackets, high point lists). New: 3 signals in ЗПИИАНМППРМИЗ приложение № 1,
буква „е“ („… посочено(и) в точка 1“ read as приложение № 1, т. 1), fixed after the batch: a
point beside the citing one under the буква that holds them.

Final batch on main eccf9b9f: scale run 50675006119, release
`export-2026-12-19-50675006119` (as of 2026-12-19), compare run 50688609246 against
`export-2026-12-19-50640954026`: **317 published** (49 curated, 268 automatic; main 308),
held back or not built **24** (main 34): 19 failed steps, 1 build error (ЗЗРН), 4 without an
HTML base. Published here and held back on main: ЗБГ, ЗВ, ЗВСГЗГФ, ЗДТ, ЗМДВИПОРНСМГПП, ЗОЗЗ,
ЗПГРРЛ, ЗПИПИАОИ, ЗПК, ЗСА (`zntsan` is now `zsa`, under the ЗСА rename). Curated acts: no
finding new, healed or changed except ЗП ПЗР § 4 → ЗМСМА ПЗР § 7, т. 4 (dangling, signal),
healed by the spent rule (ЗП § 4 only amends ЗМСМА); new versions only in КСО, ЗКИ and ЗКПО,
as above. Automatic acts: healed ЗГР ×8 (quoted §§), ЗЗВВХВС ×14, ЗСН ×3, ЗОНПИ ×2, ЗПУПС
§ 28, and by the spent rule ЗДД § 2, ЗОД § 3, ЗУБ § 9 ×2, ЗЧРБ § 4 (→ ЗНИ чл. 9, ал. 2),
ЗМПВВППРБ § 6 (→ ЗДС (1996) чл. 16, ал. 4), ЗНАП § 8 (→ ЗЗО чл. 7, ал. 5); 13 ЗВД findings
changed by main's AI review round 7. New: 5 signals into the newly published ЗВ (ЗООС ×2,
ЗОПОЕЩ, ЗРА, ЗРВКУ): ЗВ's rebuild has no чл. 156а – 156ж (cause not yet traced; ЗВ is under
the bar), so these stay „За проверка“ and are likely wrong.
Spent references: 21 in curated acts, 53 in automatic ones.

Precision sample (seed 20261232, run 50688619284, 40 of 98 „Вероятно“ under the finer rule,
20 signals): of the 40, 2 are wrong — ЗСН чл. 61 and чл. 8, ал. 3, the 1990 base OCR („чл.
б,ал. 2“, „0б“ for 6 and 6б); the rest hold against ДВ as stated (repealed or voided targets
of transitional §§, renumberings), with ЗЗК чл. 118, ал. 9, ЗН чл. 50 and ЗСУ чл. 81, ал. 1 not
checked further. Signals: the ЗВ chapter above (5), „НК „ЖИ““ read as the Наказателен кодекс
(ЗЖТ чл. 23, ал. 2) and ЗЗП ПЗР § 34 are wrong; precision round 8 has the last.

Void releases (left as they are, not named by any `data/export.json` to be merged):
`export-2026-12-19-50655085405` (a batch cancelled late, which still published) and
`export-2026-12-19-50658781699` (its census took three non-laws from a full re-read of the
mentions, and ЗНЦАН dropped out under the ЗСА rename; both fixed before the next batch).

Not done, with the reason:

- **ЗЗРН** (build error): ДВ бр. 96/2015, § 8 sets раздел Iа out in quotes whose heading
  opens a quote it never closes, so the budget law's own § 9 is read into ЗЗРН as a § outside
  any zone. A fix (the amending act's next § after a text that ends in a closing quote closes
  it) is ready on local branch `engine-2-zzrn`, not in this export: it needs a batch.

- **parliament.bg** as a stand-in for 2001–2002 texts: its API (`fn-acts`) holds no adopted
  text of the 39th Народно събрание (2001–2005: 0 acts) and 4 of the 40th; nothing earlier.
  There is no official text there to stand in (item dropped, coordinator 20.12).
- **ЗТРРЮЛНЦ чл. 15, ал. 5** (broken since 1.01.2026, really 2012): the reference begins where
  its words stand today (ал. 4 renumbered ал. 5 by бр. 67/2025); the kernel's first break is
  within that span. Following the words through a renumbering changes the reference's identity
  and every certified span; left for a kernel round.
- **ЗУЗСО** (zones table of бр. 31/2018, § 21: cells, sentences within cells), **ЗПСК** (annex
  list of companies), **ЗМСМА**, **ЗОСОИ**, **ЗННД** (amending issues of 1997–2001 not read),
  **ЗДПНЗРБ** (the base cut interleaves the annex with the ДР). ЗПГРРЛ builds with the ДЗР zone;
  its base §§ 1 – 3 are lost in the 1991 OCR („81.“, „62.“) and stay without text.

## Round 8 of precision: sample 12 and its signal pool (`scale-precision-8`)

The false or misdated findings of sample 12 (seed 20261231, sample run 50651470595, on
`export-2026-12-19-50640954026`) and of census R1's sample. Fixed, each general and tested
(`pipeline/tests/test_precision_round8.py`):

- **A law that restated the cited unit and amended the citing words.** ЗИСС чл. 13, ал. 1,
  т. 7 „по чл. 5, ал. 1 и 2“: ДВ бр. 20/2003 put a new ал. 2 in чл. 5; бр. 36/2008 restated
  чл. 5 whole (§ 4, „Член 5 се изменя така:“) and struck words of т. 7 (§ 11) without touching
  „ал. 1 и 2“. The citation is that law's, for the ал. 2 it wrote: no finding. A renumbering,
  or a change of other words of the cited unit, still chooses nothing
  (`test_a_law_that_rewrote_the_cited_unit_and_amended_the_citing_words`, control
  `test_the_citing_words_amended_alone_keep_the_misdirection`).
- **A citation moved with its unit is dated from its words.** References are kept per citing
  number; ЗТРРЮЛНЦ чл. 15, ал. 5 „по ал. 1, т. 1 и 2“ was ал. 4 until ДВ бр. 67/2025 (from
  1.01.2026), and its т. 2 has been another point since ДВ бр. 34/2011 (from 1.01.2012). The
  reference under the new number now carries the day its words stood under the old one
  (`Reference.carriedFrom`, schema and kernel span): broken since 2012, not 2026; its timing
  „ended after source“ (`test_a_citation_moved_with_its_unit_is_broken_since_the_first_break`).
- **A renumbering cascade into a number its § leaves taken.** ДВ бр. 23/2021, § 8, т. 13 on
  ЗЗП чл. 186, ал. 2: „б) създава се нова т. 9 … в) досегашната т. 9 става т. 10; г)
  досегашната т. 10 става т. 11 и в нея: …“, where ДВ бр. 57/2015 had put a т. 11 the § does
  not name. ДВ has two т. 11 from 2022: the old т. 10 is kept aside as т. 11 (a numbering
  clash, `Unit.parallel`), the ops of its own instruction apply to it there, and the cascade
  goes on; before, every step of it failed and the new т. 9, kept aside, was pending from
  2021, so ЗЗП ПЗР § 34 („… ал. 2, т. 9 …“, an entry-into-force provision) was dated broken
  from 2021 instead of ДВ бр. 13/2026, whose § 14 repealed раздел IV with чл. 186. A unit kept aside
  goes with a parent restated or repealed whole, and takes its number once the unit that held
  it is gone (`test_a_renumbering_cascade_into_a_number_the_paragraph_leaves_taken`,
  `test_a_unit_moved_aside_takes_its_number_once_it_is_free`).
- **„една година след обнародването“.** ЗЕУ § 7 (ДВ бр. 46/2007): its § 3, which put a new т.
  3 in ЗА (1998) ДР § 1, is in force from 13.06.2008, not three days after the issue
  (`test_a_law_in_force_one_year_after_promulgation`).
- **A cascade of раздели spread over §§.** ЗВ (ДВ бр. 65/2006): § 75 creates new раздели III
  – V with чл. 156а – 156р; §§ 76, 83, 90, 97 and 100, with §§ on articles between them, move
  the old раздели III – VII to VI – XI. They are one cascade, ordered together; before, § 75
  found раздел III taken and ЗВ had no чл. 156а – 156р (and their 2009 – 2010 amendments
  failed), so the signals into them (ЗООС ×2, ЗОПОЕЩ, ЗРА, ЗРВКУ) were dangling. „… става
  раздел ХI и в него в чл. 187 се правят следните изменения:“ (§ 100) is read: the раздел
  moves, the points amend чл. 187 (`test_a_cascade_of_sections_spread_over_paragraphs`).
- **OCR: a 6 read as „б“ or „0б“.** ЗСН (ДВ бр. 34/2001, a scan): „изискванията на чл.
  б,ал. 2“ (чл. 61) and „чл. 6, ал. 1 и 0б“ (чл. 8, ал. 3) are чл. 6, ал. 2 and ал. 6. Read so
  only where a number must stand (after a designator, or after „и“ or a comma in its list):
  no unit is numbered „б“ or „0б“ (`test_ocr_six_read_as_be_in_a_citation`).
- **An abbreviation before a quoted name.** ЗЖТ: „Националната компания „Железопътна
  инфраструктура“ (НК „ЖИ“)“ is a company, not the Наказателния кодекс
  (`test_an_abbreviation_before_a_quoted_name_is_not_the_act`).
- **ЗЗРН's build error** (ДВ бр. 96/2015, § 8, a quote left open): engine-2-zzrn's fix
  (b80339a7), taken into this batch.
- **The sample shows the citing unit's history** and the day its citing words stand since,
  beside the issue that last changed the unit (`scripts/precision-sample.py`): two readers of
  sample 12 took the issue that last touched the citing unit for the one that wrote its words.

Read against ДВ and left as they are (the findings hold):

- **ЗА (1998) ДР § 1, т. 5 → т. 3.** „… услугите по т. 3“ was written by the АПК (ДВ бр.
  30/2006, § 19), when т. 3 defined „обществени услуги“. ЗЕУ § 3 (ДВ бр. 46/2007, idMat
  3790) put a new т. 3 („вътрешна административна услуга“) and made „досегашните т. 3 и 4“
  т. 4 and 5; it did not write the citing words, which now point at the wrong definition.
  The same as ЗДКИСДПКИ ДР § 1, т. 31 → т. 29, held in round 7's signal pool. Its break is now
  13.06.2008 (ЗЕУ in force a year after promulgation, above).
- **ЗЗНСРПЖ чл. 39 → чл. 38, ал. 4 and 6.** ДВ бр. 27/1998 (параграф единствен) put a new ал.
  3 in чл. 38 and moved ал. 3 – 13 on by one; чл. 39's „чл. 38, ал. 4 и 6“ (the deadlines of
  the name and of the reply, ал. 5 and 7 since) stayed. ДВ бр. 24/2026, § 83, т. 5 („В
  останалите текстове на закона думите „молба“ и „молбата“ се заменят …“, idMat 241627)
  changed other words of чл. 39 only; under the decision of 17.12.2026 that re-enacts nothing.
  The same for чл. 47, ал. 1, т. 3 → чл. 38, ал. 4.

Batch on main 9761884 (scale run 50690733195, `export-2026-12-19-50690733195`, as of
19.12.2026; compare run 50703559174 against `export-2026-12-19-50675006119`): **318 published
(317), held back 23 (24)**: ЗЗРН built. Curated acts: headline 188 „Вероятно“ as before; 2
„За проверка“ healed, ЗООС чл. 124, ал. 2, т. 6 and чл. 93, ал. 9, т. 3 → ЗВ чл. 156а and 156е
(signals into ЗВ, now rebuilt). Automatic: ЗВ 43 healed (its чл. 156а – 156р are back), ЗОПОЕЩ →
ЗВ, ЗИСС чл. 13, ал. 1, т. 7, ЗСН чл. 61, ЗОСОИ чл. 4, ал. 6 healed; ЗА (1998) ДР § 1, т. 5,
ЗЗП ПЗР § 34, ЗАДС ПЗР § 12, т. 1 and ЗОД ПЗР § 2 ×2 are dated anew, so their AI verdicts are
stale („Вероятно“ 235 → 230 until they are read again). Signals 329 → 288.

Sample (seed 20261233, sample run 50703504277; AI readers against the dossiers' ДВ lines,
three ДВ issues fetched besides): **38 of 40 „Вероятно“ under the finer rule hold, 2 false,
none unsettled.** False: ЗСН чл. 8, ал. 3 („ал. |и0б“ in the cut: the glue rules ran after the
OCR-6 rule; fixed since, `test_ocr_six_read_as_be_in_a_citation`) and ЗТРРЮЛНЦ чл. 13, ал. 10
(„по чл. 62а, ал. 2, т. 2 от наредбата по чл. 31“: the наредба's article, fixed since,
`test_units_of_a_naredba_named_by_its_basis`). ЗТРРЮЛНЦ чл. 15, ал. 5 holds, broken since
2012 (its timing still said 2026: fixed since). ЗДД ПЗР § 6 holds, its timing wrong (2002,
not 2016): left. „За проверка“: 13 of 20 hold; false: ЗЗДН ДР § 1, т. 5 („букви е) и ж) от
т. 4“ attached to т. 5), ЗВ чл. 201, ал. 11 („по т. 38 – 42“ of чл. 200, ал. 1), ЗПК приложения
№ 2 and 3 („В част V, буква „в““: a part of the form), ЗГВ чл. 19, ал. 6 („т. 21.Б.325“ of
Регламент (ЕС) № 748/2012), ЗГ ПЗР § 9, ал. 2 ×2 (ЗЛОД приложение № 2 points, the annex
dropped): resolver causes for the next round.

**Final batch** with the sample's fixes (ЗСН, ЗЖТ „по ал. 1 на НК „ЖИ““, the carried timing):
scale run 50704046568, `export-2026-12-19-50704046568`, as of 19.12.2026; compare run 50716806584
against main's `export-2026-12-19-50675006119`. 318 published (49 curated, 269 automatic), held
back 23. As the first batch, and besides: ЗСН чл. 8, ал. 3 and ЗЖТ чл. 10, ал. 7, чл. 23, ал. 2
(„НК“) healed. Curated: headline 188 „Вероятно“ unchanged; ЗООС → ЗВ ×2 healed; one new „За
проверка“, ЗППЦК чл. 221, ал. 13 → чл. 221, ал. 3 („ал. 1 – 8“, a range member repealed by ДВ бр.
103/2012): its words were written in 2002 and moved to ал. 13 by ДВ бр. 67/2025, so the gap came
after the range, no longer „range-gap“ (dated from the renumbering before). Likewise ЗОБВВПИ чл.
135, ал. 1, т. 8 → чл. 58, ал. 1, т. 6 and 7 (new, automatic). Curated „За проверка“ 109 → 108,
deliberate 122 → 121; automatic „Вероятно“ 235 → 230 (stale AI verdicts, above), „За проверка“
329 → 287. The наредба rule came after this batch and waits for the next one.

Already on `scale-engine-2` (merged before this round), not repeated here: ЗПУПС ПЗР § 28,
т. 3 „относно ал. 8“ (`test_a_unit_named_after_a_section_that_amends_another_act`), ЗОНПИ чл.
108, ал. 1 (`test_a_list_of_crimes_cites_the_criminal_code`), ЗЗВВХВС чл. 36, ал. 1 „т. 1 –
38, 40, 41, 43 – 47 и 49 – 52“ (`test_high_point_ranges_at_the_end_of_a_list`; checked with
the exact words), ЗГР ПЗР § 22 → § 16/§ 12: the ЗБДС's §§ that ЗГР § 5 sets out in quotes
(pre-2003 round 3's rule ended the quote at the first § that broke the numbering; engine round
2 keeps it to the last § the instruction announced, `test_new_sections_set_out_in_quotes_stay_quoted`),
and the spent amending §§ (ЗНЦАН ПЗР § 3, `test_references_in_a_spent_amending_paragraph_are_not_findings`).

## Engine round 3 (`scale-engine-3`)

Held back on main (`export-2026-12-19-50675006119`): 24 — 19 over the 10 % bar of failed
steps, 1 build error (ЗЗРН, left to precision round 8), 4 without an HTML base. Every one now
ends published or held with its reason below. Each rule is general and tested
(`pipeline/tests/test_engine_round3.py`); laws named are where the rule was found.

Engine and parser:

- **„се изменя, както следва:“** is „се изменя така:“ (ЗУКТС, ДВ бр. 27/1991).
- **A new алинея or точка where the act's own stands** („се създава нова ал. 3“, ЗБАН, ДВ
  бр. 123/1997, § 50; ал. 3 there since 1991, nothing renumbered): the new unit goes in and the
  act's units from there move down one, as бр. 103/2018 then numbers them. Only for a unit of the
  promulgated text: a unit a law put there is still a numbering clash (ЗКФН), and a seed's units
  never move.
- **„Алинея 7 на § 2 от преходните …“** is ПЗР § 2, ал. 7 (ЗПРПМ, бр. 66/2002).
- **A new chapter's heading on the instruction's line**, letter-spaced, its opening quote
  misread („Създава се глава шеста „а“. „Г л а в а ш е с т а „а ““, ЗПРПМ бр. 66/2002; „… “ Г л
  а в а“ / „десета“ / „„а ““, ЗАПСМП бр. 28/2000 and 77/2002).
- **„Досегашната глава пета с чл. 49а – 53 става глава седма с чл. 85 – 87 и се изменя
  така:“** (ЗПЗП, бр. 102/2022, § 29): the chapter and the articles it names give way to the new
  text under the new number; units the same law kept aside in a numbering clash (its § 28 new
  глава пета) take their numbers once the law moves the occupants.
- **„Досегашната глава шеста става глава седма и в нея се правят следните изменения“** (ЗЧАВ,
  бр. 27/2000); **new articles named in a chapter** („В глава седма се създават чл. 33а – 33г“,
  бр. 6/2009) go in it, not in the chapter before by number.
- **The act's title as „Заглавието на закона“**, **„се добавя текстът „…““**, **„накрая на
  изречението“**, **the next § run into a line** („… се отменя. § 35. Член 75 …“) (ЗННД, бр.
  123/1997 and 18/2003); **„се добавя следният текст:“** puts whole sentences after the unit's
  last; **an image of an annex to redraw** („Графичното изображение … да се приведе в
  съответствие“) changes no words (ЗДПНЗРБ, бр. 33/1999).
- **An annex replaced or created whole** („Приложение № 2 … се изменя така:“, „Създава се
  приложение № 2а …“, ЗБР бр. 94/2007), its units read as a base act's annexes are; the steps of
  earlier laws on the old annex are then superseded. The rule holds for curated acts too, except
  where the recipe says the act's annexes are not consolidated (`annexes: not-modelled`:
  ППЗДДС, #28, whose forms stay partial by a person's decision). It brought the annex of
  ППЗОП into the corpus, whose capitals heading „… ПО ЧЛ. 96, АЛ. 2 И 3 ОТ ЗАКОНА ЗА
  ОБЩЕСТВЕНИТЕ ПОРЪЧКИ“ is now read as the ЗОП's (a capitals run that cites is read in lower
  case), not the правилник's repealed чл. 96.
- **An annex listed by ministry** (ЗПСК, бр. 28/2002): its раздели named by their quoted
  headings („в „IХ. Министерство на икономиката“ …“, „Във „II. …“ …“, „В р. V …“, „„VIII. …“ се
  изменя така:“, the раздел replaced whole); „Заглавието „Приложение към чл. 3, ал. 1“ се заменя
  с „Приложение № 1 към …““ renumbers the annex; „Х.“ after „IХ.“ is раздел X, not раздел „Х“.
- **A zone retitled to another kind** („Досегашните „Допълнителни и заключителни разпоредби“
  стават „Преходни и заключителни разпоредби“ …“, ЗТТИ бр. 33/2000; „Заглавието „Заключителна
  разпоредба“ се изменя така: „Преходни и заключителни разпоредби““, ЗВСВОНИ бр. 87/1995): its §§
  are the new zone's, and a § the same law names in the old zone is found there; **a new § in
  the zone the instruction names** („Създава се нов § 1 като „Допълнителна разпоредба““); **a
  zone named by its heading in quotes** („В раздел „Допълнителна разпоредба“ …“); a heading
  retitled within its kind changes nothing.
- **A new chapter waits for the articles its new text numbers** (ЗТТИ бр. 33/2000, § 27 with
  new чл. 36 – 43 while §§ 28 – 39 move the old ones), and **a § repealing articles inside a
  renumbering cascade** stays in it.
- **A ruling voiding a law that renumbered** (КС Решение № 20/1995 on the ЗИД of бр. 87/1995):
  when no other law changed the act since, the text of the day before that law, whole.
- **A chapter named in lower case after the act** („… (обн., …) глава осма се отменя“, ЗС бр.
  74/2002); **„… става § 4, като ал. 4 се отменя“**; **„накрая точката се заличава и се добавя
  текстът „… .““**; **„чл. 12, ал. 3, и 13, ал. 1 от …“** is чл. 13, ал. 1 (НК чл. 174а, ал. 2
  into ЗСММ).
- **A pre-2003 amending law named a word apart** (OCR's „Закон са изменение …“, „… на
  собствеността …“, ЗВСВОНИ бр. 20/1995): the cut's own reading of the name decides; **the
  issue's price** („Цена 10 лв.“) run into a provision is dropped; **„Допълнителна разпоредба“ /
  „81.“** read as § 1.
- **Census fact**: the Закон за нотариусите (ДВ бр. 104/1996) is the ЗННД, renamed by бр.
  123/1997, § 1; its ЗИД of that issue was read as nobody's.

Pre-2003 cuts (`bulk.pre2003`, run with `--only`, which now keeps the manifest's other laws):

- **A quote set on lines of its own that closes** holds the §§ it sets out (a new zone's, ЗАЗ
  бр. 35/1999; new §§, ЗВСВОНИ бр. 51/1996 and 87/1995); new articles whose quote OCR spoiled
  still end at the act's next § (ЗСПЗЗ бр. 45/1995); **a compound word closed up**
  („жилищноспестовни“, the repeal list of бр. 33/1998 on ЗУПГМЖСВ).
- **Hand-checked materials** (`data/dvpdf/hand`, read from the page images and checked word
  by word): ЗДПНЗРБ (бр. 47/1998, its text layer in reading order, its annexes after the chair's
  line), ЗСММ (бр. 10/1990), ЗИБКП… (бр. 105/1991), the ЗИД на ЗЧАВ (бр. 102/2001), the ЗИД на
  ЗС (бр. 42/2001), the ЗИД на ЗРТ (бр. 96/2001), the ЗИД на ЗА (бр. 110/2001, § 27 on ЗТТИ), the
  ЗИД of бр. 62/1992 on ЗУПГМЖСВ.
- **ЗЛС** (ДВ бр. 182/1949) from the Ministry of Justice's text (mjs.bg, a labelled seed as ЗН
  and ЗОДОВ, approved 20.12.2026): its articles printed „1.“, „2.“ get „Чл.“ in conversion
  (`apis_html_text(bare_articles=True)`), layout 1949 counts its алинеи, reads its „Изв.“ notes
  and leaves out its 1949 amendments of other acts.

Final batch on main 9e2652dd (precision round 8 and AI review round 8 in): scale run
50719329612, release `export-2026-12-19-50719329612` (as of 2026-12-19), compared with main's
`export-2026-12-19-50704046568`: **336 published** (49 curated, 287 automatic; main 318), **held
back 5** (main 23). Newly published, all automatic: ЗЛС, ЗБАН, ЗУКТС, ЗПРПМ, ЗПЗП, ЗННД,
ЗАПСМП, ЗБР, ЗПСК, ЗДПНЗРБ, ЗСММ, ЗИБКП…, ЗАЗ, ЗУПГМЖСВ, ЗС (статистиката), ЗРТ, ЗЧАВ, ЗТТСТИ
(failed steps counted against the bar, from the preview batches: ЗБАН, ЗСММ, ЗДПНЗРБ 0 %; ЗПЗП,
ЗЧАВ 1.1 %; ЗРТ 3.2 %; ЗННД 3.5 %; ЗПРПМ 3.7 %; ЗБР 4.3 %; ЗТТСТИ 5.9 %; ЗУПГМЖСВ 5.9 %; ЗАПСМП
6.7 %; ЗАЗ 7.0 %; ЗПСК 7.5 %; ЗУКТС 7.7 %; ЗС 8.0 %). No AI step was needed: every law under the
bar is under it by the engine alone.

Curated acts: headline 188 „Вероятно“ and 108 „За проверка“ as on main; no finding new, healed
or changed. Provisions with a new version in 10 curated acts, each from a rule above: the annexes
replaced whole by later acts (КЗ приложение № 3, ЗМВР № 1, ЗООС № 5 – 6, ЗП № 1 – 2, ЗВПКИИП № 5,
ЗОП № 21, ЗДДС № 3 – 4, ППЗОП № 1 and 3), ЗДДС чл. 6, ал. 3, т. 3 (its 2009 version now applied),
ЗИКРСМП ПЗР § 3 (a § that amends the КТ, now read) and five ППЗДДС provisions outside its annexes.
Automatic acts: 20 new findings, all „За проверка“ (12 cite the newly published laws: ЗЧАВ,
ЗТТСТИ, ЗПРПМ, ЗПЗП, ЗС, ЗВ …), 4 healed, 5 changed — the five verdicts of AI review round 8
(ЗА (1998) ДР § 1, т. 5; ЗАДС ПЗР § 12, т. 1; ЗОД ПЗР § 2 ×2; ЗЗП ПЗР § 34), published with this
batch.

Held back, with the reason (`index.heldBack`):

- **ЗВСВОНИ** (12 of 37 steps): its base (ДВ бр. 15/1992) is an OCR'd scan; two rulings of
  the Конституционен съд void parts of its amending laws by their §§ („§ 4 от Закона за
  изменение и допълнение …“, бр. 61/1996) or rule on ЗОСОИ provisions that amend it (бр.
  30/1998); voiding one § of an amending law is not modelled, and the law's later steps build on
  those texts.
- **ЗСПЗЗ** (283 of 799): its amending laws of 1991 – 1996 are scans whose OCR is not reliable
  (бр. 28/1992: 52 of 69 steps; бр. 105/1992 and 48/1993 not read at all), and the later steps
  build on those texts. Hand transcription of about six issues would be needed.
- **ЗУЗСО** (67 of 171): its annex is a table of zones; ДВ бр. 31/2018, § 21 amends it cell by
  cell (by column, row and sentence: 62 steps); a table's cell is not a unit (decision 18.12).
- **ЗДЛ**: its base, ДВ бр. 20/1999, has no file on dv.parliament.bg (the issue's page lists no
  material; the issue list's download gives no PDF), and no other official source holds it.
- **ЗМДТ**: 9 of its 21 amending issues before 2003 print no act that names it (the history
  note lists them; read again in this round, бр. 62/1999, 78/2000 and others do not mention it).

Round 8's open items (ЗЗДН ДР § 1, т. 5; ЗВ чл. 201, ал. 11; ЗПК приложения № 2 – 3; ЗГВ чл.
19, ал. 6; ЗГ ПЗР § 9, ал. 2; ЗДД ПЗР § 6) are not taken in this round.

Precision sample (seed 20261234, sample run 50736657224, 40 of the finer pool and 20 signals;
read against the ДВ lines of the dossiers). Of the findings in laws this round published or
changed: ЗЛС ПР § 1, ал. 1 → чл. 133а (repealed by бр. 120/2002) holds; three are false — ЗЛС
чл. 165 → „§ 5-9“ (the §§ of the Закон за брака it keeps in force, read as ЗЛС's own), ЗПГРРЛ ДЗР §
1, т. 2 → „Точка 5“ (a point of a Решение of a parliamentary commission, read as the § 1's), ЗИСС
ПЗР § 6, т. 1 → ЗЮЛНЦ „ал. 1“ (the words of an amending instruction, „Досегашният текст става ал.
1.“, read as a citation; a spent § not recognised). Signals of the newly published laws hold:
ЗБР чл. 82, ал. 2 → ал. 1, т. 4 (бр. 98/2018), ЗТТСТИ чл. 37, ал. 6, т. 1 → ал. 2 (renumbered by
бр. 103/2017), ЗРТ ДР § 1, т. 23д and чл. 19д, ал. 7 → ЗЕТ чл. 14, 17 (бр. 99/2025; the first a
range member). All are „За проверка“ (automatic acts); the three causes are for the next round.
The sample's other findings are in acts this round left unchanged and were not read again.

## Round 9 of precision (`scale-precision-9`)

Round 8's open items, the three false findings of engine round 3's sample and a reading of
every automatic „За проверка“ finding of `export-2026-12-19-50719329612` (403, as 276 distinct
citations). Each rule is general and tested (`pipeline/tests/test_precision_round9.py`); the
laws named are where it was found.

Round 8's open items:

- **ЗЗДН ДР § 1, т. 5** „„Контрол“ по смисъла на букви е) и ж) от т. 4 …“: letters written as
  the list prints them, „е)“, and named before the point they belong to; т. 4's, not т. 5's.
- **ЗВ чл. 201, ал. 11** „… по чл. 200, ал. 1, т. 13а, 18, 22 и 43 в случаите на … контрола
  по чл. 190, ал. 4, и по т. 38 – 42 …“: points the citing unit lacks continue the latest
  citation earlier in the sentence under which they exist (чл. 200, ал. 1), not only the last.
- **ЗПК приложения № 2 и 3** „В част V, буква „а“, т. 1 кредиторът следва да посочи …“: a part
  of the form the annex sets out („част“, „раздел“ with a Roman number before the citation);
  its letters and points are no units of the act.
- **ЗГВ чл. 19, ал. 6** „т. 21.Б.325 от Регламент (ЕС) № 748/2012“ and ЗПЗП ДР § 1, т. 54 „т.
  60, раздел 2.4, глава втора от „Насоки …““: foreign numberings.
- **ЗГ ПЗР § 9, ал. 2** „… по приложение № 2, т. 1 – 25 от Закона за лова и опазване на
  дивеча“: points of that law's annex, not of the law (25 findings).
- **ЗДД ПЗР § 6** „Разпоредбата на чл. 38, ал. 2 влиза в сила шест месеца след обнародването
  …“ (ДВ бр. 93/2002; чл. 38, ал. 2 repealed by ДВ бр. 43/2016): the finding holds; it was
  dated „born broken“ in 2002, the months the cited unit waited. A citation of a unit the same
  ДВ issue wrote and put in force later waits for it (the rule `deferred-together` already
  keeps one still waiting): the kernel checks it from the day the unit enters into force
  (`Reference.waitsFrom`, schema and kernel span, as `carriedFrom`). So ЗВ ПЗР § 19 → чл. 193,
  ал. 3 and ЗАДС ПЗР § 12, т. 1 → its § 1, ал. 3.

Engine round 3's sample:

- **ЗЛС чл. 165** „… и Закона за брака, с изключение на § 5-9 от особените разпоредби от
  същия закон, които остават в сила“: „от особените (общите) разпоредби“ between a citation and
  „от същия закон“; the §§ are that act's, not ЗЛС's ПР.
- **ЗПГРРЛ ДЗР § 1, т. 1 – 3** „Точка 5 от Решението на Парламентарната комисия …“: a point of
  a Решение (any „от Решението/Решение …“ after a citation) is no unit of the act.
- **ЗИСС ПЗР § 6** „В82 от преходните и заключителните разпоредби на Закона за юридическите
  лица с нестопанска цел (ДВ, бр. 81 от 2000 г.) се правят следните изменения …“ (a scan, „В §
  2“): the sign read as a digit and run into the preposition; the § is a spent amending § and
  its points („Досегашният текст става ал. 1.“) are not judged. So too „В чл. 9, ал. 2 от
  Валутния закон (ДВ …) думите …“ (ЗЗКИ ПЗР § 15: an act named by an adjective) and „(о0н., ДВ,
  …)“ (ЗРА ПЗР § 10, ЗСН ПЗР § 7).

The export's „За проверка“, besides:

- „Отмяната на членове 45 и 46 … важат и за браковете …“ (ЗЛС чл. 159, ал. 1): the text names
  the repeal; `named-repealed`.
- An EU article's paragraph after a comma, „по смисъла на чл. 81, (1) от Регламент (ЕС) №
  528/2012“, „по чл. 56, (2) и (3) …“ (ЗЗВВХВС чл. 14, чл. 15, ал. 4, т. 1); „от Делегиран
  Регламент (ЕС) № 492/2014“ with a capital (чл. 17ж); „от съответните регламенти по ал. 1“
  (ЗПРПМ чл. 72к, ал. 5); „от наредбата“ in a law, „по ал. 1“ or „, издадена …“ after it, or
  alone (ЗЧАВ чл. 9а, 10а, 34е): never the citing law's articles.
- A longer title than the registry's: „от Закона за статистиката на вътресъюзната търговия със
  стоки“ (ЗЗМФОЩПЗН ДР § 1, т. 6) is not the Закона за статистиката.
- A designator run into its preposition, „посоченивчл. 100, ал. 2 и 3“ (ЗАПСМП чл. 102, ал. 1).
- ЗАПСМП's scan prints the first алинея of its articles „(Г)“: read as „(1)“ (чл. 41, 78, 91
  „по ал. 1“ were dangling).
- A list with its comma left out or its „и“ run into the number: „по реда на чл. 149 149а
  и149б от Закона за публичното предлагане …“ (ЗПСК чл. 32, ал. 1, т. 5), „по чл. 72, ал. 1,
  т. 1 4 и 5 от Данъчно-осигурителния процесуален кодекс“ (ЗПСК ДР § 11в).
- A longer title than the registry's is read only after a full title („Закона за …“), and
  only lower-case words that do not run on into the sentence: the first batch of this round
  read „по чл. 18, ал. 1, т. 2 – 7 от ЗОП на етапа на предварителен подбор се представят
  документите по чл. 39, ал. 2“ (ППЗОП чл. 47, ал. 6) as a title and „ал. 2“ alone, a new
  false „Вероятно“ in a curated act; fixed before the final batch.
- An article range with its dash lost: „чл. 1, 2, чл. 3, ал. 2, чл. 9, 13, 2024, 37 - 44 …“ (ЗПК
  чл. 4, ал. 3, ДВ бр. 18/2010) is чл. 20 – 24 when the act has both ends and the members around
  it lie below and above (`lost-dash` covered points only, and kept the finding).

Consolidation, from AI review round 9's false list:

- **ЗТТСТИ** (ДВ бр. 50/2012, § 10): „Глава седма „Фонд „Тютюн“ с чл. 19 и 19а се отменя.“, where
  the rebuild numbers that chapter шеста (a step before it missed): the chapter repealed with
  the articles it names is the one that holds them, when the chapter of that number holds none
  of them and one other holds them all. Before, глава седма „Промишлена обработка“ went with
  чл. 20 – 22 (7 false findings into чл. 21).
- **ЗПСК** (КС Решение № 5/2003): „§ 2 от Закона за изменение и допълнение … (ДВ, бр. 20 от 2003
  г.) в частта, с която са създадени чл. 35г и чл. 35е“ voids those two, not every article the §
  created (чл. 35б was void; ЗПСК чл. 32, ал. 1, т. 6).
- **ЗАПСМП** „(Г)“ for „(1)“ (above) also lets ДВ бр. 28/2000, § 36 rewrite чл. 91, ал. 1.
- **ЗВ** (ДВ бр. 65/2006, § 70): „1. В ал. 2: … б) в т. 2: … в) създават се букви “с - я”:“ — a
  range of letters in one pair of quotes (not read before), named under ал. 2, which has points
  and no letters: they go on the one point whose letters end just before them (т. 2, „р“). Three
  dangling findings into чл. 151, ал. 2, т. 2, б. „т“ and „у“.

First batch (scale run 50739626802, `export-2026-12-19-50739626802`, as of 19.12.2026, with main's
AI review round 9 merged; compared here with main's `export-2026-12-19-50719329612`): 336
published, held back 5 (as main). Curated: „Вероятно“ 188 → 194, „За проверка“ 108 → 106: two
lifted by AI review round 9 (ГПК чл. 536, ал. 3 → ЗТРРЮЛНЦ чл. 19, ал. 6; ЗДвП чл. 91, ал. 4а →
ЗНАП чл. 3, ал. 5) and four new, read against ДВ: ЗКФН чл. 16, ал. 1, т. 1 and чл. 17, ал. 1, т. 1
„по чл. 13, ал. 1, т. 5 – 7, 11, 12 21, 31, 32, 37 и 44 – 48“ (the comma after 12 left out; the
list was read only to „12“; т. 48 has been the old т. 47 since ДВ бр. 67/2025, § 13, „Досегашната т. 47 …
става т. 48“: holds), ЗЗО чл. 72, ал. 10 „по ал. 2, 3, 4, 5, 6 7, 8 и 9“ (likewise; ал. 7 repealed
from 1.01.2021: holds) and ППЗОП чл. 47, ал. 6 → ал. 2 (false, the longer-title rule; fixed
above). Automatic: „Вероятно“ 234 → 360 (AI review round 9's holds), „За проверка“ 403 → 118:
97 healed by this round's rules (ЗГ 25, ЗПК 15, ЗАПСМП 10, ЗВ 8, ЗЧАВ 7, ЗЛС 7, ЗЗВВХВС 4, ЗПГРРЛ
3, ЗПСК 3, ЗСН 3, ЗИСС 2, ЗОСОИ 2, ЗРА 2 and 1 each in ЗГВ, ЗПРПМ, ЗПЗП, ЗЗДН, ЗЗКИ, ЗЗМФОЩПЗН),
63 rejected by AI review round 9 and still read so, 1 new (ЗРБ ПЗР § 15, т. 1 → чл. 10, ал. 1, т.
2, an entry-into-force point whose cited point a 2016 restatement left out: absent, holds as a
spent entry-into-force provision). Three findings dated anew by `waitsFrom`: ЗДД ПЗР § 6 (2002 →
2016), ЗФ ПЗР § 6 → чл. 14, ал. 1 (2006 → 2008), ЗВ ПЗР § 19 → чл. 193, ал. 3 (2000 → 2005). ЗТТСТИ's
chapter fix did not reach it in this batch (the parse kept only the chapter; its articles are
read from the words since).

Sample of the first batch (seed 20261235, sample run 50758203927; three AI readers against the
dossiers' ДВ lines, seven ДВ pages fetched besides): **„Вероятно“ under the finer rule, 38 of
40 hold, 1 false, 1 unsettled.** False: ЗППИ ПЗР § 4 → чл. 19, ал. 3 (pending: both written by ДВ
бр. 30/2026, whose § 8 defers чл. 12 – 23; ДВ бр. 55/2026 amended ал. 3 while it waited, so its
pending record named that issue and `deferred-together` missed it; fixed, through the article,
`test_a_citation_waits_for_a_unit_amended_while_it_waits`). Unsettled: ЗЛС чл. 161 → чл. 52 (the
seed's note only; broken in 1968, dated from the seed). Two hold as born broken: ЗЕЕ чл. 97, ал.
1 („чл. 14, чл. 4“, rewritten by ДВ бр. 21/2021 after чл. 4 was repealed) and ЗВ (2002) чл. 28,
ал. 8. ЗЛС, ЗН: broken in 1968/1992, dated from the seed (known limit). „За проверка“: 18 of 20
hold; false, both rebuild steps: ЗТТСТИ ПЗР § 3 → чл. 18а (ДВ бр. 110/1996, § 12 creates чл. 18а,
not in the rebuild) and ЗКВНВП чл. 45а, т. 1 (ДВ бр. 22/2010, § 39 repeals чл. 45а – 45в; the rebuild
keeps them). ЗКН чл. 195, ал. 7 → КТ чл. 188, ал. 3 holds, dated from the КТ seed (2026), not 2009.

**Final batch** with the sample's fix, ЗТТСТИ's chapter read from its words and the ППЗОП fix:
scale run 50758577838, `export-2026-12-19-50758577838`, as of 19.12.2026, AI review round 9's
verdicts in; compared with main's `export-2026-12-19-50719329612`: **336 published, held back 5**
(ЗУЗСО, ЗСПЗЗ, ЗВСВОНИ, ЗМДТ, ЗДЛ, as main). Curated: „Вероятно“ **188 → 190**, „За проверка“
108 → 106. Each change against ДВ: +2 lifted by AI review round 9 (ГПК чл. 536, ал. 3; ЗДвП чл.
91, ал. 4а); +3 new where a list with a comma left out is now read to its end (ЗКФН чл. 16, ал. 1,
т. 1 and чл. 17, ал. 1, т. 1 → чл. 13, ал. 1, т. 48, misdirected since ДВ бр. 67/2025, § 13; ЗЗО
чл. 72, ал. 10 → ал. 7, repealed from 1.01.2021); −3 now `deferred-together`: ЗКИ чл. 103, ал. 1,
т. 21 and 22 and ал. 8 → чл. 73, ал. 7, whose words ДВ бр. 67/2026 wrote together with the new ал.
7 it puts in force on 11.01.2027 (the rule looked only at the unit's first pending record, of
2018). ЗДД ПЗР § 6, ЗФ ПЗР § 6 and ЗВ ПЗР § 19 dated anew (`waitsFrom`). Automatic: „Вероятно“ 234
→ 355 (AI review round 9's holds, less ЗППИ ПЗР § 4 ×3, now `deferred-together`), „За проверка“
403 → 119: 161 gone (this round's rules, and AI review round 9's false ones, kept as rejected), 1
new (ЗРБ ПЗР § 15, т. 1). Among the gone, ЗТТСТИ's 13 (the chapter rule).

Read and left: ЗПУ (19 findings) holds units its rebuild glued together („(6) …“ inside ал. 5,
an amending law's § 11 inside чл. 20, ал. 1, т. 9): a consolidation error, for an engine round;
ЗРВКУ чл. 13, ал. 1, т. 2, б. „в“ → ЗВ ПЗР § 139 (a § of an amending law's ПЗР, beyond the 30 of
ЗВ's own); for the next round, of AI review round 9's rebuild causes: ЗРТ чл. 30, ал. 2 (ДВ бр.
96/2001, § 11 rewrites its lead-in only; a scan, not read here), ЗБЛД ДВ бр. 14/2018, § 10 dated
by § 14's „Параграф 12 влиза в сила от 1 януари 2019 г.“ (the material parses right; the date
comes in elsewhere), ЗУКТС чл. 4а, ЗС чл. 9, т. 9, ЗМСМА чл. 9, ЗТТСТИ чл. 18а and ЗКВНВП чл. 45а –
45в (this round's sample); OCR in ЗСН, ЗУКТС, ЗКС (1991), ЗЗ (2001) and ЗАПСМП чл. 57 („иЗ“).

## ЗСПЗЗ (`scale-zspzz`)

Held back on main (`export-2026-12-19-50719329612`, engine round 3) with 283 of 799 steps not
applied (the diagnose, run 50738115292, lists 288, superseded ones among them): its base (ДВ бр.
17/1991) and its amending laws of 1991 – 1993 are scans whose OCR lost the „§“ signs (read as
„6“, „8“, „89“), and бр. 105/1992 and 48/1993 were not read at all. By issue: бр. 28/1992 53 of
69, бр. 62/2010 31 of 58, бр. 98/1997 26 of 79, бр. 68/1999 25 of 43, бр. 45/1995 20 of 47 …;
nearly every failure after 1992 was a later law's step on a unit the misread laws never made
(чл. 10б, 10в, 37б – 37д, ПЗР § 4 – 4к).

Hand-checked materials (`data/dvpdf/hand`, read from the page images on dv.parliament.bg and
checked word by word against them, as engine round 3's; each `sources.json` entry names the
issue, its PDF's sha256, the pages and what was set otherwise than printed):

- the base, ДВ бр. 17/1991 (pp. 1 – 5): чл. 1 – 33, ДР § 1 – 2, ПЗР § 3 – 10;
- the ЗИД of бр. 28/1992 (pp. 1 – 6: §§ 1 – 41, the new ПЗР § 3, 4, 4а – 4и, 7 – 15), бр.
  46/1992, бр. 105/1992, бр. 48/1993 (pp. 1 – 2) and бр. 83/1993.

Transcribed by subagents from 250 dpi tiles of the 150 ppi scans and spot-checked here against
the page images. A material now also replaces the OCR's act whose title differs from its own by
a letter or two (`pre2003._same_title`: бр. 105/1992, read „… изменение ка Закона …“). The
pre2003 cut ran with `--only` on ЗСПЗЗ and ЗВСОНИ, which бр. 28/1992, § 40 amends too (scale
run 50740808698, OCR, published to this branch).

Engine rules, general, each tested (`pipeline/tests/test_zspzz.py`):

- **„се добавя изречение второ:“** is „се създава изречение второ:“ (бр. 45/1995, § 27; бр.
  98/1997, § 15); **„Накрая се създават нови изречения:“** go after the last (бр. 98/1997, §
  13); **„В ал. 2 накрая се създава изречение: „…““** with no ordinal (бр. 106/2023, § 9, ЗКПО
  чл. 209); **„последното изречение се заличава“** (бр. 98/1997, § 12).
- **„след думите „Чужди държави“ се добавя съюзът „и“, а думите … се заличават“** (бр. 98/1997,
  § 2).
- **„В ал. 1 на § 4а …“**, „В ал. 2 на чл. 5 …“, „Точка 2 на ал. 1 …“: the unit of the unit
  named after it, before the first quote only (бр. 105/1992, § 1).
- **„Параграф 8 от преходните и заключителните разпоредби става § 16.“**, **„Член 10а става
  чл. 10в и се изменя така:“** without „досегашният“ (бр. 28/1992, §§ 11, 37 – 39; бр. 48/1993,
  § 6).
- **a § of the act is a whole unit** in a cascade over §§ of one law („§ 36. … се създават нови
  параграфи 8 … 15“, „§ 37. Параграф 8 … става § 16.“, бр. 28/1992): one group, the new §§ wait
  for the old ones to move (`timeline._WHOLE`); only where the §§ meet (`_secs_meet`), so the new
  ДР § 1 of бр. 33/2000, § 40 on ЗТТИ, beside its renamed zone's own § 1, joins no cascade.
- **„… се създава глава пета „а“ с чл. 37б – 37д: “ Г л а в а“ / „пета“ / „„а ““** (бр.
  99/2002, § 23): the chapter and its four articles, on which about 40 later steps depend.
- **„Параграфи 4 – 4ж се изменят така:“** under „В преходните и заключителните разпоредби …“:
  the range keeps its members though the targets took the zone (бр. 98/1997, § 29).
- **„Създава се раздел „Допълнителни разпоредби“:“** with the zone's heading and §§ below (бр.
  79/1996, § 20).
- **„… се заменят с думите “ със заповед …“.“**: new words opened with a closing quote (бр.
  45/1995, § 18).
- **a lower-case point of new text after its lead-in** („(4) Когато … се установи, че:“ / „1. в
  животновъдния обект … договорите се изменят …;“) is never an instruction (бр. 61/2015, § 10;
  бр. 33/2024, § 5).

Not modelled, documented: КС Решение № 12/1993 (ДВ бр. 64/1993) voids § 1 of the ЗИД of бр.
48/1993 in the part that adds чл. 10, ал. 7, т. 2; КС Решения № 7 and 8/1995 (бр. 59/1995) void
parts of §§ 4 and 20 of бр. 45/1995. Voiding part of an amending law's § is not modelled (as for
ЗВСВОНИ); those texts stay as the laws enacted them.

The 27 steps still not applied (of 829): бр. 68/1999 10 (fines in „лв.“ the text we hold does
not have; two sentence numbers in чл. 14 and 17), бр. 99/2002 5 (чл. 19а, whose ал. 1 бр.
98/1997, § 17 makes the article's text — „Алинея 1 става чл. 19а и се изменя така:“ is not read;
бр. 48/1993's new § 18, whose clash with бр. 28/1992's § 18 is not resolved), бр. 98/1997 2, бр.
62/2010 2, and one each in бр. 48/1993, 124/1997, 36/1998, 88/1998, 30/2006, 13/2007, 24/2007,
70/2024. None is in a scan.

Preview batches on this branch: 50741956161 (its publish ran before the cancel reached it:
release export-2026-12-19-50741956161, superseded), 50751507532 (ЗСПЗЗ 3.3 %; without
`_secs_meet` ЗТТСТИ lost 3 steps, and ЗКПО чл. 209, ал. 2 got a sentence insertion whose text
was not found — both fixed, checked by diagnose of batch 50771624007: ЗТТСТИ 47 as on main, ЗКПО
30 of 1081, one fewer), 50771624007 (cancelled when main moved to 33089523).

Final batch 50779186127 on main 33089523 (precision round 9 merged), as of 2026-12-19,
published as `export-2026-12-19-50779186127`. **ЗСПЗЗ published: 27 of 829 steps not applied
(3.3 %)**, 876 units, 969 references, two findings, both „За проверка“ and both holding against
ДВ: ПЗР § 3, ал. 3 → чл. 15, ал. 2 (бр. 98/1997, § 14 put a new ал. 2 before it: misdirected)
and чл. 17, ал. 7 → ал. 2 (repealed by бр. 99/2002, § 8). Held back now 4 (main 5): ЗУЗСО,
ЗВСВОНИ (failed steps), ЗМДТ, ЗДЛ (no HTML base). Curated acts: headline 190 „Вероятно“ and 106
„За проверка“ as on main; failed steps 974 (main 977); one provision with a new version, ЗКПО чл.
209, ал. 2 (бр. 106/2023's sentence now added). Automatic acts against main (compare run
50801993710): one new finding, ЗОСОИ чл. 6, ал. 11 → ал. 8 (repealed, signal); provisions with a
new version in ЗМСМА (3), ЗОСОИ, ЗПРПМ, ЗРТ (1 each) and ЗУПГМЖСВ (7: „Точка 2 на ал. 1 …“,
„В ал. 2 на чл. 5 …“ of бр. 62/1992 now read; 7 of 51 steps not applied, main 9); none
healed or changed.

Precision sample (seed 20261236, sample run 50802006520: 40 of the finer pool's 100, 20 of the
385 signals): none of its findings is in ЗСПЗЗ or in an act whose findings this branch changed;
the one in an act it touched (ЗРТ чл. 19д, ал. 1 → ЗЕТ чл. 16, a range member) is as on main and
holds, as round 3 read it. The rest are left to the precision lane.

## Seeds: ЗДЛ, ЗМДТ (`scale-seeds`)

The user decided on 21.12.2026 to publish the two laws held back for want of ДВ text from a
temporary, labelled seed of an approved ministry source (mjs.bg, caa.bg), as ЗЛС, ЗН and ЗОДОВ
were, once the ЗМДТ's missing issues had been read again. Neither law needed one in the end, and
neither ministry publishes either of them.

**ЗМДТ: the missing issues were another law's.** The 9 issues (бр. 1, 44, 62, 64 и 111/1999,
63, 78 и 109/2000, 117/2002) came from one history note: the Данъчно-осигурителен процесуален
кодекс (ДВ бр. 105/2005, idMat 1225), ПЗР § 13, prints „В Закона за местните данъци и такси
(обн., ДВ, бр. 153 от 1998 г.; попр., бр. 1 от 1999 г.; изм., бр. 44, 62, 64, 103 и 111 от 1999
г., бр. 63, 78 и 102 от 2000 г. …)“, the history of the Закон за данък върху добавената стойност
of 1998, word for word as its § 12 prints it the line before. The census took „бр. 153/1998“ for
a misprint of the ЗМДТ's promulgation (бр. 117/1997) and merged that note's issues into the ЗМДТ.
Read in the issue PDFs on dv.parliament.bg, each prints the ЗДДС's amendment and nothing on the
ЗМДТ (бр. 1/1999 its correction; 44/1999 the ЗИД на ЗБЧК, § 3; 62/1999 the Закон за лечебните
заведения, § 11; 64/1999 the ЗЕЕЕ, § 11; 63/2000 the ЗИД на Закона за митниците, § 60; 78/2000
the Закон за лова и опазване на дивеча, § 8; 117/2002 the ЗИД на ЗДДС). Every other note of the
ЗМДТ lists бр. 71, 83, 105 и 153/1998, 103/1999, 34 и 102/2000, 109/2001, 28, 45, 56 и 119/2002.
No older name: the law has had one title since 1997.

- **Census fact** (`data/bulk/census-facts.yaml`, `misprints` with `noteOf`): a note printed
  with another law's history after this law's name; the misprinted act is still merged into
  the law, its issues are not (`census.apply_facts`, `tests/test_census_facts.py`).
- **pre2003** (scale run 50765034919, `--only` the ЗМДТ): base бр. 117/1997 and the 11 amending
  acts of 1998 – 2002 cut from ДВ; бр. 109/2000 (a misprint of 109/2001 in one note, ДВ бр.
  95/2009) and бр. 109/2001 stay unresolved, 2 of 13 — status `ok`.
- **Still held back, now by the engine:** 159 of 796 amendment steps not applied (20.0 %; 37
  more superseded). Diagnose run 50790679401: бр. 119/2002 47 of 102 (amounts the base prints in
  old leva, deleted by the ЗИД in new: „0,7 лв.“, „от 0,1 до 0,2 лв. на 1 куб.м“ — the
  denomination of 1999 is not applied to the base), бр. 100/2005 27 of 52, бр. 153/1998 18 of 60
  (the § 32 points of an article the cut does not place), бр. 112/2003 8 of 28, бр. 98/2018 7 of
  47. These are for the engine lane; no seed is needed or available.

**ЗДЛ: no source.** ДВ бр. 20 of 5.03.1999 has no file on dv.parliament.bg (unchanged). mjs.bg
„Нормативни актове → Закони“ lists 20 laws, „Кодекси“ 6; neither the ЗДЛ nor the ЗМДТ is among
them. caa.bg's search finds nothing for „деноминация“. No other approved source holds it, so the
ЗДЛ stays held back with its reason („base issue бр. 20/1999: the issue list gives no PDF for
it“). A letter asks the ДВ editorial office for the issue and whether it can go online:
`docs/letters/dv-br-20-1999.md` (a draft for the user to send). No seed import changed, so the
export has no seed to label.

Final batch on scale-seeds (main 3042f6f3, ЗСПЗЗ, merged): scale run 50812159968, release
`export-2026-12-19-50812159968` (as of 2026-12-19), compared with main's
`export-2026-12-19-50779186127`: **337 published, held back 4** (ЗУЗСО, ЗВСВОНИ, ЗМДТ, ЗДЛ), as
on main. Curated headline 190 „Вероятно“ and 106 „За проверка“, automatic 355 / 122, as on main;
no finding new, healed or changed in any act. 25 act files differ from main's: their citations of
the ЗМДТ („Закона за местните данъци и такси“, „по чл. 5а от …“) now resolve to the act, held
back, instead of to an unknown act; both are outside the check (`kernel.scope: "outside"`), so
`references` +23 curated and +11 automatic, `outside` +35 and +20, no verdict.

Precision sample (seed 20261238, sample run 50841399128, 40 of the finer pool's 100 and 20
signals): none is in a law this round changed, and all 60 already carry a verdict of AI review
round 9 in `data/review/ai`: 40 hold, 20 hold. They were not read again.

## Precision round 10 (`scale-precision-10`)

Round 9's „Left for the next round“ and AI review round 9's rebuild causes: misses that left a
wrong text on the site. Each rule is general and tested (`pipeline/tests/test_precision_round10.py`),
each read against ДВ; the laws named are where it was found.

- **ЗТТСТИ чл. 18а** (ДВ бр. 110/1996, §§ 12 – 13): „Досегашните глави шеста, седма, осма и девета
  стават съответно седма, осма, девета и десета.“ was not read („cannot pair 0 old with 0 new
  numbers“), so § 12's new глава шеста with чл. 18а found the slot taken and was dropped. Several
  chapters renumbered in one list are read now (ordinals in words, „двадесет и трета“ kept
  whole); the cascade puts § 12 after them. ДВ бр. 33/2000, § 16 („Член 18а се изменя така:“)
  now applies too.
- **ЗКВНВП чл. 45а – 45в** (ДВ бр. 22/2010, § 39: „Членове 45а – 45в се отменят.“): чл. 45в went
  with ДВ бр. 55/2007, § 26, and the step failed on it („chl-45v is already repealed“), so 45а
  and 45б stayed live. A range's end already repealed is no member, as one inside it is not.
- **ЗПУ** (ДВ бр. 26/2003): „4. Създават се ал. 5, 6, 7, 8, 9, 10, 11 и 12: „(5) …“ opens the new
  text on the instruction's line; ал. 6 – 12 below were glued into ал. 5 (§ 34, чл. 59). „„7.
  спазват … хората.“ § 11. В чл. 23 се създават ал. 3, 4, 5 и 6: …“: the next § run into the
  last line of new text was glued into чл. 20, ал. 1, т. 7 (§§ 10 – 11). Both are split now (the
  first also for „Член 9 се изменя така: „Чл. 9. (1) …“).
- **ЗМСМА чл. 9** (ДВ бр. 65/1995, § 5, a scan): „Член 9 се изменя така: Цена 10 лв. „Чл. 9. (1) …“:
  the issue's price between the instruction and its new text, which ran ал. 1 – 3 together. The
  price is dropped there too, and the line split as above; бр. 69/2003, § 6 („В ал. 3, т. 5 …“)
  applies now.
- **ЗС чл. 9** (ДВ бр. 98/2008, § 10): „Член 9 се изменя така: „Чл. 9. … 6. изготвя … за
  съответната година“; / 7. определя … / 9. утвърждава … методики.““ — a stray closing quote
  after т. 6; т. 7 – 9 were read as instructions and lost. A quote closed in a list of lower-case
  points numbered on is stray.
- **ЗС глава седма** (ДВ бр. 39/2005, § 9): „В глава седма раздели II и III се отменят.“ repealed
  the whole глава with чл. 28, which бр. 81/2005 and 98/2008 amend (12 failed steps). Plural
  раздели of the глава named are read.
- **ЗБЛД** (ДВ бр. 14/2018, § 10, in force 17.02.2018): „1. Създава се нова ал. 4 … 2. Досегашните
  ал. 4, 5, 6 и 7 стават съответно ал. 5, 6, 7 и 8“ in чл. 18, where ал. 6 and 7 are бр.
  101/2016's, in force from 1.01.2019. The renumbering waited for them (`defer_to_pending`), the
  new ал. 4 did not: in 2018 it pushed the old ал. 4 and 5 up, and in 2019 they moved again — the
  text of чл. 18 has been wrong since. A renumbering that waits now takes the §'s other ops on
  that article with it (the date comes from бр. 101/2016, not from § 14's „Параграф 12 влиза в
  сила от 1 януари 2019 г.“).
- **ЗУКТС чл. 4а** (ДВ бр. 25/2001, the ЗИД на КТ, a scan): „… трудов стаж“. 5 113. В Закона за
  уреждане на колективните трудови спорове …“, and „594.“, „5 93.Вчл. 359“ before it: a § read as
  5, 6 or 8 is now taken before three digits and with no space after its dot, so § 113 (чл. 4,
  ал. 1; new чл. 4а; чл. 5, ал. 4; чл. 11, ал. 1; чл. 16, т. 2; чл. 17, ал. 5) is read.
- **OCR in citations of the scans** (`dvpdf.ocr_glue`): „членове 3, 4, 11, ал, 2и Зи чл. 14“
  (ЗУКТС чл. 16, т. 2: „ал. 2 и 3 и чл. 14“), „т. 1,2и4“ (ЗСН чл. 13, ал. 2), „точки Ти 2 иал. 2
  от Конституцията“ (ЗКС (1991) чл. 12, ал. 1, т. 7), „по реда на 8 3, ал. 3“ (ЗСН ПЗР § 4: §
  3), „чл. 3, ал. 2 и 8 4“, „по 6 4, ал. 2“ (ЗЗ (2001) ПЗР § 3: § 4), „т. 1, 2 иЗ от чл. 50“
  (ЗАПСМП чл. 57: „и 3“).
- **ЗРВКУ чл. 13, ал. 1, т. 2, б. „в“** (written by ДВ бр. 65/2006, § 132, the ЗИД на ЗВ): „… чл.
  192в и § 139 от преходните и заключителните разпоредби на Закона за водите“. The ЗВ's own ПЗР
  never had a § 139; the amending law's, which runs on past its § 132, has. A § of the act an
  amending law amends, numbered past the § that writes the words (from § 50 on), is the amending
  law's own: an act outside the check, not a unit of the ЗВ.
- **ЗГВ чл. 12** (AI review round 9: unsettled, „truncated“): not truncated. ДВ бр. 87/2025, § 9
  prints „„Чл. 16у. … определени в Националната програма за сигурност на гражданското
  въздухоплаване по чл. 12, ал. 3, …““ (idMat 237772); чл. 12 is „Разпоредбите на този закон се
  прилагат към: а) … б) … в) …“, with no алинеи, as the caa.bg seed prints it, and the programme
  is чл. 11, ал. 3. The finding holds (broken since ДВ бр. 87/2025 came into force; the export
  dates it from the seed, 16.04.2026, the known limit).

- **ЗЗТ приложения № 1 и 2** (ДВ бр. 28/2000, § 14, a scan): „Приложения № 1 и 2 към чл. 8, ал. 1
  се изменят, както следва:“ was read as a replacement of чл. 8, ал. 1, whose text has been the
  annexes' tables since (on main too). Several annexes replaced whole are read as such, each
  with its new text from its own title on (the ЗЗТ recipe does not consolidate annexes: the
  step fails, and чл. 8, ал. 1 keeps its text). Found by AI review round 10: the first batch's
  OCR rule „ал, 2“ → „ал. 2“ also took „т,“, and read the forest compartments „736 п – т, 9“,
  „83г – т, 4 – 9“ (приложение № 1, ПЗР § 2, ал. 1) as points: 13 false findings. Only „ал,“ and
  „чл,“ are read so now.
- **ЗБЛД ПЗР §§ 12 – 22** (ДВ бр. 67/1999, § 5: „Създават се § 12, 13, … и 22:“), not applied on
  main, now are: 7 new findings, § 22 (entry into force) → §§ 12 – 18 (repealed by ДВ бр.
  113/1999, § 2), all hold.

- **ЗУЗСО чл. 15, ал. 1** (engine round 4's sample): „… се означават с буква „д“ след буквения
  индекс на устройствената зона“ — a letter written into an index or a code („след/пред/към …
  индекс, код“) is no буква of a provision.

First batch (scale run 50847389506, `export-2026-12-19-50847389506`, as of 19.12.2026, compared
with main's `export-2026-12-19-50812159968`): 337 published, held back 4 (as main). Curated
190 „Вероятно“ and 106 „За проверка“, as main. Automatic „Вероятно“ 355 → 354 (ЗКВНВП чл. 45а,
т. 1 → чл. 37, ал. 5: чл. 45а is repealed from 2010 now, and its words no longer cite), „За
проверка“ 122 → 146 (ЗЗТ 13, ЗБЛД 7, ЗАПСМП 3, ЗТТСТИ 1). Failed steps of automatic acts 1520 →
1432 (ЗПУ 56 → 35, ЗБЛД 44 → 12, ЗС 20 → 2, ЗТТСТИ 44 → 39, ЗМСМА, ЗКВНВП). Gone from the
rejected lists, the false findings round 9 read in ЗПУ (9), ЗУКТС (2), ЗСН (2), ЗС, ЗМСМА, ЗБЛД,
ЗРВКУ, ЗКС (1991) and ЗЗ (2001): their citations now read right.

AI review round 10 (dossiers run 50875524130, pool `unreviewed` of the first batch: 34 findings in
2 files, the whole pool; two reviewer agents against the dossiers' ДВ lines and the dv.parliament.bg
pages; and ЗГВ чл. 16у from the `automatic` pool, run 50876310768): **18 hold, 17 false, none
unsettled.**
- Hold: ЗБЛД ПЗР § 22 → §§ 12 – 18 ×7; ЗТТСТИ ПЗР § 3 → чл. 18а, ал. 1, 2, 4, 5 (spent, реколта
  1996; ДВ бр. 50/2012, § 9 repealed глава шеста with чл. 18а; бр. 19/2016's new чл. 18а has one
  алинея); ЗКФН чл. 16, ал. 1, т. 1 and чл. 17, ал. 1, т. 1 → чл. 13, ал. 1, т. 48 (curated:
  `review` added, tier unchanged); ЗОСОИ чл. 6, ал. 11 → ал. 8; ЗРБ ПЗР § 15, т. 1; ЗЗО чл. 72,
  ал. 10 → ал. 7; ЗСПЗЗ чл. 17, ал. 7 → ал. 2; ЗГВ чл. 16у → чл. 12, ал. 3 (above).
- False: ЗЗТ ×13 (the „т,“ rule, fixed before the final batch); ЗАПСМП чл. 57 ×3 („т. 1, 2 и 3
  от чл. 56“ in ДВ бр. 56/1993, p. 9; the scan reads „50“: a misread digit, left); ЗСПЗЗ ПЗР § 3,
  ал. 3 → чл. 15, ал. 2 (the new ал. 2 of ДВ бр. 98/1997 is the rule on reduced land the § means).
**Final batch** on main 34fae098 (engine round 4 merged; ЗУЗСО and ЗВСВОНИ published), with the
„т,“ and annex fixes, the ЗУЗСО rule and AI review round 10's verdicts: scale run 50881489132,
`export-2026-12-19-50881489132`, as of 19.12.2026, compared with main's
`export-2026-12-19-50844560273`: **339 published, held back 2** (ЗМДТ, ЗДЛ), as main. Curated
**190 „Вероятно“ and 106 „За проверка“, as main** (ЗКФН чл. 16 and 17 → чл. 13, ал. 1, т. 48 and
ЗЗО чл. 72, ал. 10 carry an AI `review` now; no tier moves). Automatic „Вероятно“ 355 → 369,
„За проверка“ 125 → 116: +7 ЗБЛД ПЗР § 22 → §§ 12 – 18 (new, hold), ЗТТСТИ ПЗР § 3 → чл. 18а,
ал. 1, 2, 4, 5 (dated anew: repealed with глава шеста from 7.07.2012, ал. 4 and 5 gone from
25.04.2000; hold), and ЗГВ чл. 16у, ЗОСОИ чл. 6, ал. 11, ЗРБ ПЗР § 15, т. 1, ЗСПЗЗ чл. 17, ал. 7
lifted by their holds; gone: ЗКВНВП чл. 45а, т. 1 (чл. 45а repealed), ЗСПЗЗ ПЗР § 3, ал. 3 (false, kept
as rejected; so ЗАПСМП чл. 57 ×3, new and false), ЗУЗСО чл. 15, ал. 1 („буква „д“ … индекс“). ЗЗТ: no
new finding (the „т,“ rule fixed before this batch). Failed steps of the automatic acts 1525 →
1437.

The final batch's `unreviewed` dossiers (run 50908305645): 2 findings, both engine round 4's
laws, read against ДВ: ЗУЗСО ПЗР § 7, ал. 3 → ЗУТ чл. 121, ал. 1 (repealed by ДВ бр. 82/2012) and
ЗВСВОНИ ДР § 2, ал. 1 → ЗОбС ПЗР § 11 (repealed by ДВ бр. 101/2004, § 73): **2 hold**, committed;
they lift with the next batch. Precision sample (seed 20261239, sample run 50908319176, 40 of the
finer pool's 111, 20 of the 382 signals): **40 of 40 and 20 of 20 carry a current „holds“ verdict**
(rounds 5 – 10); in acts this round changed, ЗС ПЗР § 3, ал. 1 ×2 and § 7 ×2, ЗКВНВП чл. 36д,
ал. 1 and ЗБЛД ПЗР § 22 → § 18 — none read again.

Left: ЗАПСМП чл. 57 reads „чл. 50“ where ДВ бр. 56/1993 prints „чл. 56“ (a misread digit in the
scan; the finding is rejected, the text on the site keeps the digit); ЗМДТ's three items of
engine round 4 (бр. 153/1998, § 32; бр. 100/2005; the new глава първа of бр. 119/2002) were not
reached in this round; ЗТТСТИ бр. 33/2000, § 17 (чл. 19 – 19а, 5 steps) and ЗС's remaining 2
failed steps.

## Engine round 4 (`scale-engine-4`)

Decision of 21.12.2026: annex tables are modelled down to the cell, so that ЗУЗСО can be
published; second, a КС ruling that voids one § of an amending law (ЗВСВОНИ). Each rule is
general and tested (`pipeline/tests/test_engine_round4.py`).

**Annex tables.** An annex that is a table has units down to the cell (schema, Lean `Seg`,
web paths): its columns `pril/kol-6` (`{t: "col"}`, the printed column number; text: the
column's name, heading: a heading over several columns, „Устройствени параметри“), its rows —
a row the table numbers is a точка, as ДВ names it („В т. 5, колона 6 …“: `pril/t-5`), a row
without a number `pril/red-2` (`{t: "row"}`, numbered by its place among such rows, its
heading the words of its first cell; its label in the export is „Приложение, ред „Група
жилищни устройствени зони““) — and each cell under its row, `pril/t-5/kol-6`, whose words keep
their lines (paragraphs, the values of the upper and lower sub-rows). A row's parent is its
group (the „ГРУПА …“ row before it; a group's, the category over it), which keeps the table's
order when rows are put in or renumbered; a row across the table without cells keeps its own
words, its points under it (the notes after т. 68). The reader labels a cell by its column's
name and keeps its lines.

- **Where the table comes from.** ДВ's HTML of ЗУЗСО (бр. 106/2006) ends „(Забележка на
  редакцията: виж приложението в PDF-а на броя)“: the annex is only in the issue PDF. It is
  written out in `data/dvpdf/annex/zuzso-2006-106.txt` (a table markup, `⟦таблица⟧`,
  `⟦ред 5⟧`, `⟦клетка 6⟧ …`) from the PDF's text layer and page images (pages 8 – 19), checked
  word by word and then page by page against the images, and listed with the PDF's and the
  text's sha256 in `data/dvpdf/annexes.yaml`; the build puts it in where the HTML says so
  (`with_pdf_annexes`). Any other act whose HTML leaves an annex to the PDF can be added the
  same way. The print has 67 numbered rows (no т. 52; бр. 31/2018, т. 28 renumbers 53 – 60 to
  52 – 59), 19 rows without a number and the 9 notes after т. 68. As printed: „кв.м“, Latin
  „PG“; the em dash written as ДВ's HTML writes it („ – “).
- **Reading cell instructions** (ДВ бр. 31/2018, § 21; бр. 41/2007, 82/2012, 17/2018): „в
  наименованието на колона 6“, „в колона 6 на ред „…““ / „на графа „…““, „в текста на ред „…“
  в колона 6“, „в колона 6 на т. 1“, „в т. 7, колона 6“, „на ред 28, колона първа“, „в т. 5:“ +
  „в колона 2 …“, „Досегашната т. 61 става т. 60 и в нея в колона 6 думите …“, „Създава се нов
  ред т. 11а: „…“, като в нея в колона 6 се вписва текстът „…“, в колона 7 …“ (a row and its
  cells, in its group after т. 11), „В колона 6 на ред „…“ се създава нов текст:“ + its lines
  (a cell's words as written, points and all: a cell holds no units), „т. 44, колона 6 текстът
  се изменя така“, „Точки 1 – 9 след досегашната т. 68 се отменят“ (the points of the row after
  the row that was т. 68 when the law began). A row named by its words is found in the table
  case and dashes aside; „в приложението по чл. 3, ал. 2“ is „към“.
- **Backwards compatibility.** An instruction naming a column of an annex the act does not
  have as a table (ЗДДС, бр. 14/2022, § 47: „наименованието на колона 2“; ЗПК, бр. 91/2012:
  „т. 4 колона втора“) is read as before: an edit not read, on the row, never on the whole
  annex.
- **Sentences** (general): „досегашните изречения трето, четвърто и пето се заличават“ after
  „след изречение второ се създава ново изречение трето“ in the same law are the sentences as
  numbered before the law (one down each); a place's abbreviation does not end a sentence („гр.
  Банкя“, „ж.к. Младост“, „бул.“, „ул.“); „изречение второ и думите „…“ се заличават“ is the
  words, then the sentence; „кв. м“ quoted is the text's „кв.м“.

**КС rulings on amending laws** (ЗВСВОНИ):

- **One § of an amending law voided** („Обявява за противоконституционен § 1 от Закона за
  изменение и допълнение … (ДВ, бр. 51 от 1996 г.)“): a § that only created units voids them (as
  before); a § that changed words the act had is undone from the ruling's day — every unit it
  touched takes back the words it had the day before the law entered into force, a unit it
  created is voided. Not when another § of the same law or a later law changed the same units
  since (their words build on the voided ones: the step fails and says so), nor when the §
  renumbered (`timeline._revive_point`).
- **A corrected ruling** („Допуска поправка на очевидна фактическа грешка в Решение № 11 … (ДВ,
  бр. 61 от 1996 г.), като изразът „§ 4 ЗИДЗВСОНИ (ДВ, бр. 51 от 1996 г.)“ навсякъде в
  решението да се чете „§ 4 от допълнителните разпоредби на Закона за …, създаден с § 2, т. 2 …““,
  КС Решение № 16/1996): the corrected ruling is read in the corrected words, from its own day
  — ЗВСВОНИ ДР § 4 is voided from 23.07.1996.
- **Words another act added to ours** („Параграф 1, т. 1, буква „а“ от преходните и
  заключителните разпоредби [of the ЗОСОИ] в частта, с която към чл. 2, ал. 1 от [ЗВСВОНИ] се
  добавя „по Закона за конфискуване …““, КС Решение № 4/1998): those words are struck from our
  unit; the court quotes them loosely and leaves the quote open, so the words from the quote's
  first five to its last four are struck when they are found once and about as long; the
  ЗОСОИ's own provisions are not ours.
- **A ruling on two laws** („Обявява за противоконституционен Закона … (ДВ, бр. 20 от 1995
  г.). Обявява за противоконституционен Закона … (ДВ, бр. 40 от 1995 г.).“, КС Решение №
  9/1995): each sentence voids the law it names (the second was read as the first's).
- **A law voided whole**: its failed steps are superseded by the ruling, as a unit replaced
  whole supersedes them (they no longer matter from the ruling's day).
- „Текстът на чл. 5 става ал. 1 и се създава ал. 2:“ and „накрая се добавя текстът:“ with the
  words on the next line (ДВ бр. 107/1997, ЗОСОИ § 1 on ЗВСВОНИ; the latter step was read as
  nothing before).

Final batch on main 87b54c31 merged (precision round 9, ЗСПЗЗ, seeds): scale run 50844560273,
release `export-2026-12-19-50844560273` (as of 2026-12-19), compared with main's
`export-2026-12-19-50812159968`: **339 published** (49 curated, 290 automatic; main 288),
**held back 2** (main 4): ЗМДТ (158 of 799 steps, 19.8 %; see below) and ЗДЛ (no base on
dv.parliament.bg). Newly published: **ЗУЗСО** (1 of 169 steps not applied, 0.6 %; 3 applied
from gated AI proposals of `data/review/applier`: бр. 31/2018, §§ 2, 3, 18; the one left is т. 9,
колона 6, ДВ's „на база“ for the print's „на базата на“) and **ЗВСВОНИ** (1 of 38, 2.6 %; 3 more
not applied, superseded by the КС rulings that voided their laws whole). Curated acts: headline
190 „Вероятно“ and 106 „За проверка“ as on main; no finding new, healed or changed, no provision
with a new version. Automatic acts: 3 new findings, all „За проверка“ and all in the two new
laws (ЗУЗСО ПЗР § 7, ал. 3 → ЗУТ чл. 121, ал. 1, repealed; ЗУЗСО чл. 15, ал. 1 → „б. „д““ of its
own, dangling; ЗВСВОНИ ДР § 2, ал. 1 → ЗОбС ПЗР § 11, repealed); no other act changed. An
earlier preview showed ЗДС чл. 3 voided wrongly (КС Решение № 11/2011 names „§ 52 от Закона
за изменение …“, and the first § the ruling's text named elsewhere was taken); fixed before this
batch: the § is the one the ruling's sentence names.

Precision sample (seed 20261237, sample run 50879449120, 40 of the finer pool and 20 signals):
no finding of the two new laws fell into it. Their three findings, read against ДВ: ЗУЗСО ПЗР §
7, ал. 3 → ЗУТ чл. 121, ал. 1 (repealed by бр. 82/2012) and ЗВСВОНИ ДР § 2, ал. 1 → ЗОбС ПЗР
§ 11 hold; ЗУЗСО чл. 15, ал. 1 → „б. „д““ is false — „се означават с буква „д“ след буквения
индекс на устройствената зона“ names a letter of a zone's index, not a буква of a provision
(for the next precision round). The sample's other findings are in acts this round left
unchanged.

**The denomination of 1999** (asked for ЗМДТ, optional): amounts under 1000 old leva in a text
promulgated before 1999 are read in new leva too („от 50 до 150 лв. на 1 куб. м“ → „от 0,05 до
0,15 лв.“, ЗМДТ чл. 101 of бр. 117/1997; the Закон за деноминация на лева, бр. 20/1999, from
5.07.1999, every amount fixed in leva), as the larger amounts already were; not in a text of
1999, which may already state new leva. A quote „12,50 лв.“ finds „12,5 лв.“. A local rebuild of
ЗМДТ from the prepare pickles of batch 50812159968: бр. 119/2002 fails 24 of its steps (was 47),
the act 158 of 799 (19.8 %): the rest are words and amounts the failed steps of бр. 153/1998
(its § 32's points not placed) and бр. 100/2005 should have written, and the whole new глава
първа of бр. 119/2002 („Глава първа се изменя така: “ Г л а в а …“, no new text read). ЗМДТ stays
held back; those three are its next items.

Local rebuilds from the prepare pickles of scale run 50719329612: ЗУЗСО 4 of 169 steps not
applied (2.4 %; was 67 of 171): three outside the annex (бр. 31/2018, §§ 2, 3, 18: words the
text does not have) and т. 9, колона 6, whose words ДВ quotes as „изготвени на база
обемноустройствени проучвания“ where the print has „на базата на“. ЗВСВОНИ 1 of 38 (2.6 %; was
12 of 37): бр. 51/1996, § 3 „Досегашният § 2 става § 5“, the § standing in the closing zone
the voided law of бр. 87/1995 had retitled.

## Engine round 5 (`scale-engine-5`)

ЗМДТ under the 10 % bar (precision round 10 left it held back at 158 of 799 steps, 19.8 %),
and precision round 10's leftovers. Each rule is general and tested
(`pipeline/tests/test_engine_round5.py`), each read against ДВ; the laws named are where it
was found. Diagnose run 50909859026 (`failed-steps.py` over batch 50881489132's pickles: ЗМДТ,
ЗС, ЗТТСТИ), then local rebuilds of the ЗМДТ from its recipe.

**ДВ бр. 109/2001 was a missing amending law.** The census left бр. 109/2001 unresolved („a
scan without a text layer“; the seeds' pre2003 run had no OCR). Its ЗИД на ЗМДТ (pp. 10 – 15,
§§ 1 – 55: the пътен данък, the new amounts of 2002 for чл. 74 – 113, приложение № 1
repealed) is what бр. 119/2002 quotes: „от 0,1 до 0,2 лв. на 1 куб.м“ in чл. 101, „1,15 лв.“
in чл. 110, „в размер от 5 до 20 лв.“ in чл. 91 are its numbers, not the denomination's. Read
from the page images and checked word by word against them
(`data/dvpdf/hand/2001-109-zid-zmdt.txt`, sources.json records what was set otherwise: ДВ's
“к“, „цифрата „3 ““, the table of § 50 row by row; the new приложение № 3, printed after the
chair's line with no § to put it in, left out). Cut again with OCR for the issue's other acts
(scale runs 50913092950, 50914613294): ЗМДТ 12 amending acts of 1998 – 2002, бр. 109/2000
(a misprint of 109/2001 in one note) the one unresolved.

Rules:

- **Points listed under a буква** (ДВ бр. 153/1998, § 32, т. 6 on ЗМДТ чл. 24): „6. В чл. 24
  се правят следните изменения и допълнения: / а) в ал. 1: / 1. в т. 1 накрая … / … / 8.
  Създава се т. 17: … / б) алинея 2 се изменя така: … / 7. В чл. 26 …“. The точки 1 – 8 were
  read as the §'s own, with no article (12 failed steps); a list that opens at 1 under a
  буква ending with a colon runs on while its numbers do, and the next буква of the точка
  closes it.
- **An annex's unit named after a comma** (бр. 153/1998, § 32, т. 31): „В приложение № 1, чл.
  3, ал. 3, т. 2 се правят следните изменения: / а) в буква „а“ …“ — the article of the
  annex was lost (`pril-1/b-a`).
- **Annexes made of articles** (ЗМДТ, ДВ бр. 117/1997, приложения № 1 и 2 „Норми за данъчна
  оценка на недвижимите имоти“): „Приложение № 1 Норми за …“ after the chair's line was read
  as closing words (designator and title on one line), and an annex written as a law (раздели
  „I.“, „II.“ with their titles below, членове, алинеи, точки, букви) as one unit. Both are
  read now: `pril-2/chl-6/al-1/t-1` as бр. 100/2005, § 16 and бр. 98/2018, § 39 name it (48
  failed steps on the annexes); a number a table set out in lines repeats is the table's
  words.
- **„Глава първа се изменя така: “ Г л а в а п ъ р в а“** (бр. 119/2002, § 1): a chapter
  replaced, its heading letter-spaced on the instruction's line after a misread opening quote,
  as „Създава се глава …: “ Г л а в а …“ already was; the new глава първа (чл. 1 – 9в) is
  read.
- **Units repealed beside a renumbering** (ЗТТИ, ДВ бр. 33/2000, § 17, т. 5): „Досегашните ал.
  4, 5 и 6 се отменят, а досегашната ал. 7 става чл. 19а, ал. 3.“ was one renumbering of ал.
  4 – 7 („cannot pair 4 old with 1 new numbers“), so the §'s new ал. 2 – 11 found ал. 4 taken.
  A renumbering's old units do not run across „се отменя(т)“.
- **A bare number of old leva** (бр. 153/1998, § 32, т. 13 and 29): „числото „50 000“ се заменя
  със „100 000““ in „данък 50 000 лв.“, read in new leva as „данък 50 лв.“: the old and the new
  number in thousands, as amounts („ 50 лв.“, „от 50 до “).
- **ЗС's two failed steps** (ДВ бр. 81/2005, § 11 and бр. 88/2005, § 64 on чл. 14, ал. 2,
  superseded since бр. 98/2008 rewrote the алинея; so the text of 2005 – 2008 was wrong): бр.
  81/2005 quotes „16 членове - представители на: …, Министерството на транспорта и
  съобщенията,“. Two causes. ДВ бр. 42/2001, § 6, т. 1 („думите „…аграрната реформа“ се
  заменят с „…“, „Министерството на транспорта“ – с „Министерството на транспорта и
  съобщенията“, а думите …“) lost its middle pair, which has neither „а“ nor „думите“ before
  it: such a pair is read now. And the quote types the text's dash as a hyphen: a quote's
  „ - “ is also looked for as „ – “.
- **„точката става запетая и се добавят думите …“** without „накрая“ (бр. 109/2001, § 2): the
  unit's final full stop, as „накрая точката става запетая …“ reads.
- **A point run into the line before** (ЗМДТ чл. 107, ДВ бр. 117/1997, cut from the PDF): „2.
  … – от 5000 до 10 000 лв.; 3.за презаверяване на скици …“ with „4. …“ below: т. 3 on a line
  of its own.
- **An article of an annex made of articles cites the annex's own article** (ЗМДТ, приложение
  № 2, чл. 14, ал. 4 и 5, ДВ бр. 105/2005: „… с изключение на населените места, посочени в чл.
  6, ал. 5“): чл. 6, ал. 5 of the annex, which lists them. The first batch read it as the
  law's чл. 6, ал. 5 (2 false „dangling“ findings); fixed before the final batch.
- **A unit of volume quoted together, written apart** (бр. 119/2002, § 33 on ЗМДТ чл. 101, т.
  1): „думите „от 0,1 до 0,2 лв. на 1 куб.м“ се заличават“ in „… на 1 куб. м;“.

**ЗАПСМП чл. 57** (precision round 10: the scan reads „т. 1, 2 иЗ от чл. 50“ where ДВ бр.
56/1993, p. 9 prints „т. 1, 2 и 3 от чл. 56“): corrected through the hand texts of the scans
(`data/dvpdf/hand/1993-056-zapsmp.txt`: the OCR's cut, with чл. 57 read from the page image;
sources.json says so), cut again in scale run 50913092950 (`dvpdf/auto/1993-056-6.txt`, one
line differs). The text on the site reads „чл. 56“; the three false findings → чл. 50 go.

**`test_citation_roundtrip`** (hypothesis): it drew „чл. 10а, ал. 1, т. 1 и 10б“, which the
parser reads as чл. 10а, ал. 1, т. 1 and чл. 10б — a lettered article after one of the same
number, as „чл. 38г, ал. 1, 38д“; the reading is right, so the generator keeps such a number
out of lists of точки as it did of алинеи; the case is a test of its own.

**Final batch** on main 2b8f20a8 (scale run 50956072191, `export-2026-12-19-50956072191`, as of
19.12.2026; compare run 51012507349 against main's `export-2026-12-19-50881489132`): **340
published, held back 1** (ЗДЛ: no base on dv.parliament.bg); main 339 and 2. **ЗМДТ is
published: 30 of 949 steps not applied (3.2 %; 15 more superseded)**, 0 findings; its 539
references all resolve. Curated **190 „Вероятно“ and 106 „За проверка“, as main**; no curated
finding new, healed or changed. Automatic „Вероятно“ 369 → 371, „За проверка“ 116 → 114: ЗУЗСО
ПЗР § 7, ал. 3 and ЗВСВОНИ ДР § 2, ал. 1 lifted by AI review round 10's holds; no finding new or
healed. ЗАПСМП's three rejected findings → чл. 50 are gone (the text reads чл. 56). Failed
steps (not superseded) of the automatic acts 1437 → 1474 (+30 ЗМДТ, now counted; ЗТТСТИ 36 →
32, ЗС 0 of 222 even counting superseded, was 2 of 221). Texts changed with no finding
changed: ЗТТСТИ чл. 19 (25 provisions, бр. 33/2000, § 17), ЗАПСМП чл. 57, ТЗ, ЗПРПМ, ЗСН, ЗСП,
ЗЗ (2001) (a provision or three each: the rules above). The first try (scale run 50916175826)
failed in certify (elan's download, 502) and showed ЗМДТ's two false findings on its annex,
fixed before the final batch. No new automatic finding, so no AI review this round.

Precision sample (seed 20261240, sample run 51012550101, 40 of the finer pool's 111 and 20 of
the 382 signals): **40 of 40 and 20 of 20 carry a current „holds“ verdict** (rounds 5 – 10). In
acts this round changed: ЗС ПЗР § 3, ал. 2 → чл. 32, т. 8 and § 7 → чл. 42, ал. 3 (both
repealed with раздели II и III of глава седма by ДВ бр. 39/2005, § 9, т. 3; ЗС's text this
round changed is чл. 14, ал. 2 only), read again: hold.

Left: ЗМДТ's 30 (бр. 103/1999, § 10, a list of units under one replacement not read; бр. 109/2001,
§ 23, „текстът до края се заменя с“; бр. 56/2002, § 6, a раздел of a глава replaced; бр.
94/2005 and later, words of the 2003 – 2005 tourism rules); ЗДЛ.

## Precision round 11 (`scale-precision-11`)

The automatic laws' failed amendment steps: 1437 in `export-2026-12-19-50881489132` (290
automatic acts), 1474 on main's `export-2026-12-19-50956072191` (291, with ЗМДТ published by
engine round 5). Ranked by count and share with the diagnose job (`job=diagnose acts=automatic`,
`scripts/failed-steps.py --automatic`: every automatic act with a failed step, a table of
failed, superseded, steps and share). The largest: КТК 95 (29.4 %), ЗБСППМН 51, ЗОСИ 45, ЗПБ
44, ЗМПВВППРБ 43, ЗТТСТИ 39, ЗЗВВХВС 48, ЗЕС 38, ЗАПСМП 38, ЗПУ 35, ЗДТ 30, ЗЕ 29. By cause:
„text not found“ 355, „op kind 'unparsed'“ 264, a target that does not exist 240 (mostly a
cascade of one miss), „the words … before the earliest text held are unknown“ 207 (КТК 78,
ЗОСИ 44, ЗБСППМН 39, ЗДТ 29, ЗА (1988) 19: acts whose earliest text is not held; nothing to
apply them to). Each rule below is general and tested (`pipeline/tests/test_precision_round11.py`),
each read against ДВ; the laws named are where it was found. ЗМДТ, ЗАПСМП чл. 57, ЗТТСТИ бр.
33/2000, § 17 and ЗС were left to engine round 5.

Base texts:

- **ЗЕ чл. 35** (ДВ бр. 107/2003): „(1) … енергийната ефективност. (2) За разходи по ал. 1 се
  приемат: 1. …“ on one line: ал. 2 was lost and its points went under ал. 1; the 13 steps on
  чл. 35, ал. 2 since 2007 failed. An алинея run into the line of the one before is split
  (when it is numbered on, outside quotes).
- **ЗПБ** (ДВ бр. 23/1999): „ЧАСТ ПЪРВА … Глава първа … Глава седма“, „ЧАСТ ВТОРА … Глава
  първа …“ — numbered parts that each number their chapters anew. Read flat, the chapters of
  later parts took the slugs of the earlier ones (chapter headings of част трета stood over
  част първа's articles). The chapters, and their раздели, nest in their part now; an
  instruction is read in the part and chapter it names („Заглавието на глава шеста от част
  първа“, „Наименованието на раздел II от глава втора на Част втора“, „В част втора, глава
  първа наименованието на раздел II“, „В част първа се създава глава осма с чл. 22а – 22к“).

Wordings of the amending laws:

- **The text to the end** in more wordings: „се поставя точка, а текстът до края се
  заличава“, „запетаята се заменя с точка и текстът докрая се заличава“, „запетаята след
  думата „средства“ се заменя с точка и текстът до края …“ (ЗОбС чл. 67), „запетаята се
  заличава и текстът до края …“, „запетаята и текстът докрая се заличават“, „изразът до края“,
  „след цифрата „2“ текстът докрая …“; „думите до края на изречението“ end that sentence only
  (ЗАДС т. 45).
- **Units struck out** are repealed: „В чл. 8, ал. 2 т. 1 и 3 се заличават.“, „Буква „б“ се
  заличава.“; **an ordinal sentence**: „първото изречение се заличава“ (ЗМСМА чл. 40).
- **Words after words struck out**: „след думите „т. 1, 2, 3“ числото „4“ се заличава“
  (ЗМСМА), „след думата „други“ се заличава думата „финансови““ (ЗМСФТРОМУ); not when more is
  done there („предлогът „на“ се заличава, поставя се запетая и се добавя …“, ЗБР чл. 100).
- **A conjunction that gives way to a comma and words**: „след думите „т. 1 и 3“ съюзът „и“
  се заличава, поставя се запетая и се добавя „данни за …““ (ЗОБВВПИ чл. 95а, ал. 2). Main
  deleted the conjunction and silently left the comma and the words out.
- **The word after the anchor gives way**: „след думите „допитване до населението“ се заличава
  думата „от“ и се добавя „чрез референдум или подписка на населението в““ (ДВ бр. 154/1998 on
  ЗАТУРБ чл. 17, ал. 1, т. 2). Main deleted the anchor words themselves.
- **Both commas**: „думите „които не са български граждани“ и запетаята пред и след тях се
  заличават“ (ДВ бр. 34/2019 on ЗДПУ чл. 20, т. 8; ЗМИП ДР § 1, т. 12, б. „в“; ЗВ (2002) чл.
  29, ал. 3; ЗБЛД ПЗР § 9г): main left one comma („Европейския съюз, и членовете“).
- **A conjunction after a new comma**: „точката и запетаята се заменят със запетая и се добавя
  съюзът „и““ (ЗМ (1998) чл. 127), „след думите „по МКСУ“ точката се заменя със запетая и се
  добавя съюзът „и““ (ЗМГО); with words other than a conjunction the sentence keeps its full
  stop (ЗАПСМП чл. 38, ал. 4).
- **Lists**: „думите „Българската народна банка“ и думата „банката“ се заменят с „БНБ““ (ВЗ),
  „думите „…“, както и думите „…“ се заличават“ (ЗЕ), „думите „…“, думите „…“ и думите „…“ се
  заличават“ (ЗОСОИ); never across two edits („думите „А“ се заменят с „Б“, думите „В“ …“)
  nor for „запетаята пред думата „левове“ и думата „левове““ (ЗМ (1998) чл. 243).
- **Words with the commas before and after them**: „думите „наричано по-нататък „Решение за
  приемане на еврото“ и запетаята пред и след тях се заличават“ (ЗВЕРБ чл. 3).
- **A conjunction added at the end**: „В т. 3 накрая се поставя запетая и се добавя съюзът
  „или““ (ЗКПО чл. 182, ал. 1, т. 3) drops the point's full stop: „…, или“.
- **A раздел named alone among several глави**: „Наименованието на раздел V се изменя така:
  „Държавен надзор върху дейността по доброволно здравно осигуряване““ (ДВ бр. 8/2003, § 12
  on ЗЗО) is the раздел V бр. 107/2002, § 77 created in глава трета. Main renamed глава
  втора's раздел V „Здравноосигурителни вноски“ instead; a раздел renumbered with its new name
  on the next line („… става раздел III и наименованието му се изменя така:“) is read too.
- **A раздел created by its name alone**: „След чл. 107з се създава раздел II с наименование
  „Административни наказания“.“ (ЗАДС), „след чл. 112 се създава нов раздел IV „…“.“
  (ЗМПВВППРБ): the name is the heading, the раздел is of its article's глава. **A раздел
  renumbered by its name**: „Досегашният раздел IV „Пристанищна администрация“ с чл. 113 - 115
  става раздел V.“, „Досегашният раздел V „…“ става раздел VII „…“.“ (ЗМПВВППРБ), in the one
  глава that has it, the new name with it.
- **A heading created for an article**: „В чл. 49д се създава заглавие: „…““ (ЗПОО),
  „Създава се заглавие: „Правомощия на кметовете на общини“.“ (ЗАПСМП чл. 94р).
- **A new lead-in keeps the points**: „§ 3. В чл. 2: 1. Текстът се изменя така: „… в една от
  следните категории:“ 2. В т. 4 …“ (ДВ бр. 114/2003 on ЗЗВВХВС): the whole article was
  replaced, its points lost, and the 14 steps on them failed.
- **New articles opened on the instruction's line**: „Създават се чл. 7а, 7б, 7в, 7г, 7д и 7е:
  „Чл. 7а. При договори …“ (ДВ бр. 114/2003 on ЗЗВВХВС): only чл. 7а was made and the step
  passed; чл. 7б – 7е and the 17 steps on them since were lost.
- **New алинеи run on in one line of new text**: „се създава § 4в: ,,§ 4в. (1) … (2) … (3) …
  (4) …“ (ДВ бр. 55/2018 on ЗВ).
- **A point created in the ДР**: „В допълнителните разпоредби се създава т. 28:“ (ЗЕВИ, ЗЗХТ,
  ЗППМ, ЗПООПЗПЕС): on the § whose points end just before it.
- Slips: „,,(3) …“ for „„(3) …“ (ЗБЛД, ЗТМТМ, ЗУЕС), „са заличава“, „думите„чл.“,
  „се добавя и „и 2““ (ЗЕС, ЗТИП, ЗХ), „означението „кг““ (ЗЧАВ), „предлогът „за““ in front
  (ЗВ), „се добавят думите „…““ with no place (ЗМСМА), „се поставя тире, добавя се „…“ и се
  поставя запетая“ (ЗЕС, ЗЗХТ), „запетайка“ (ЗЗТ), „Точка 4 изменя така“ (ЗЗП), a quote
  typed the wrong way round („думите “ 300 до 1000““, „„чл. 37, ал. 1 „се заменят“, ЗТИП,
  ЗВД), the opening quote left out („се заменят с § 1, т. 12““), a Latin look-alike letter
  („буква „o““, ЗЗП; „Буква „e““, ЗЗВВХВС), „В чл. 67 текстът става ал. 1.“ (ЗРТ).

Read against the text, not only the counts: every curated unit whose text differed from main's
in the round's third batch (scale run 51025386101; 21 curated acts) and every automatic unit
that lost words. Fixed before the final batch: „след думите „97а“ се добавя „97б“ и се поставя
запетая“ (ДВ бр. 105/2014 on ЗДДС чл. 101, ал. 8) puts the comma before the added words, as the
engine always did; a rule of this round that put it after them took commas out of ЗКИ, ЗДвП,
КСО, ЗПФИ, ЗП, ЗППЦК, ЗОП, ЗООС, ЗОВСРБ and АПК, and is gone. „думите „за целите на чл. 24, ал.
2, т. 1, буква „в“ се заличават“ (ЗДДФЛ ДР § 1, т. 24) are words, not буква „в“ struck out;
„последното изречение“ stays the engine's (ЗМИП чл. 108, ал. 6); КЗ's chapters, which run on
through its parts, stay flat.

The engine:

- **Words spaced otherwise in the text**, once in the unit: „в занаятчийско предприятие“ in a
  scan's „взанаятчийско предприятие“ (ЗЗ (2001) чл. 45), „Резолюция A.974(24)“ for the text's
  „A.974 (24)“ (КТК), „125/255“ for „125/ 255“ (ЗПУ).
- **Thousands in words or in figures**: „100 000 лв.“ for the text's „100 хил. лв.“ (ЗХ чл.
  30, ал. 4).
- **Old leva quoted against a denominated text**: „думите „от 150 000 до 500 000 лв.“ се
  заменят с „от 500 до 2000 лв.““ (ДВ бр. 68/1999 on ЗСПЗЗ чл. 38 – 40) where the text of 1991
  reads in new leva.
- **A sentence after a semicolon**, as ДВ counts it: „В чл. 55е, т. 6 изречение второ се
  заличава.“ in „… на животните; в случаите, когато …“ (ЗФ; ЗОИК чл. 5, т. 5; ЗМСМА).

**Final batch** on main 0fa41a04 (scale run 51041086629, `export-2026-12-19-51041086629`, as of 19.12.2026,
compared with main's `export-2026-12-19-50956072191`): **340 published, held back 1** (ЗДЛ), as
main. **Failed steps of the automatic acts 1474 → 1292** (−182, −12.3 %; not superseded 1268 →
1130), in 56 acts, none worse: ЗЗВВХВС 48 → 17, ЗЕ 29 → 16, ЗСПЗЗ 27 → 18, ЗПУ 35 → 27, ЗПБ 44 →
38, ЗМСМА 20 → 14, ЗМ (1998) 13 → 7, ЗТМТМ 8 → 3, ЗЧАВ 14 → 9, ЗЗХТ 4 → 0, ЗНИ 8 → 4, ЗАДС 16 →
12 …; of the curated acts 974 → 952. The largest left: КТК 94 (29.1 %, 78 of them on text not
held), ЗБР 57, ЗБСППМН 50, ЗОСИ 45, ЗМДТ 42, ЗМПВВППРБ 41, ЗПБ 38, ЗТТСТИ 35, ЗЕС 35, ЗАПСМП 35.
Curated: **190 „Вероятно“ and 106 „За проверка“, as main**; no curated finding new, gone or
moved (every one of the 106 „За проверка“ carried a current `holds` verdict before this round: 104
range members, „За проверка“ by design, and КСО чл. 122а, ал. 1, т. 7 and чл. 192б, ал. 8, both
dangling). Automatic: „Вероятно“ 371 → 368, „За проверка“ 114 → 117. Each change against ДВ:
ЗЕ чл. 35, ал. 1, т. 2 → чл. 4, ал. 2, т. 8 gone (the point is чл. 35, ал. 2, т. 2 now, repealed by
ДВ бр. 39/2024, § 4, which applies); ЗПУ чл. 74 → чл. 73 and ЗЗП ПЗР § 34 → чл. 186, ал. 2, т. 9
and ЗЗР чл. 115 → ЗЗВВХВС чл. 7е, ал. 9 back to „За проверка“, their verdicts stale (the citing
or the cited text changed: ДВ бр. 31/2022, § 12 on ЗПУ чл. 74 applies now; ЗЗВВХВС чл. 7е is
rebuilt); ЗСПЗЗ ПЗР § 3, ал. 3 → чл. 15, ал. 2 back as „misdirected“ (AI review round 10 read it
false); ЗВ чл. 48, ал. 1, т. 12 → ЗООС чл. 125, ал. 1, т. 5 up to „Вероятно“ (its `holds`, now
under the finer rule).

The final batch's `unreviewed` dossiers (run 51067773247): 4 findings, read against ДВ: **3
hold, 1 false**, committed; they lift with the next batch. Hold: ЗПУ чл. 74 → чл. 73 (repealed by
ДВ бр. 102/2010, § 50; чл. 74 in its 2023 wording still names it); ЗЗП ПЗР § 34 → чл. 186, ал. 2,
т. 9 (a spent entry-into-force §; ДВ бр. 13/2026 gives чл. 186 a new text whose ал. 2 has no
points); ЗЗР чл. 115 → ЗЗВВХВС чл. 7е, ал. 9 (gone with ДВ бр. 53/2018's new чл. 7е, now dated
26.06.2018 since чл. 7е is rebuilt). False: ЗСПЗЗ ПЗР § 3, ал. 3 → чл. 15, ал. 2 (the reduction of
land it means is today's ал. 2). Left `unsettled` from earlier rounds: ЗЧРБ чл. 33к, ал. 23 (the
coordinator's call), ЗЕС чл. 251г, ал. 3 → НК чл. 320, ал. 2 (ДВ бр. 84/2023's ЗИД на НК was not
found on dv.parliament.bg) and ЗВЕРБ чл. 43 → ЗКПО ДР § 1, т. 36 — read now: ДВ бр. 26/2025, §
27, т. 50, б. „в“ („точка 36 се отменя“, idMat 233694) repeals the point ЗВЕРБ чл. 43 still cites
(„ваучери за храна по § 1, т. 36 …“); it holds, for the next round's dossiers. The 106 curated
„За проверка“ all carried a current `holds` verdict already (rounds 5 – 10), and still do.

Precision sample (seed 20261241, sample run 51067835024, 40 of the finer pool's 111, 20 of the
382 signals): **40 of 40 and 20 of 20 carry a current „holds“ verdict.**

Read and left: ЗПБ ДР § 1, т. 35 – 53 (бр. 70/2008, § 83: „Създават се т. 35 - 53:“, its new
text not read), ЗОИК бр. 81/2025, § 64 („Създават се т. 69 – 86“ fails on a т. 2 read inside the new
text; the annex's points 1.1 – 4.12), ЗБР's and ЗЛОД's annex lists of species, the annexes no automatic
act models, КС rulings „в частта …“ on words, and the acts whose earliest text is not held.

## Precision round 12 (`scale-precision-12`)

The automatic laws' failed amendment steps after round 11: 1292 in `export-2026-12-19-51041086629`
(291 automatic acts), ranked with `job=diagnose acts=automatic` (run 51088124162). By cause: 345
„text not found“, 195 „unparsed“, 193 a target that does not exist (mostly a cascade of one
miss), 189 „the words … before the earliest text held are unknown“ (КТК, ЗОСИ, ЗБСППМН, ЗДТ, ЗА
(1988): nothing to apply them to). Each rule below is general and tested
(`pipeline/tests/test_precision_round12.py`), each read against ДВ; the laws named are where it
was found. ЗМДТ, ЗДЛ and the curated recipes were left alone.

Wordings and the source text:

- **New points with no opening quote**: „и) създават се т. 35 - 53:“ / „35. „повторно нарушение“
  е …“ … „53. … запаси.“ (ДВ бр. 70/2008, § 83 on ЗПБ ДР § 1): read as instructions, the 19
  definitions were lost and the 10 steps on them since (ЗПБ 38 → 4). The points named are taken,
  their букви after a lead-in, until the quote closes or the numbers stop.
- **A term whose opening quote ДВ left out**: „3. Създават се т. 8 – 11: „8. Данни за проверка на
  подписа“ са …“ (ДВ бр. 100/2010, § 39 on ЗЕДЕУУ ДР § 1): the points named go on.
- **A context item after new text left open**: „и) създават се т. 69 – 86: … 82. „Цена на
  суровия нефт тип „Брент“ … 86. … контрол.“ / 2. В § 2:“ (ДВ бр. 81/2025, § 64 on ЗОИК ДР):
  „2. В § 2:“ was read into the new text and § 2's points went to § 1.
- **A Latin „B“** for the preposition (ДВ бр. 54/2025, § 24 on ЗТТСТИ ДР; бр. 100/2019 on ЗАДС)
  and **a Latin letter in a new designator** („(1a)“, ДВ бр. 22/2024 on ЗОБВВПИ).
- **The points of a sole ДР §** named in a context: „В допълнителната разпоредба се правят
  следните изменения …: 2. В т. 5 думите …“ (ДВ бр. 87/2009, § 108 on ЗПУ), as „Точка 16 се
  отменя.“ of the same § already read.
- **A point run into its алинея**: „в чл. 18, ал. 3т. 2 и 3 се изменят така:“ (ДВ бр. 24/2018 on
  ЗНЗ).
- **New text opened with a closing quote** on its own line: „се създава изречение второ:“ /
  „“ Наредбата не се прилага за превоз на:“ / „1. пътници …“ (ДВ бр. 102/2005, § 2 on ЗАП чл. 12б).
- **A superscript after the article's dot**: „Чл. 251г.<sup>1</sup> (1) …“ (ДВ бр. 103/2016, § 10
  on ЗЕС) is „Чл. 251г1.“; and a КС ruling on it, „… чл. 251г1, ал. 1, изречение второ, ал. 3 и 4
  относно думите …“ (Решение № 15/2020, ДВ бр. 101/2020), voids a sentence and words, not the
  article (read as „чл. 251г“ and a whole „чл. 251г1“ before).
- **An unnumbered annex created**: „Създава се приложение към чл. 13, ал. 3:“ (ЗВП (2011),
  ЗООРПСМ, ЗДАНС, ЗКИ, ЗПФИ, …) as „Създава се приложение № 2 към …“. The editor's note
  („Забележка на редакцията: виж приложението в PDF-а на броя“, ДВ бр. 60/2012 on ЗДвП; бр.
  79/2005 on ЗКВНВП) is no text of the law: an annex left to the issue's PDF is made with its
  heading alone, and one cut from the PDF has its points without the note.
- **New leva quoted against a text of old leva**: „думите „от 50 до 300 лв.“ се заменят с „от 100
  до 500 лв.““ (ДВ бр. 39/2011, § 73 on ЗГР чл. 116) in „глоба от 50 000 до 300 000 лв.“ (ДВ бр.
  67/1999, set in old leva after 5 July 1999).
- **Conjunctions**: „преди думите „чл. 51б“ съюзът „и“ се заличава и се поставя запетая“ (ДВ бр.
  101/2016 on ЗТТСТИ чл. 52, ал. 1, т. 4), „след думите „X“ се поставя/добавя запетая [и|,]
  съюзът „и“ се заличава“ (ЗВ чл. 56, ал. 3; ЗЕ чл. 36ж, ал. 3; ЗНИ чл. 2, т. 2; ЗДвП чл. 143,
  ал. 16), „… се заличава и се добавя „…““ (ЗУЕС чл. 6, ал. 1, т. 9 and 12), „запетаята и съюзът
  „и“ се заличават и се поставя точка и запетая“ (ЗМГО чл. 98, ал. 2, т. 3), „след думите „X“
  думите „или е“ се заменят със запетая“ (ЗА, ЗППК). Read without their place, main struck out
  every „и“ or „или“ of the unit: **false text**, e.g. ЗТТСТИ чл. 52, ал. 1, т. 4 „чл. 26а, ал. 1
  2, чл. 26в чл. 51б“, ЗНИ чл. 2, т. 2 „без търг конкурс по пазарни по-ниски цени“, ЗВ чл. 56, ал.
  3 „… съдържат:“, and in the curated ЗКИ чл. 103, ал. 14 – 15, ЗООС ДР § 1, т. 39, ЗППЦК чл. 71,
  ал. 2 and ЗПУПС чл. 184, ал. 1. A bare conjunction or preposition that is there several times
  is never struck out everywhere now: the step fails instead (ЗЕС чл. 157, ал. 4 „…, а съюзът
  „и“ се заличава“, which „и“ not said).

The AI step applier (docs/AI-STEPS.md): the 168 pending step dossiers of batch 51041086629 (ЗМДТ
left out) were read: 55 proposals accepted by the gate, 113 declined (an earlier amendment
missing from the text, a КС ruling, an annex, a structure change, numbers that differ); two the
gate accepted were declined on reading (ЗМПВВППРБ чл. 92, ал. 5, т. 9, ЗРТ чл. 126, ал. 1, which
would have dropped a comma).

Read against the text, not only the counts: every curated unit whose text differed from main's
and every automatic unit that lost words (56 units; batches 51112202537 and 51143367499 against
main's export, the final one against 51143367499 for what main's ДВ бр. 115 work changed).
Curated, from this round: КСО чл. 6, ал. 5а, т. 2 read „В чл. 33:“ on main — ДВ бр. 68/2026
(ЗБДОО 2026, idMat 244982), „1. В чл. 6: … б) създава се ал. 5а: „(5а) … 1. от 1 август 2026 г.:
… 2. от 1 януари 2027 г.: …“ / 2. В чл. 33:“, the context item was taken into the new ал. 5а, and
чл. 6, ал. 9 had чл. 33, ал. 9's new text; now ал. 5а, т. 2 is „от 1 януари 2027 г.:“ and чл. 33,
ал. 5, т. 11 and ал. 9 have their texts of бр. 68/2026. The conjunction texts above (ЗКИ, ЗООС,
ЗППЦК, ЗПУПС, ЗДвП чл. 143, ал. 16 „… и за периодичните им технически прегледи“, which main had
lost); new annexes of ЗПФИ (professional clients), ЗКИ (the depositors' bulletin), ЗДАНС and ЗКФН,
from the ДВ text. The automatic units that lost words: ДР points repealed or replaced now that
the step applies (ЗЕДЕУУ ДР § 1, т. 2 – 11 by ДВ бр. 85/2017; ЗОИК ДР § 2, ал. 2 by бр. 81/2025;
ЗТТСТИ ДР § 1 by бр. 54/2025), the steps the AI proposals applied (ЗЛОД, ЗСН, ЗЗ (2001), ЗКИР …), each
as its instruction says.

**Final batch** on main 16d4a167 (scale run 51189951676, `export-2026-12-19-51189951676`, as of
19.12.2026, compared with main's `export-2026-12-19-51041086629`): **340 published**, as main.
**Failed steps of the automatic acts 1292 → 1115** (−177, −13.7 %; not superseded 1130 → 973),
in 39 acts, none worse: ЗПБ 38 → 4, ЗТТСТИ 35 → 15, ЗЕС 35 → 21, ЗПУ 27 → 14, ЗАПСМП 35 → 24,
ЗЕДЕУУ 14 → 5, ЗЛОД 30 → 22, ЗАП 16 → 8, ЗОИК 22 → 15, ЗГР 8 → 2, ЗЧАВ 9 → 4, ЗАДС 12 → 8 …; of
the curated acts 952 → 936. The target of 1100 was not reached. The largest left: КТК 94 (78 on
text not held), ЗБР 55, ЗБСППМН 50, ЗОСИ 45, ЗМДТ 42, ЗМПВВППРБ 41, ЗДТ 30, ЗПСК 26, ЗА (1988) 25,
ЗАПСМП 24. Curated: **190 „Вероятно“ and 106 „За проверка“, as main**. Automatic: „Вероятно“ 368 →
374, „За проверка“ 117 → 113: the verdicts of round 11 lifted (ЗПУ чл. 74, ЗЗП ПЗР § 34, ЗЗР чл.
115 hold; ЗСПЗЗ ПЗР § 3, ал. 3 false), and this round's (below); ЗЕС чл. 251г1, ал. 1 → НК чл.
320, ал. 2 new, „За проверка“ (чл. 251г1 is read now).

AI verdicts (`data/review/ai`), read against ДВ: **3 hold, 1 unsettled**. Hold: ЗВЕРБ чл. 43 →
ЗКПО ДР § 1, т. 36 (repealed by ДВ бр. 26/2025, § 27, т. 50, б. „в“, idMat 233694; the dossier of
run 51168406001, pool automatic); ЗМДВИПОРНСМГПП приложение, раздел II, т. 6 → ЗТРРЮЛНЦ чл. 19,
ал. 6 and ал. 5 (ДВ бр. 82/2024, § 30: „досегашните ал. 5 и 6 стават съответно ал. 6 и 7“; the
annex of 2020 now points at other texts). Unsettled: ЗЕС чл. 251г1, ал. 1 → НК чл. 320, ал. 2, as
чл. 251г, ал. 3 (the repeal by ДВ бр. 84/2023 rests on the Ministry of Justice's note; the
material was not found on dv.parliament.bg). The final batch has no unreviewed finding (dossiers
run 51206854697).

Precision sample (seed 20261251, sample run 51206867594, 40 of the finer pool's 111, 20 of the
384 signals): **40 of 40 and 20 of 20 carry a current „holds“ verdict.**

Left for the next round: the acts whose earliest text is not held (КТК, ЗОСИ, ЗБСППМН, ЗДТ, ЗА
(1988)); annex species lists (ЗБР, ЗЛОД) and annexes no automatic act models (ЗПСК, ЗОИК
приложение № 1, т. 1.1 – 4.12); amendments whose ДВ page is empty (ДВ бр. 11/2005 on ЗМПВВППРБ,
idMat 14797, and on ЗЧРБ, idMat 14778: in the issue PDF only, a cascade of 14 steps in ЗМПВВППРБ ДР §
2); „Алинея 1 става чл. 19а“ (ЗСПЗЗ); „нови ал. 2 и 3“ with no renumbering said (ЗМСМА чл. 52, ЗЗЛЗНП
чл. 13); КС rulings on words; ДВ бр. 48/2006, § 44 on ЗНЗ, whose lines ДВ prints out of order; ЗЗО бр. 107/2002, § 43 (a curated
recipe, left to its lane).

## Engine round 6 (`scale-engine-6`)

Issue #186, the third item: cut the failed amendment steps where a general rule fixes many at
once. Main's export `export-2026-12-19-51702287304` (scale run 51702287304) has 1268 failed steps
not superseded in 326 automatic acts (1458 with the superseded ones) and 644 in 49 curated acts
(936). Grouped by the op's kind and the engine's reason, read from the export's
`consolidation/*.json`: „text not found“ (automatic 356), „unparsed“ (182), „target … does not
exist“ (about 280, mostly a cascade of one miss) and „the words … before the earliest text held
are unknown“ (180: КТК, ЗОСИ, ЗБСППМН, ЗДТ, ЗА (1988), whose earliest text is not held: nothing
to apply them to). Each rule below is general and tested (`pipeline/tests/test_engine_round6.py`),
each read against ДВ; the laws named are where it was found.

- **An amending law's own §§ are not the act's** (ДВ бр. 105/2014, § 34, ЗИД на ЗАДС):
  „Параграф 46 от преходните и заключителните разпоредби на Закона за изменение и допълнение на
  Закона за акцизите и данъчните складове (обн., ДВ, бр. 94 от 2010 г.; …) се отменя.“ was read
  as the act's ПЗР § 46, which does not exist; so were „В § 47, ал. 1 от преходните и
  заключителните разпоредби към Постановление № 188 …“ (ДВ бр. 74/2017, § 98 on ППЗОВСРБ) and its
  kind. The § is that law's or decree's: no step of the act (24 automatic, 4 curated failed
  steps). The consolidated text never carried an amending law's own provisions.
- **Words joined by a slash** (ДВ бр. 6/2023 on ППЗНЗ, бр. 105/2023 on ЗАДС): „след думите „на
  общината“ се поставя наклонена черта и се добавя „района““ is „на общината/района“ (read as
  nothing before).
- **The law's initials with or without „от“** (ДВ бр. 26/2024 on ППЗНЗ, бр. 29/2020 on ППЗОП):
  „думите „чл. 26, т. 1, 2 и 5 от ЗНЗ““ in „по чл. 26, т. 1, 2 и 5 ЗНЗ“, and the other way.
- **„година“ for „г.“** (ДВ бр. 106/2023 on ЗДДФЛ ДР § 1, т. 60 and 61, on ЗКПО): „… от 25 юни
  2014 година относно …“ in „… от 25 юни 2014 г. относно …“, and the other way.
- **The quoted words with their case otherwise**, once in the unit and two words or more (ДВ бр.
  26/2024 on ППЗНЗ: „Закона за управление на средствата на Европейските структурни …“ in „… на
  европейските структурни …“). One word is never enough: mid-sentence, „Комисията“ is a name of its
  own, not „комисията“ (`test_amend`).
- **An annex the act's text never had, replaced or repealed whole** (ДВ бр. 101/2015, § 47 on
  ЗНЗ: „Приложение № 1 към чл. 74ж, ал. 1 се изменя така: …“; бр. 80/2007, §§ 33 – 35 on ЗАП:
  „Приложение № 1 … се отменя.“): ДВ's HTML of the base left the annex to the issue PDF, so the
  text has no unit of it. A new text given whole is the annex from that day (its units marked
  amended, not inserted); a repeal leaves nothing to close and is applied with a warning. Only for
  a whole annex with no unit at all, never the sole unnumbered annex under another name, and
  never in an act whose earliest text is not held; a point of such an annex still fails.
- **An annex renumbered with the units it is attached to** (ДВ бр. 110/2013, § 27 on ППЗЧРБ:
  „Досегашното приложение № 7 към чл. 73, ал. 2 става приложение № 8 към чл. 73, ал. 2.“; бр.
  67/2021, §§ 81 – 101 on ППЗФИ: „… става приложение № 4 към чл. 42, ал. 1, т. 3 и се изменя
  така:“): the article named after „към“ was taken for the unit renumbered („cannot pair 0 old
  with 0 new numbers“). The annex is renumbered, and replaced whole when the instruction says so.

**Measuring without a batch**: `scale.yml` has `job=reprep`: the prepare stage of a scale run
again with the ref's engine on that run's `scale-data` (16 shards, about 10 min), then
`scripts/failed-steps.py --json` over the old and the new pickles (artifact `reprep`). It judges
and certifies nothing, so findings are not affected by it; the final batch decides those.

**Before and after** (reprep run 51824714289 on scale run 51702287304's data; failed steps not
superseded):

| family | automatic (published) | ППЗАДС (held) | curated |
|---|---:|---:|---:|
| an amending law's own §§ | −22 | | −4 |
| words joined by a slash | −9 | −1 | |
| initials, „година“, case otherwise | −18 | −1 | −5 |
| an annex the text never had (and the steps on it since, or superseded by its repeal) | −65 | −130 | −14 |
| an annex renumbered | −5 | −18 | |
| new failures | +2 | +6 | |
| **total** | **1268 → 1152** | **542 → 391** | **644 → 620** |

The two new failures were an act's own § named in a list with no verb of its own („Отменят се:
1. Параграф 6 от допълнителните разпоредби на Закона за уреждане на жилищните въпроси …“, бр. 90/1993 and
бр. 33/1998), fixed after the run (left as before). ППЗАДС stays held back: 391 of 1802 steps (21.7 %),
mostly its forms (приложения), which ДВ prints in the PDF only, and the steps on them. No published
act was near the bar; ППЗНЗ goes from 20 to 3, ЗЗ (2001) from 6 to 1, ЗРА from 14 to 7, ППЗСПД from
33 to 20, ППЗФИ from 13 to 8. A failed step on an annex the text never
had now counts as superseded when a later law repeals the annex, as any step on a unit a later
step repealed whole (docs/AI-STEPS.md).

**Final batch** on this branch (scale run 51826181789, `export-2026-12-19-51826181789`, as of
19.12.2026; compare run 51847818263 against main's `export-2026-12-19-51702287304`): 375 acts
published, held back ППЗАДС (391 of 1802, 21.7 %) and ЗДЛ, as on main. Failed steps counting
superseded: automatic 1458 → 1356, curated 936 → 911 (superseded automatic 190 → 206). **0 new
findings in any act; 22 healed**, all in ППЗНЗ: its citations of ЗНЗ (чл. 29, 50, 51, 52) that
ДВ бр. 26/2024 rewrote („… от ЗНЗ“ quoted, „… ЗНЗ“ in the text) now read the new articles; the
old ones were repealed. Changed: ППЗНИ чл. 66, ал. 5 → чл. 66, ал. 1, т. 8 (absent) „За
проверка“ → „Вероятно“ (a current AI verdict now matches it); ЗВЕРБ чл. 43 → ЗКПО ДР § 1, т. 36
„Вероятно“ → „За проверка“: the target's text of 2024 now applied („Ваучери за храна на хартиен
носител“, ДВ бр. 106/2023) changed the verdict's fingerprint; read again against ДВ (repealed by
бр. 26/2025, § 27, т. 50, б. „в“) it holds, recorded in `data/review/ai/zverb.jsonl` after the
batch: the next export lifts it back. Texts changed with no finding changed: ЗЛОД (31 provisions,
its приложение № 2), ЗРА (11), ППЗФИ, ППЗОВСРБ (6 each), ЗНЗ, ППЗСП, ЗТИП (4 each) and a
provision or three in ППЗЧРБ, ППЗСПД, ЗООС, ЗДДФЛ, ЗКПО, ЗОВСРБ, ЗСПЗЗ, ЗЗ (2001), ППЗДС (1996).

Left: the earliest text not held (КТК, ЗОСИ, ЗБСППМН, ЗДТ, ЗА (1988)); annexes in the PDF only
(ППЗАДС, ППЗДДС's forms, ЗБР and ЗЛОД species lists, ППЗДАНС's classified annexes); КС rulings that
void several provisions in part („… в частта „…“; чл. 168 … в частта „…““, ИК, ЗПП, ЗАРИДСНПНП:
never guessed, `parse/ks.py`); triple-letter lists („ааа)“, ЗПФИ, ЗКФН tables); the long tail of
words ДВ quotes differently from the text it amends.

## AI review round 11 (`ai-review-11`)

Dossiers run 51869340226, pool `unreviewed` of `export-2026-12-19-51852494572`: 65 findings in 6
правилници, all „За проверка“; ППЗОЗЗ чл. 30, ал. 6 (r2) was read before (main, holds). The other 64
were read by Claude against the dossiers' ДВ lines and, where they did not settle it, the
dv.parliament.bg page or issue PDF (the reason names the §; quotes stay within the dossier):
**55 hold, 9 false, none unsettled.** ППЗПП (2019) 44 / 0, ППЗИНЗС 6 / 1, ППЗДС (1996) 3 / 1,
ППЗОЗЗ 1 / 4, ППЗРВСРБ 1 / 2, ППЗНЗ 0 / 1.

- Hold: ППЗПП (2019) чл. 55, ал. 2, т. 4 → ЗОНПИ чл. 6, ал. 1, т. 1 – 38, 41 – 45 ×43 (ДВ бр. 84/2023,
  § 3, т. 7 of the new ЗПК: „Член 6 се отменя.“; its § 66 moved ЗПП to the new ЗПК, the правилник
  was left; range members, they stay „За проверка“) and чл. 37, ал. 5 (ДВ бр. 11/2023 renumbered ал.
  3 to 4); ППЗИНЗС чл. 128, ал. 3 → чл. 122 (ДВ бр. 14/2017, § 69), чл. 38, ал. 1 and 7 → ЗИНЗС чл.
  60, ал. 2 (no алинеи since ДВ бр. 13/2017), чл. 45 → чл. 64, ал. 7 (now чл. 64а, ал. 4), чл. 49, ал.
  4 and чл. 50 → чл. 67, ал. 3 (now ал. 5); ППЗДС (1996) чл. 54а, ал. 4 → чл. 43, ал. 7, т. 5, б. „а“
  (ал. 7 has т. 1 and 2 only, wrong since ДВ бр. 77/2019), чл. 63, ал. 5 and чл. 71, ал. 3 (ДВ бр.
  61/2011's renumbering not followed); ППЗОЗЗ ПЗР § 5 → ЗОЗЗ чл. 31, ал. 3 (spent; ДВ бр. 14/2000,
  § 10, read in the issue PDF); ППЗРВСРБ чл. 51а, ал. 2 → чл. 57а (ДВ бр. 109/2020, §§ 18 – 19: the new
  глава трета „а“ has no чл. 57а; the правилник of ДВ бр. 21/2021 still names it).
- False, for the precision lane: **rebuild missed a step**: ППЗОЗЗ чл. 37, ал. 6 → ал. 4, т. 1, 5, 6,
  7 (the new чл. 37 of ДВ бр. 66/2001, an issue PDF, not applied; the 1996 text is kept). **Another
  act named in the text**: ППЗИНЗС чл. 57, ал. 1 („чл. 446 от Гражданско-процесуалния кодекс“);
  ППЗРВСРБ чл. 40, ал. 1 and 3 („чл. 60д, ал. 1 и по чл. 78 от Закона за отбраната и въоръжените
  сили“). **Point named without its алинея**: ППЗНЗ чл. 45, ал. 7 („чл. 30а, т. 16 ЗНЗ“ is ал. 1, т.
  16). **Renumbering that mended the citation**: ППЗДС (1996) чл. 81, ал. 3 („чл. 63, ал. 5 и 6“ had
  ал. 6 dangling in 2006; since ДВ бр. 61/2011 they are the two rules on a price difference).

Next batch: 12 lift to „Вероятно“, 43 hold as range members, 9 go to the rejected lists. Left:
ППЗТТСТИ ПЗР § 7 → ЗТТСТИ ДЗР § 5 (unsettled since round 10's lane: the zone was renamed ПЗР in 2000,
the issue not read).

Precision sample (seed 20261260, sample run 51871165298 on scale run 51852494572's data, 40 of the
finer pool's 174, 20 of the 463 signals): **39 of 40 and 19 of 20 carry a current „holds“ verdict**
(13 of the 40 from this round), none false; ППЗЧРБ ПЗР § 6 (r2) and ППЗСПД ПЗР § 5, ал. 1 (r4) carry
an „unsettled“ one, not read again.

## as_of move (runbook)

Every export judges on one day, `asOf` (scale.yml `as_of`, `murtvi export --as-of`). It is
moved **once**, around 5.1.2027, and then frozen for the launch on 10.1.2027. A run that names
no day keeps the published export's (`data/export.json` `asOf`, `config.default_as_of`), so
after the move nothing moves it by accident; before 22.12.2026 the default was today.

Below, `D` is the new day (e.g. `2027-01-05`), `OLD` the published one (`jq -r .asOf
data/export.json`), `R=alethialabs-io/koigonapisa`, `B=scale-asof` (a branch from main).

### 1. Curated acts: every amendment up to D in their recipes (D − 2 days; 10 min of Actions)

The curated recipes come from people, helped by the ДВ watcher; the batch does not touch them.

```
gh workflow run watch-dv.yml -R $R -f days=20   # today − OLD + 3 (5.1.2027 − 19.12.2026 = 17)
```

`days` reaches back past `OLD`: the watcher reads every issue of the ДВ issue list since then
that no recipe uses (the RSS alone shows the latest issue). Review the run's summary:

- each **hit** (`**slug**: … idMat=…`): its ingest pull request (`ДВ watcher: …`) adds the
  material to the recipe; a person reads the law against ДВ, adds the steps' `overrides` if
  any, moves the recipe's `complete.through` and evidence to D, and merges. A hit that amends
  nothing (a § that amends another amending law's ПЗР, ЗСч бр. 113/2026 § 35) is noted in the
  recipe's evidence and the pull request closed;
- each **not read** line: a law whose text ДВ has not published yet (the ЗИД на ЗХазарта of
  бр. 115/2026 was listed on 22.12.2026 with an empty page). Run the watcher again the next
  day; never move the day while one is left;
- the open `dv-watch` issue: close it when every hit is in or dismissed.

Check: no open `dv-watch` issue, no open `ДВ watcher:` pull request, and every curated
recipe's `complete.through` ≥ the last issue dated ≤ D.

### 2. The law index through D (D or later; 2–5 min)

```
gh workflow run bulk.yml -R $R --ref main -f ref=main -f job=crawl -f from_run=<last crawl>
```

The last crawl is the `from_run` of the published batch (51014638294 on 22.12.2026; before it
49656831806). The issue list is read again from its newest page until a page of known issues
(the step summary prints „new since the earlier list: N“ and each new issue), then every new
issue's laws and КС decisions. Check in the „Read every law“ log:

- the last new issue is the last one dated ≤ D;
- `'errors': 0`. „ДВ has not published the text yet“ leaves its issue open; run the crawl
  again later with `from_run` = this run, until it reads it. A batch from an index with an
  open issue misses that law;
- the artifacts last 30 days: the batch of the freeze, and any rebuild until the launch,
  must use a crawl younger than that.

### 3. Dry batch on D, not published (2 h 20 min)

```
gh workflow run scale.yml -R $R --ref $B -f ref=$B -f job=batch -f from_run=<crawl> \
  -f as_of=D -f compare=main -f publish=false
gh workflow run scale.yml -R $R --ref $B -f ref=$B -f job=compare -f from_run=<batch> -f compare=main
```

Stages (16 runners each, scale run 50881489132): plan and prefetch 2 min, prepare 6, judge
20, certify plan 60, layer 1 30, Facts 4, layer 3 10, join 2. The census and the recipes are
of D (`bulk census|batch --as-of`): a law the index has from an issue after D is left out.
The export plan's summary prints `as_of D` and the census („in force: N … budget law …“).

### 4. Review (1–3 h of reading)

From the batch's „Per act“ and „Against main“ summaries and the compare run's finding diff:

1. **Census.** Laws in force, built, held back against the published batch. A new law in
   force since OLD gets a recipe automatically; a repeal removes one (read the repealing §:
   a repeal promulgated before D but in force after it still removes the law, a known limit);
   a new budget law is left out by design.
2. **Held back.** Each law whose failed-step share passed 10 %: `job=diagnose -f
   from_run=<batch> -f acts="<slugs>"` lists its failed steps. A new amending law's failed
   steps have no AI proposal yet: `job=step-dossiers -f from_run=<batch>`, proposals
   per docs/AI-STEPS.md, committed to `data/review/applier`, batch again.
3. **Findings.** Every new, healed and changed finding of the finding diff. Expected kinds:
   a target repealed or renumbered by an amendment in force between OLD and D (new); a
   citing unit rewritten (healed or changed). Amendments in force on 1.1.2027 (the budget
   laws of бр. 115/2026 and the tax laws) land only when D ≥ 2027-01-01.
4. **AI verdicts.** A verdict is current only while its fingerprint matches (the citing text
   on the day, the target's versions; docs/REVIEW-AI.md). A finding whose fingerprint the move
   changed is unreviewed again: automatic ones fall back to „За проверка“, and a curated one a
   `false` verdict had moved out of the counts comes back into them. Run `job=dossiers -f
   pool=unreviewed -f from_run=<batch>` on the published export and review them before the
   freeze.

### 5. Publish (2 h 20 min)

The same batch with `-f publish=true` on a branch the coordinator merges (it pushes
`data/export.json` to the ref; never on main directly): release `export-D-<run>`.

### 6. The curated headline, verified again (30 min)

The headline (README's stats table, the home page) counts curated acts only (`index.totals`).
On the published export (extract only `export/index.json`):

```
jq '.asOf, .totals, .totalsAutomatic' export/index.json
```

- `totals.probable` (the „Вероятно“ count), the acts that hold them, the median time broken
  and the count over 10 years against README's table: the median and the over-10-years count
  move with D by themselves (each finding is two weeks older; one may cross 10 years);
- every curated finding new, healed or changed in the finding diff read against ДВ, as in a
  precision round; none is published on the move without it;
- README: the stats table, „Data as of D“, the automatic sentence (laws, Вероятно / За
  проверка), from the published export (commit `README: figures from export-D-<run>`);
- the launch drafts (`docs/launch/`) and any figure quoted outside the repo.

### 7. Freeze

After the publish, D is `data/export.json` `asOf`, and every run that names no day uses it:
`murtvi export`, the shard plan, scale.yml, the watcher's ingest. Until the launch, give no
`as_of` (or give D), and run a rebuild only from a crawl that reaches D. The nightly watcher
keeps reporting issues after D; their amendments wait for the next move.

### Dry run of 22.12.2026 (`scale-asof-dry`)

Crawl 51014638294 (from 49656831806 of 15.12): the issue list read again from page 1 (3
requests) found бр. 113, 114 and 115/2026, which the earlier crawl could not see (it kept its
old list; fixed); 5 materials read, 1 left open (below). Batch on 22.12.2026: scale run
51015419723 (`as_of 2026-12-22`, not published); a preview on 5.1.2027 from the same index:
scale run 51015441214 (judged, certification cancelled: the findings were what we needed).
Both on main e3984e32 (engine round 5) with this branch's fixes, against main's
`export-2026-12-19-50956072191`.

**What the new issues bring.** бр. 113 (16.12): the ЗИД на ЗСч (curated, in its recipe since
18.12). бр. 114 (18.12): КС Решение № 21/2026 on ЗЗ чл. 113а (in the recipe). бр. 115 (22.12):
the three budget laws for 2027, in force 1.1.2027 (left out of the census as budget laws by
design), whose ПЗР amend ЗЗО, ЗЗ, ЗЛПХМ, ЗМИ, ЗХУ (НЗОК budget), КСО (ДОО budget), ЗСУ, ЗКН,
СК and its ЗИД of 2023, ЗРТ, ЗВероизп (state budget); and the ЗИД на ЗХазарта, whose page had
no text on 22.12 (the crawl leaves бр. 115 open, the watcher lists it as not read). No new
law in force, no repeal, no law past 10 % failed steps: the 7 automatic acts the budget laws
amend (ЗХУ, ЗКН, ЗЛПХМ, ЗМИ, ЗРТ, ЗСУ, ЗВероизп) gain 10 steps, all applied; the step
dossiers are the published batch's 221, unchanged.

**On 22.12.2026** (certified): census 340 in force (327 laws, 12 codes, the Constitution),
49 curated, 291 automatic, held back ЗДЛ only (no ДВ HTML base), as on main. Curated: 190
„Вероятно“, 106 „За проверка“, as on main (references 62,522 → 62,530); automatic 371 / 114,
as on main (steps 63,807 → 63,817). **No finding new, healed or changed** (compare run
51037538688: 340 acts, 13 provisions with a new version in the 7 acts above): the budget
laws' steps are in force from 1.1.2027, after the day.

**Preview on 5.1.2027** (uncertified, the same index; what the real move will show before
its own new issues): curated 190 → **203** „Вероятно“, 106 → 105 „За проверка“, deliberate
123 → 117; automatic 371 → 370 / 114 → 116, deliberate 183 → 161 (references to text not yet
in force on 19.12 that is in force on 5.1 are no longer deliberate). 20 new, 7 gone, 1
changed, every one dated 1.1.2027 except the last:

| finding | what | to review |
|---|---|---|
| ППЗДДС чл. 49, ал. 1 (×2); чл. 60, ал. 4, т. 4; чл. 68, ал. 2, т. 1 and ал. 3; чл. 70, ал. 1 and 2; чл. 81, ал. 1, т. 2 → ЗДДС чл. 164, ал. 2; 167, ал. 3; 57, ал. 1; 92, ал. 4 | new, repealed: ЗИД на ЗДДС, ДВ бр. 110/2026, § 5, 21, 56, from 1.1.2027 | real unless the Министерство на финансите amends the ППЗДДС by D: the watcher reports it (amending title) |
| ЗДДС чл. 93, ал. 1 → чл. 92, ал. 4 | new, repealed (same §) | read § 21 against ДВ |
| ЗКПО чл. 260о1, ал. 5 → чл. 5, ал. 8 | new, absent: ЗИД на ЗМДТ, бр. 110/2026, ЗР § 21, rewrites ЗКПО чл. 5 from 1.1.2027 | read |
| ЗПФ ПЗР § 18, т. 1 → чл. 23, ал. 3 | new, repealed: ЗИД на ЗПФ, бр. 112/2026, § 4 | read |
| КСО чл. 123ч, ал. 2, т. 3 → чл. 123р (×4); чл. 339б, ал. 1 → чл. 324, ал. 2, т. 1; чл. 351, ал. 1, т. 2 → чл. 123³; чл. 213в, ал. 1, т. 1 → чл. 251в, ал. 2 (ambiguous) | new | the ДОО budget law of бр. 115 amends КСО from 1.1.2027 and is not yet in its recipe: take the watcher's hit first, then judge |
| ЗЛПХМ чл. 266б, ал. 7 → ЗЗО чл. 45, ал. 1б and 1в | new, dangling („За проверка“) | false: the НЗОК budget law writes both, and ЗЗО's recipe lacks it yet |
| КСО чл. 122а, 192б, 193, 193а, 249; ЗЕВИ чл. 68; ЗПФ чл. 37 | gone (healed on 1.1.2027) | confirm the citing text changed |
| ЗАДС ПЗР § 12, т. 1 → чл. 18 | changed: repealed → misdirected | a new чл. 18 from 1.1.2027 |

Every new curated finding has no AI verdict yet (`unreviewed`); the 7 gone ones held „holds“
verdicts. The rows of КСО and ЗЛПХМ show why step 1 comes first: an amendment in force by D
that a curated recipe lacks makes false findings in every act that cites the new text.

**Fixed for the move** (`scale-asof-dry`, tests `pipeline/tests/test_asof_move.py`):

- `bulk.yml` crawl: a crawl continued from an earlier one kept that crawl's issue list and
  read no issue published since. The list is now read again from its newest page until a
  page of known issues (`bulk issues`, `issues.update`).
- A law's page read before ДВ published its text (бр. 113/2026 on 16.12; бр. 115/2026's ЗИД
  на ЗХазарта on 22.12) was stored and indexed empty, and its issue marked done for good. Now
  such a page (`dv.text_missing`: no article, no §) is fetched again on the next read
  (`dv.fetch_law_text`, `Fetcher.fetch(fresh=True)`); while it is still empty the crawl
  leaves the issue open and the watcher alerts.
- `bulk census|batch --as-of`: the census and the recipes are of the batch's day; an issue
  of the index after it is left out (a crawl newer than the day no longer adds a law
  promulgated, or drops one repealed, after it).
- The watcher read the RSS only, which shows the latest issue: an issue between two runs was
  lost (бр. 113/2026 was off it by 18.12). It now also reads the issue list's last `days`
  days (default 14; `watch-dv.yml -f days=N`), reads up to 40 laws an issue (was 8), and
  alerts on a law not read. A decree that names an act in its title („… съгласно изискванията
  на Закона за счетоводството“, ПМС № 355/2026) is no longer a hit; a title that amends is,
  from any issuer.
- A run that named no day judged on today: the watcher's ingest (`murtvi export`), heavy, a
  batch without `as_of`. The default is now the published export's day
  (`config.default_as_of`), so after the move the day stays frozen.

Not fixed (known limits): a repeal promulgated before D but in force after it removes the law
from the census on D; the bulk artifacts last 30 days (crawl 51014638294 until 21.1.2027).

### Step 1 for бр. 115/2026 (`dv-115`, #197)

The watcher's ingest (run 51049152256) took the five hits but stopped in certify (`§ segment
without a valid zone`): an export of some acts only left ЗЗО чл. 95, ал. 2, т. 6 → „§ 1, т. 12
от Кодекса за застраховането“ without its zone, КЗ not being rebuilt. Fixed
(`exported_secs`: the cited act's §§ from the export already there). The ingest still cannot
certify an export of a few acts: references into acts it does not rebuild are judged only by
certify (5 „neither found nor kept“ in heavy probe 51105639841), so the recipes were edited by
hand and checked with a batch.

Read against ДВ, every step applied, no override: ЗЗО § 17 (ЗБНЗОК 2027; „в изречение първо и
второ“ now gives one op per sentence), ЗЗ § 18, КСО § 5 (ЗБДОО 2027; т. 4 on 31.12.2027), СК
§ 14, т. 1 (ЗДБРБ 2027; т. 2 amends the ЗИД на СК of 2023: no step), ЗКПО § 77 (ЗИД на ЗХазарта,
its text published on 22.12). бр. 112 – 114 amend none of them.

Dry batch on 5.1.2027, scale run 51105658854 (compare 51140188661), against main's
export-2026-12-19-51041086629. The 9 findings the preview blamed on бр. 115:

- ЗЛПХМ чл. 266б, ал. 7 → ЗЗО чл. 45, ал. 1б and 1в: gone (§ 17 creates them).
- КСО чл. 123ч, ал. 2, т. 3 (×4): false, an extractor slip. ДВ бр. 27/2026 writes „по 123р,
  ал. 17, чл. 123с, ал. 8, чл. 170, ал. 9, т. 1 и 3 и чл. 245, ал. 3“; the article read for
  the bare „123р“ was put before every target. Fixed: it holds its own алинея only.
- КСО чл. 351, ал. 1, т. 2 → „чл. 1233“ (ДВ бр. 27/2026, § 170): ДВ's print, most likely чл.
  123и3; stays „За проверка“.
- КСО чл. 339б, ал. 1 → чл. 324, ал. 2, т. 1: real; чл. 324 has points, no алинеи.
- КСО чл. 213в, ал. 1, т. 1 → чл. 251в, ал. 2: real ambiguity; бр. 25/2026 created an ал. 2
  in force 10.3.2026, and § 149 of бр. 27/2026 creates another from 1.1.2027.

None of these comes from бр. 115. бр. 115 brings five new ЗЗО findings (batch 51141767666,
compare 51164310676; both ЗЗО false findings are gone in batch 51165924373, compare 51188434926):

- ЗЗО чл. 45, ал. 2 → „ал. 1, ал. 1а“ and „ал. 1, ал. 1г“ (×2): false, an extractor slip. The
  new text reads „по ал. 1, с изключение на т. 11, 12, 15 и 16 и ал. 1а – 1г“, and ал. 1 was put
  before the алинеи as well as before the points. Fixed: ал. 1а – 1г are the article's.
- ЗЗО чл. 80а, ал. 4 → ЗЗ чл. 82, ал. 1а, 3 and 6 (×3, repealed): real. § 18 of the ЗБНЗОК 2027
  repeals them from 1.1.2027, and ЗЗО чл. 80а is not amended.

The other changes against main are the ones the preview listed (ППЗДДС ×8, ЗДДС чл. 93, ЗКПО
чл. 260о1, ЗПФ ПЗР § 18, ЗАДС ПЗР § 12; healed in КСО, ЗЕВИ, ЗПФ). Also, main's code (not this
branch) moves ЗПУ чл. 74, ЗЗП ПЗР § 34 and ЗЗР чл. 115 from „За проверка“ to „Вероятно“, and
heals ЗСПЗЗ ПЗР § 3, ал. 3.

## Decisions

- **Curation.** `curation: curated | automatic` per act in the registry; the export writes
  `summary.curation: "automatic"` for automatic acts only (absent = curated, so curated files
  do not change).
- **Tier cap.** A finding that involves an automatic act (citing or cited) is „За проверка“
  (the precision samples above: 7, 18, 28 and 35 of 40, never 90 %). Behind
  `AUTOMATIC_PROBABLE`, for a later sample, the finer rule: „Вероятно“ only when no
  amendment step failed for the citing or the cited unit or a parent of either, no fact of
  the finding is partial, and the automatic act's history has no unresolved issue (an issue
  its ДВ history note names that the generator could not match to an amending law); a failed
  step that names no unit counts against every unit of its act. A `holds` verdict of the AI
  review against ДВ lifts such a finding to „Вероятно“ (`export/aireview.py`), unless it is a
  range member (a signal by design) or rests on an AI-applied step; a `false` verdict moves it
  to the act's `rejected` list. Nothing reaches „Потвърдено от юрист“ without a lawyer.
- **Held back.** An automatic act with more than 10 % of its amendment steps not applied, or
  that fails to build, is not published and not judged against (no published act's
  reference is judged against it). It is listed in `index.heldBack` with the reason, with the
  laws not built at all (promulgated before ДВ was in HTML, 2003, or promulgation not found).
  A failed step a later applied step superseded (its unit replaced or repealed whole) does not
  count; a step applied from a gated AI proposal counts as applied (docs/AI-STEPS.md).
- **AI step applier.** A step the engine fails (quoted words not found, an instruction not
  read) may be applied from an AI proposal a deterministic gate accepts. Proposals are written
  by Claude Code from step dossiers and committed to `data/review/applier`, keyed by the
  dossier's content hash; builds read them and call no API. AI-written units are marked
  `consolidation: "ai"` and findings on them stay „За проверка“ (docs/AI-STEPS.md).
- **Annex tables** (21.12.2026). An annex that is a table is units down to the cell: columns
  (`kol-N`), rows (a numbered row is a точка, as ДВ names it; one without a number `red-N`),
  cells (`…/t-5/kol-6`); amendments address a cell („в колона 6 на т. 5“, „в колона 6 на ред
  „…““) and the export and the reader show each cell's versions (Engine round 4). An annex
  ДВ's HTML leaves to the issue's PDF is written out by hand from the PDF and listed with its
  sha256 in `data/dvpdf/annexes.yaml`.
- **Spent amending §§** (coordinator, 20.12.2026). A § of an act's ДР, ПР, ЗР, ПЗР, ПДР or ДЗР
  that only amends another act and is in force has done its work: its references are kept in
  the export but judged by nothing — no finding, no kernel verdict (`kernel.scope: "spent"`),
  counted apart (`coverage.spent`, `totals.spent`; `extracted` = `inScope` + `outside` +
  `wholeAct` + `spent`), like references outside the corpus. Such a § opens on the other act
  and its history note („В Закона за … (обн., ДВ, …) се правят следните изменения: …“, or one
  change „… в чл. 5 думите „…“ се заменят …“), or changes words in points that each name an act
  with its note („Думите „…“ се заменят с „…“: 1. в чл. 9 … от Закона за висшето образование
  (обн., …);“, ЗНЦАН ПЗР § 3). A § that also governs (a deadline, „влиза в сила“, a
  transitional rule), one whose wording does not open so, and one not yet in force stay checked
  (`pipeline/src/murtvi/export/spent.py`, `tests/test_spent.py`).
- **Totals.** `index.totals` counts the curated acts only (the headline); `index.totalsAutomatic`
  the automatic ones. The site labels an automatic act „автоматично“ and says so once on
  /metodologia; home-page figures come from curated acts.
- **Short names.** An automatic act's short name is the form official texts give it: every
  ДВ material of the crawl (laws, КС decisions) is searched for „Закона за … (ЗМИП)“ or
  „наричан по-нататък „ЗСч““. A form counts when two materials give it and its capitals spell
  the title's words in order; otherwise the act keeps its initials (`bulk shorts`).
- **A § cited without its zone** („по § 4“ from an article; the Phase 1 dry run's certify
  stopped on one) is placed, at judge time, in the one zone of the cited act that has it, or
  in the act's only zone; otherwise the reference is left unresolved and never judged.
- **ЗС** is curated on `corpus-zs` and left out of the automatic batch.
- **Census facts** (`data/bulk/census-facts.yaml`, round R1). What the law index cannot
  settle is read in ДВ and kept as data with its evidence, never as a rule on titles: a
  **renamed law** is one act under its title today, each former title kept with the ДВ act
  that renamed it (issue, idMat, provision, words); a **misprinted promulgation** in a
  history note; a **repeal** the index cannot see; a **promulgation** no note prints with
  „обн.“; an **act that is not a law**. A rename the index alone suggests and the facts lack
  is left out as „renamed … (not in the census facts)“: read it in ДВ and add it. The
  former titles go to the generated registry entry (`former`), so a citation by a former
  title resolves to the act.
- **Partial acts.** A law promulgated before 1989 (the oldest ДВ issue dv.parliament.bg
  offers) has no text we may use as promulgated. It is built from its later amendments
  alone (recipe `base.unknown`, from its first amendment we hold; its amendments of
  1989 – 2002 cut from the issue PDFs by `bulk pre2003`, status `partial`) and published with
  `summary.partial: true`: its units no amendment wrote whole have no text, its own
  references are not read, and no reference into it is checked (`semantics.checkable`), so
  no verdict, finding or kernel theorem rests on it. Its failed steps do not hold it back.
  The site says so on the act's page.
- **Starting texts of a responsible authority** (`data/bulk/seeds.yaml`, approved 18.12.2026).
  A law before 1989 whose responsible authority publishes a consolidated text starts from it,
  as the curated ЗЗД, НК and ЗНА do: ЗН and ЗОДОВ from the Министерство на правосъдието
  (mjs.bg), ЗГВ from the Главна дирекция „Гражданска въздухоплавателна администрация“
  (caa.bg). Each entry is a recipe `seed` keyed by census id, pinned by the sha256 of the page
  and of the converted text, with its publisher and URL; the ДВ amendments after its last
  issue are applied on top. Such an act is automatic, not partial: its findings are capped
  as every automatic act's. The ДВ scans of the original issues replace these texts when
  they arrive (docs/research-pre1989.md).
- **Candidate, not decided (19.12.2026): range interior.** A member inside a range whose ends
  are live is „За проверка“ (a signal) today. Option B for later: a deliberate rule
  `range-interior` that lists such members apart and never as findings (schema, web buckets,
  docs). The precision sample marks them `range-interior` meanwhile, so a reader judges only
  whether the member itself is gone.

## How it runs (free GitHub Actions only)

`.github/workflows/scale.yml`, requested by committing `.github/scale-request.json` on
`bulk-ingest` until the workflow is on `main`.

- **Export, sharded by act.** `plan` cuts the list (a правилник stays with its law); one
  runner prefetches every page the shards need at one request every 2.5 s
  (`MURTVI_MIN_INTERVAL=40` keeps 16 shards' misses at the same rate); `prepare` rebuilds a
  shard's acts and pickles them; `judge` judges every act against all and writes the export
  through the same code as `murtvi export` (`prepare_all`, `judge_all`).
- **Certify, sharded by module.** The generated Lean modules fall in three layers by their
  imports: (1) `Acts`, buckets and their local verdict lists, cut by act; (2) `Facts`, one
  runner; (3) findings, timelines, restated verdict lists, cut by module. Build products pass
  between layers as tarballs (Lake's traces make a shard rebuild nothing another built); each
  layer-3 shard audits its theorems' axioms; `join` checks every shard reported and writes
  the proofs through the same code as `murtvi certify --write`. Layer-1 shards keep their own
  build cache (`kl1-<kernel>-<shard>-<sources>`).
- **The export is not in git.** It is a prerelease asset (`export-<asOf>-<run>`; data
  releases stay `data-v*`), named by `data/export.json` (tarball sha256, and per act its
  file's sha256 and finding counts, one line per act). `scripts/export-store.py fetch` is the
  first step of deploy-azure, web, pipeline, release-data and heavy; heavy, the ДВ watcher
  and `scale.yml publish=true` publish a new asset and push `data/export.json`.
