# Regulations: the подзаконови нормативни актове, counted and planned

Research for the regulations scope, 22.12.2026. The question: how many подзаконови нормативни
актове are in force, who issues them, how they reach ДВ, what of the automatic-law pipeline
carries over, and what can be published by 10.1.2027, end of January and end of February?

Comparable projects on the Lean Law Map cover more than laws: Canada federal covers Acts and
regulations (269,084 sections, 186,888 references); the Italian projects cover every state act
since 1861 (245,190 acts) or the 97,951 in force (892,637 references). Our corpus today is
the 341 laws in force (340 published), with two правилници curated (ППЗДДС, ППЗОП): about
280,000 units and 235,000 references in the export of 19.12.2026.

Sources, all official: the issue contents of dv.parliament.bg (`materiali.faces`, every issue
since 2003, the bytes the bulk crawl stored in run 51014638294); the texts of 6,702 ДВ
materials read for this census (bulk run 51027686962, one request every 2.5 s, the project's
User-Agent); dv.parliament.bg's own search (`searchDV.faces`) to check the counts; the
Council of Ministers' legal information system on strategy.bg (ПРИС, `/bg/pris`); ministry
sites (mh.government.bg). Nothing from lex.bg, Ciela, APIS or the Web Archive.

## Summary

- **3,067 подзаконови нормативни актове are in force by this census**: 2,562 наредби, 185
  инструкции, 109 тарифи, 58 правилници за прилагане, 50 other правилници, 103 правила,
  методики and lists. Next to them stand **374 устройствени правилници** (the organisation of a
  ministry or agency) and **922 decrees of the Council of Ministers** that adopt no named act
  and are not budget transfers. Some of those are normative („за определяне на условията и
  реда …“), many are individual (opening a school, creating a council). In all, **4,363 acts.**
- **Who issues them:** 252 issuers. The Council of Ministers has 868 (with its устройствени
  правилници; bare decrees aside). The ministries have about 2,000 (without them); the largest are МОН (430, among them the state requirements for
  each profession), МЗ (237) and the agriculture ministry under its four names (367). Other
  bodies have about 340: КФН 88, БНБ 50, ВСС 33, КРС 25, КЕВР 18 and others.
- **2,720 were promulgated since 2003** (ДВ HTML). **347 are older** and seen only because an
  amendment or a repeal since 2003 names them. That is a lower bound: an act of 1990–2002 that
  nothing has touched since is invisible to the census, as for laws.
- **Wave 1, the правилници за прилагане of our laws: 43**, 34 with a ДВ HTML base and 9
  older. They are in `data/bulk/regs-wave1.jsonl`, with their bases, adopting decrees and 278
  amending materials.
- **About 70 % of the law pipeline carries over:** the ДВ client, the raw store, the engine's
  amendment reader, the sharded export and certification, the registry's `kind: pravilnik` with
  `basis`, the cap and the precision samples. New work: the regs index (amendments printed in
  other decrees' ПЗР), the omnibus decrees, cutting decrees out of the pre-2003 PDFs, ВАС
  annulments, and references into наредби.
- **Plan:** wave 1 (43 ППЗ) published by **10.1.2027**, except the 9 pre-2003 ones. Wave 2
  (about 250 наредби tied to the delegations our laws cite most) by **31.1.2027**. Wave 3
  (the rest with an HTML base, about 1,000 of 2,500 by **28.2.2027**) continues into March.
  Effort: about 5, 10 and 30 lane-days, plus 5 for scale.

## 1. The census

### How it was made

1. **Titles.** The issue contents list every material of the official section with its issuer
   and title: 35,661 materials in 2,597 issues since бр. 1/2003. `murtvi.bulk.regs.classify`
   keeps the 17,869 of the Council of Ministers, the ministries and other bodies. Each one is
   classified as:
   - a base: „Постановление № 306 от 9 ноември 2020 г. за приемане на Правилник за …“,
     „Наредба № 5 от 12 май 2005 г. за …“ (4,594);
   - an amendment: „… за изменение и допълнение на Наредба № 5 от 2005 г. …“, „… на Правилника
     за …, приет с Постановление № 73 на Министерския съвет от 2016 г.“ (8,268);
   - a repeal (235);
   - an omnibus decree: „за приемане / изменение на нормативни актове“ (576);
   - another decree (911);
   - a budget or money decree (3,285, not normative).

   An act is keyed by its adopting decree (`pms`), its number and year (`num`), or its subject
   (`subj`). An amendment names its act the same way.
2. **Texts.** Each base, repeal, omnibus and other decree was read, as were the amendments of
   the правилници за прилагане: 6,702 materials in 4 h 40 min, with no errors. From each the
   census took three things:
   - the acts it adopts („Приема Правилник за …“; ППЗОП is adopted by ПМС № 73/2016 „за
     приемане на нормативни актове“);
   - every act it repeals, with its ДВ note („Отменя се Наредба № 3 от 2004 г. … (обн., ДВ,
     бр. 18 от 2004 г. …)“);
   - its legal basis („Тази наредба се издава на основание чл. 45, ал. 3 от Закона за
     здравното осигуряване“).
3. **In force.** An act is in force when no repeal names it, by title (233) or in a text
   (1,384), and no later act of the same issuer, kind and subject replaced it (191).

**The texts matter.** By title alone, 5,283 acts look in force. Reading the texts takes off
about 920: most repeals are a § of the act that replaces the old one, not a material of their
own.

### Counts

In force as of ДВ бр. 112/15.12.2026. „Before 2003“ means seen through a later amendment.
„Repealed“ and „replaced“ count every act the census saw.

| Kind | Issuer | In force, base 2003+ | In force, before 2003 | In force | Repealed | Replaced |
|---|---|---:|---:|---:|---:|---:|
| правилник за прилагане | Council of Ministers | 32 | 20 | 52 | 23 | 1 |
| правилник за прилагане | ministries | 5 | 1 | 6 | 3 | 0 |
| наредба | Council of Ministers | 442 | 54 | 496 | 237 | 22 |
| наредба | ministries | 1,640 | 196 | 1,836 | 754 | 103 |
| наредба | other bodies | 208 | 22 | 230 | 55 | 10 |
| тарифа | Council of Ministers | 94 | 15 | 109 | 52 | 5 |
| инструкция | ministries | 125 | 19 | 144 | 90 | 11 |
| инструкция | other bodies | 38 | 3 | 41 | 21 | 11 |
| правилник (other) | all | 38 | 12 | 50 | 35 | 1 |
| правила, методики, lists | all | 98 | 5 | 103 | 14 | 19 |
| **normative, core** | | **2,720** | **347** | **3,067** | | |
| устройствен правилник | all | 297 | 77 | 374 | 245 | 8 |
| other decree of the Council of Ministers | | 739 | 183 | 922 | 88 | 0 |
| **all** | | | | **4,363** | | |

**Checks against other official counts:**

- **ДВ search.** dv.parliament.bg's search finds 9,086 „Постановления на МС“ since 2003; the
  contents give 9,080. Its „Вид“ filter for Правилници, Наредби and Инструкции returns 0 in
  every section: ДВ does not tag those kinds, so the contents are the only list. By name, the
  search finds 7,178 materials of ministries and other bodies with „Наредба“ in the title; the
  contents have 7,059 materials whose title begins so.
- **ПРИС** (strategy.bg) lists 16,942 decrees of the Council of Ministers since 1990. A search of
  the decrees' subject finds 126 „за приемане на правилник за прилагане“ and 116 „за приемане
  на тарифа“ since 1990.
- **Ministries.** Their sites publish feeds, not registers of the acts in force. МЗ's
  „Наредби“ page lists amendments and new acts by date, with an archive. No ministry list can
  replace ДВ for the count.

### Size

The base texts of the core acts in force since 2003 run to about 1.23 million ДВ lines. The
наредби alone have 1.08 million (median 199 lines a наредба, 90th percentile 1,110). A line is
roughly a unit (an article, alinea or point), so the core is about four times the 280,000 units
of the 341 laws. 1,495 of the 3,067 were amended since 2003, by 4,782 amending materials.

## 2. How they reach ДВ

**Council of Ministers** (Конституция чл. 114). Its наредби, правилници, тарифи and
instructions are adopted by a decree. One ДВ material holds the decree (often with its own
ПЗР) and the act after it. ППЗОП is one: ПМС № 73/2016 adopts the Правилник and a Тарифа, and
its § 1 repeals the ППЗОП of 2006. The decree's ПЗР often amends other acts. 2 of ППЗОП's 6
amendments came that way: ПМС № 251/2017 and № 30/2019 each adopt a Наредба and amend the
Правилник in their ЗР. 576 omnibus decrees amend or repeal several acts at once. Amendments
carry ДВ's history note in their heading, as for laws: „(обн., ДВ, бр. 28 от 2016 г.; изм. и
доп., бр. 91 от 2017 г. …)“. Section „Министерски съвет“.

**Ministers and other bodies** (Конституция чл. 115). Section „Министерства и други ведомства“.
Each act is a material of its own: the issuer's name, then „НАРЕДБА № 26 от 17 декември 2002
г. за …“. Numbering restarts each year and some numbers carry codes (№ Н-3, № 8121з-344, № І-3).
Some acts are issued jointly by two or three ministries (13 by МТСП and МЗ). Ministries have been
renamed many times: the agriculture ministry has had four names since 2003. An amendment names
its act by number and year („Наредба № 4 от 2009 г.“), which is unique only together with its
subject.

**HTML or scans.** Every material since бр. 1/2003 is HTML, amendments included. Before 2003
only the PDF of the whole issue exists. For 1990–1993 that is a scan without a text layer, as
for laws (docs/SCALE.md, phase 3). So:

- the 2,720 acts with a base since 2003 can be rebuilt from HTML alone;
- the 347 older acts need their base and their pre-2003 amendments cut from issue PDFs;
- for an act of 1990–1993 that means a scan, which OCR read for laws but could not cut
  reliably.

**ВАС.** The Supreme Administrative Court annuls наредби, in whole or in part. Its final
decisions are promulgated in ДВ (479 ВАС materials since 2003). For regulations they play the
role the Constitutional Court's decisions play for laws.

## 3. What the pipeline already supports

| Piece | Laws | Regulations |
|---|---|---|
| ДВ client, raw store, polite rate, contents crawl | yes | **as is** (this census used it) |
| Act kinds in the registry | `zakon`, `kodeks` | `kind: pravilnik` with `basis` exists (ППЗДДС, ППЗОП); add `naredba`, `tarifa`, `instruktsiya` |
| Census | `bulk.census` from the law index | **new, done:** `bulk.regs` (this branch) |
| Recipe generator | `bulk.recipes` from history notes and „В Закона за … (обн. …)“ mentions | **adapt:** the mention reader knows only „Закона/Кодекса“; it must read „В Правилника за …“, „В Наредба № 5 от 2005 г. …“ and „… приет с Постановление № …“ in every decree and ministry material (full regs index) |
| Base from a material | the material is the law | **adapt:** cut the act from its decree (ППЗОП's curated recipe already takes „the base by its title“) |
| Engine (amendment steps) | yes | **as is:** decrees and ministries amend in the same wording („§ 1. В чл. 5, ал. 2 думите … се заменят …“); omnibus decrees need §§ routed to the act they open on, as the law pipeline does for a ЗИД's ПЗР |
| Pre-2003 PDFs | УКАЗ blocks of the Народно събрание | **new:** blocks open on „ПОСТАНОВЛЕНИЕ №“ / „НАРЕДБА №“ and end on the signatures |
| Constitutional Court | operative lines of КС decisions | **new:** operative lines of ВАС decisions („Отменя чл. 5 от Наредба …“) |
| References out of a regulation | resolver | **as is:** „чл. 5 от закона“ resolves to its basis; a правилник's own missing article falls back to its law (commits a2c1fc55, 6adfd33e) |
| References into a regulation | — | **new:** our laws cite наредби almost only by delegation, „наредбата по чл. 13, ал. 1“ (2,441 such mentions of 763 distinct articles in 181 laws), and by number in only 35 places; those must resolve to the act whose legal basis is that article |
| Short names | `bulk shorts` | **adapt:** ППЗ + the law's short; numbered наредби by issuer, number and year |
| Export, sharded certify, cap, precision samples, AI applier | yes | **as is**, sized for about 10× the acts (below) |

**Estimate: about 70 % carries over unchanged.** The new code is the full regs index, decree
and PDF cutting, ВАС, and references into наредби. The rest is configuration and scale.

## 4. Phased plan

Effort reference (docs/SCALE.md and the PRs of 15–22.12.2026):

- Once the generator and sharded export existed, the first 165 automatic laws took **one
  lane-day** (15.12).
- The remaining 175, through 340 published on 22.12, took **about 25 lane PRs over 7 days**:
  pre-2003 cuts, held-back rounds, census rounds, engine rounds 2–5 and precision rounds 2–11.
  That is about **20–25 lane-days**, roughly 0.13 lane-days per hard law.

The waves below price the same split: a cheap first batch, then a long tail.

### Wave 0b: the full regs index (23.12–29.12, 2 lane-days)

- Read the remaining 8,268 amending and 576 omnibus materials: about 6 h on Actions, two `bulk.yml
  job=regs` runs with `regs_run`. Read every history note and every „В <act> (обн. …)“
  mention, generalising `scan.mentions` to the names of подзаконови актове.
- Add census facts for regs: renamed ministries as one issuer, and joint acts.
- Read the operative lines of the 479 ВАС materials.
- Output: the recipes' amendment lists, and the in-force count with notes („отм.“) that confirm
  or correct the text repeals.

### Wave 1: правилници за прилагане of our laws (28.12–8.1, about 5 lane-days)

- **43 acts** (`data/bulk/regs-wave1.jsonl`): 34 with an HTML base, 9 promulgated before
  2003 (ППЗВВ, ППЗЗКИ, ППЗЛОД, ППЗОЗЗ, ППЗП, ППЗСП, ППЗСПД, ППЗСПЗЗ, ППЗТТСТИ). ППЗДДС and
  ППЗОП stay curated.
- Work:
  - the recipe generator for regs;
  - the decree cut;
  - registry entries `kind: pravilnik, basis: <law>`;
  - short names;
  - a batch;
  - a precision sample (40 findings).
- The 9 pre-2003 ones need the ПОСТАНОВЛЕНИЕ cutter: 2 more lane-days, with about half of them
  coming through, as for laws.
- **By 10.1.2027: about 30 published**, automatic and capped („За проверка“); the rest held
  back over the 10 % bar or pre-2003.

### Wave 2: the наредби our laws cite most (11.1–31.1, about 10 lane-days)

- Our laws delegate by „наредбата по чл. N“ 2,441 times, to 763 distinct articles. 122
  articles are cited 5 times or more.
- The legal basis read from the texts ties **254 acts in force** to a delegation our laws cite
  (134 cited 3+ times, 90 cited 5+ times). Examples:
  - ЗУО чл. 13, ал. 1, cited 60 times: the five Council of Ministers наредби on packaging,
    tyres, batteries, oils and electrical equipment;
  - ЗВ чл. 135, ал. 1, 55 times;
  - ЗТИП чл. 7, 43 times: 12 наредби for the essential requirements;
  - ЗППМ чл. 29, ал. 6, 33 times.
- For the other 585 delegations, the legal basis was not read (775 acts state it in a form the
  reader does not catch yet) or the act predates 2003.
- Work:
  - widen the basis reader;
  - a resolver rule from „наредбата по чл. N [от закона]“ to the act;
  - numbered names and joint issuers;
  - annex forms and tables (наредби are annex-heavy, and some forms exist in ДВ only in the
    PDF);
  - two precision rounds.
- **By 31.1.2027: about 200–250 published.**

### Wave 3: the rest (1.2–March, about 30 lane-days plus 5 for scale)

- **About 2,500 more** with an HTML base, then the 347 pre-2003 ones. Then the устройствени
  правилници and the 922 bare decrees, after a decision on whether to include them (below).
- Scale work:
  - about 10× the acts and 4× the units;
  - export judging (11 min for 230 acts) and Lean certification (4,762 modules for 199 acts)
    grow with them: more shards, layer-1 caches by act group;
  - the web's bounded loading (`web-scale`) becomes required.
- **By 28.2.2027: about 1,000 more published** (Council of Ministers наредби and тарифи, and the
  ministries with clean bases first). Wave 3 finishes in March.

### Dates

| Date | Published regulations (cumulative) | What |
|---|---:|---|
| 10.1.2027 | about 30 (+2 curated) | wave 1, HTML bases |
| 31.1.2027 | about 250 | wave 1 pre-2003 tail, wave 2 |
| 28.2.2027 | about 1,250 | wave 3, first half |
| March 2027 | about 3,000 | wave 3, rest; pre-2003; decision on устройствени правилници and decrees |

## 5. Risks

1. **What is in force.**
   - Repeals written in an act that is not about the same thing are caught only when the
     reader finds them.
   - A правилник or наредба often lapses with the law it applied, with no ДВ line saying so.
     Wave 1 drops ППЗ older than their law, such as the ППЗМВР of 1998 and the ППЗГ and ППЗК of
     the 1990s: 15 of the 58 ППЗ the census counts as in force are such leftovers or belong to no law of the census.
   - The full regs index (wave 0b) reads the history notes. A sample read against ДВ, as for
     laws, should come before any count is published.
2. **Amendments outside the act's own amending decrees** (other decrees' ПЗР, omnibus decrees,
   laws that amend a decree). Title linking misses them: 2 of ППЗОП's 6. Wave 0b exists for
   this.
3. **Before 2003.** 347 core acts and 9 of wave 1 need PDF cuts. Laws got through only about
   half; 1990–1993 issues are scans.
4. **Identity.**
   - Numbered наредби repeat across issuers.
   - Ministries were renamed (one act appears under four issuer names).
   - Some acts are joint.
   - Codes in numbers (Н-3, 8121з-344).
   - A wrong key merges two acts or splits one. Census facts, kept as data with evidence, as
     for laws.
5. **Annexes.** Forms, templates and technical tables are a large share of наредби. Some exist
   in ДВ only as the issue PDF; the hand-written annexes of `data/dvpdf/annexes.yaml` do not
   scale to thousands.
6. **Scale.** About 3,000 acts and 1.2 million lines. The 16-shard free-runner pipeline took 1 h
   for 230 laws. Ten times more needs more shards, longer runs, or the Azure worker within
   budget.
7. **Precision.** Automatic findings stay „За проверка“ (the cap). Wave 2's delegation resolver
   is new and will have its own false findings („наредбата по чл. 7“ when one article
   delegates twelve наредби: those are `ambiguous`, not misdirected).
8. **Court annulments.** A ВАС decision that annuls a provision is like a КС decision, but there
   are more of them and they are less regular in form. Until they are read, an annulled
   provision looks alive.
9. **The search cannot help.** ДВ's „Вид“ filter does not tag наредби, правилници or
   инструкции. The issue contents are the only full list, so a change in their HTML breaks the
   census.

## 6. Recommendation

- **Start wave 0b and wave 1 now, in parallel with the core.** They are cheap (about 7
  lane-days) and touch no law. The ППЗ are where findings come from: a правилник cites its law
  article by article, and ППЗДДС alone has 21 findings in 2,067 units.
- **Put the effort of wave 2 into the delegation resolver.** It also turns about 2,400
  references of our laws, now left outside, into references to acts in the corpus.
- **Keep wave 3's scope narrow until a decision:**
  - the устройствени правилници (374) organise one body each and are rarely cited;
  - most of the 922 decrees that adopt no named act are individual.
  - Suggestion: the core 3,067 first; those two groups only if the Lean Law Map comparison needs
    the count.
- **Promise only what the waves price:** by 10.1.2027 about 30 правилници; by end of January
  about 250 regulations; by end of February about 1,250.

## Reproduce

```sh
# on Actions (the crawl's stored contents; reads the texts at 2.5 s a request)
gh workflow run bulk.yml --ref regs-census -f ref=regs-census -f job=regs -f from_run=51014638294
# from its artifact bulk-regs (contents.jsonl, reads.jsonl):
cd pipeline
uv run python -m murtvi.bulk regs-census --contents contents.jsonl --reads reads.jsonl --out census.jsonl
uv run python -m murtvi.bulk regs-wave1 --contents contents.jsonl --reads reads.jsonl
```

## Waves 0b and 1: results (23.12.2026)

**Wave 0b, the regs index.** Two `bulk.yml job=regs-index` runs (51089108304, 51161885841)
read all 18,592 materials of the census with no errors: every amending, omnibus, budget and
other decree, the corrections and the 437 ВАС rulings. Each is read for the подзаконови
актове it names with a history note (`regs.reg_mentions`: a § that opens on the act or a unit
of it, a heading, a repeal) and, for a ВАС ruling, its annulling sentences. `bulk regs-index`
then gives each wave-1 правилник its full list:

- 452 amending materials, against 278 by title alone: other decrees' ПЗР, corrections, ВАС
  rulings;
- it reproduces the curated recipes: ППЗДДС's 30 materials exactly, and ППЗОП's 6, plus бр.
  25/2023, which the curated recipe leaves out because it changes no unit;
- an issue of a history note that no material explains holds the act back (ППЗДАНС бр.
  17/2009, ППЗДФИ бр. 60/2014, ППЗОВСРБ бр. 48/2014: ДВ has no material of those issues that
  names them).

**Wave 1.** `bulk batch --regs` adds each правилник as `kind: pravilnik`, `basis` its law,
`curation: automatic` (slug `pp` + the law's slug). Of the 43:

| | |
|---|---:|
| published, automatic, capped „За проверка“ | 16 |
| held back, more than 10 % of the steps not applied (or a § outside any zone) | 6 |
| held back after review against ДВ (`data/bulk/regs-holds.yaml`) | 7 |
| held back, a history-note issue unexplained | 3 |
| promulgated before 2003 (base only in the issue PDF) | 9 |
| curated (ППЗДДС, ППЗОП) | 2 |

**Precision sample** (batch 51208514370, seed 20261215, `acts=kind:pravilnik`): 31 of 40
„Вероятно“ under the finer rule and 27 of 40 of the rest confirmed against ДВ. The false ones
sat in 6 acts (ППЗФИ 8 of 8, ППЗРР 5 of 6, ППЗФВС 3 of 3, ППЗМСИП 3 of 7, ППЗНИ 2 of 7,
ППЗЕКПСОИТДУ 1 of 1), held back, as is ППЗЧРБ (neither of its 2 findings confirmed); without
them 50 of 50 hold. 43 confirmed findings carry an AI verdict (`holds`) in `data/review/ai`,
which lifts them to „Вероятно“; none is „Потвърдено от юрист“.

**Published** in export-2026-12-19-51279880278: 16 правилници with 115 findings (36
„Вероятно“ by verdict, 79 „За проверка“). Against main (export-2026-12-19-51189951676) the
curated headline is unchanged (proven 0, probable 190, signal 106, 49 acts, 62,542
references); only inScope +5, outside −4 and wholeAct −1 move, from curated laws' references
into the new acts, and no act's findings change.

**Not done.** The 9 pre-2003 правилници need the decree cutter for issue PDFs (their PDFs
need the issue list's postback, some are scans). Their amendments since 2003 are in the
index.

## Wave 1b: the held-back правилници (24.12.2026)

Wave 1 held back 25 of the 43. Wave 1b goes after them under the same gates: the 10 % bar on
failed steps, a precision sample of the new acts, a review of their findings against ДВ (AI
verdicts lift to „Вероятно“ only), the curated headline unchanged, anything doubtful held.

**Over the bar (6).** General parse and engine causes, each with a test
(`pipeline/tests/test_regs_1b.py`):

- the comma after another act's history note hid what followed it: „В Правилника … (ДВ, бр. 72
  от 2018 г.), навсякъде думите „А“, „Б“ и „В“ се заменят съответно …“ kept „навсякъде“ for the
  first pair only (ДВ бр. 9/2024 § 67 on ППЗДП, бр. 47/2022 § 3 on ППЗЕИ); „…), в чл. 26 се
  правят …“ lost its article and „…), глава четвърта „…“ се отменя“ its chapter (бр. 64/2024 §
  43 and бр. 89/2016 § 38 on ППЗЗДет);
- „Приложения № 1 и 2 се отменят“; „се слага точка и текстът до края се заличава“ (ППЗТМТМ);
  „Основният текст става ал. 1“, „сегашната ал. 4 става ал. 5“ (ППЗЗДет);
- a heading replaced with its designator on a line of its own („Раздел I“ / its title: ДВ бр.
  74/2024 § 6 on ППЗЗДН);
- a правилник's forms now include the near-identical names its amending decrees give it:
  ПМС № 112/2012 amends the „Правилника за прилагане на Закона за защита от домашно насилие“,
  so none of its 15 steps reached the ППЗЗДН (it is „… от домашното насилие“); an omnibus
  title's other правилник never counts.

Step proposals of the gated AI applier (docs/AI-STEPS.md), written in this session from the step
dossiers and accepted by gate v1 in the dry run: 30 (ППЗТМТМ, ППЗЗДет, ППЗЧРБ, ППЗДАНС, ППЗФИ,
ППЗОВСРБ, ППЗНИ); 4 declined. Two more engine causes the review found: a chapter replaced with
articles named that it never had („Глава трета „…“ с чл. 11 – 26 се изменя така“, ДВ бр.
74/2024 § 14 on ППЗЗДН) and an алинея replaced by a lead-in alone, ending on a colon, whose
points stay (ДВ бр. 80/2025 § 14 on ППЗНИ чл. 28).

**History notes (3).** Read against ДВ (data/bulk/regs-note-errors.yaml, with the evidence):

- ППЗДАНС бр. 17/2009 is a misprint for бр. 7/2009 in one note: ПМС № 181/2009 (бр. 59/2009)
  writes „изм. и доп., бр. 17 от 2009 г.“; the act's next amendment (ПМС № 308/2009, бр.
  101/2009) reads „бр. 7 от 2009 г.“ and the 20 notes after it „бр. 7 и 101 от 2009 г.“;
- ППЗОВСРБ бр. 48/2014 is бр. 48/2013, out of order in one note: ПМС № 66/2016 (бр. 27/2016)
  lists „бр. 48, 37 и 77 от 2014 г.“, every other note „бр. 48 от 2013 г., бр. 37 и 77 от
  2014 г.“ (ПМС № 121/2013 is in бр. 48/2013);
- ППЗДФИ бр. 60/2014 is not an error of the note but of the decree's number: ПМС № 207/2014
  (бр. 60/2014, § 4) amends the ППЗДФИ „приет с Постановление № 198 … от 2006 г.“ (it is № 197),
  with the act's own promulgation in its note (бр. 65/2006). The regs index now takes such a
  name as the act's; бр. 60/2014 is explained by that material.

**Review holds (7).** Lifted for a batch so that every finding of theirs could be read against
ДВ. One more general cause is fixed: a точка or буква a правилник's own алинея never had is
its law's when the law has it that day („вписани в регистъра по чл. 19, ал. 1, т. 3 и 4“,
ППЗФИ чл. 19а: ЗФИ's register, not the правилник's чл. 19).

All 69 findings of the 14 правилници new in release export-2026-12-19-51494365675 were read
against ДВ (data/review/ai): **23 hold, 39 false, 7 unsettled**. The false ones leave the counts:

- the resolver read an annex's or a form's own points as the law's (ППЗРР приложение № 4,
  ППЗМСИП приложения № 2 и 3), the points of an EU text named right after them as the law's
  (ППЗДП чл. 27), a law's name a few words on as of an earlier citation (ППЗФВС чл. 25), and an
  article of the Устройствен правилник на Министерския съвет as ЗРР's (ППЗРР чл. 30);
- ДВ leaves out a level the reader cannot supply („по ал. 13, т. 6 – 11 от ЗРР“, ППЗРР чл. 27;
  ЗФИ чл. 8, ал. 1 without „т. 1“; ЗОВСРБ чл. 50 without its алинея);
- the rebuild missed steps (ППЗЗДН глава трета, ППЗНИ чл. 28 and чл. 66, ППЗТМТМ чл. 5) or the
  partial ВАС annulment of ППЗМСИП чл. 64, ал. 3; the first two are fixed above;
- a range member („чл. 71е – 71л“, „ал. 2 – 6“) and ЗДФИ's ПЗР, which the rebuild of ЗДФИ lacks.

Wave 1's reading of ППЗФИ is corrected: ЗФИ never had чл. 33б and 33в (the contracts are in чл.
35б, ал. 3 and чл. 35в, ал. 5, ДВ бр. 98/2018), so its чл. 62 cites wrong numbers; 12 of its 14
findings hold. The unsettled ones cite, in a spent transitional rule, a unit repealed later
(ППЗЧРБ § 6, ППЗМСИП § 6, ППЗНИ § 7, ППЗЗДН ЗР § 2, ППЗФИ § 4): literally true, they stay „За
проверка“. With every finding read, none of the seven is held now (data/bulk/regs-holds.yaml
keeps wave 1's reasons).

**Before 2003 (9): not done in wave 1b.** The issue PDFs of 1994–2002 have a text layer
(scale run 51488528381 read бр. 75/1999 and бр. 115/2002 with the law cutter's `show`: 15,540
and 21,164 lines, Cyrillic share 1.00 and 0.98). A decree reads there as „ПОСТАНОВЛЕНИЕ № 168 /
ОТ … 1999 Г. / за приемане на Правилник за прилагане / на Закона за ветераните от войните /
МИНИСТЕРСКИЯТ СЪВЕТ / П О С Т А Н О В И: / Член единствен. Приема …“, the Prime Minister's
and the secretary's signatures, then the правилник itself to the next material. The law
cutter finds no block in such an issue (it opens on a УКАЗ), so a decree cutter is new work: the
base after the adopting decree's signatures, each pre-2003 amending decree between its heading
and its signatures, and the batch's PDF path for `kind: pravilnik`. ППЗСПЗЗ (бр. 34/1991) is a
scan and stays out (no OCR guessing).

**Results.** Release **export-2026-12-19-51541196143** (scale run 51541196143, data/export.json
on this branch). Of wave 1's 25 held-back правилници (6 over the bar, 7 after review, 3 history notes, 9
before 2003):

| | |
|---|---:|
| published now (automatic, capped „За проверка“, AI verdicts lift to „Вероятно“) | 15 |
| still held: ППЗАДС (555 of 1,802 steps failed, mostly its forms; a unit under a § outside any zone) | 1 |
| still held: promulgated before 2003 (decree cutter not written) | 9 |

The 15: ППЗДП, ППЗЕИ, ППЗЗДет, ППЗЗДН, ППЗТМТМ (were over the bar); ППЗФИ, ППЗРР, ППЗФВС,
ППЗМСИП, ППЗЕКПСОИТДУ, ППЗНИ, ППЗЧРБ (were review holds); ППЗДАНС, ППЗДФИ, ППЗОВСРБ (were
history-note holds); with wave 1's 16, **31 правилници за прилагане** are published. Each is under the 10 % bar (largest share: ППЗЗДет 25 of 284 before
superseded steps; 34 AI steps applied). They publish **30 findings**: 20 „Вероятно“ by AI
verdict, 3 that hold but stay „За проверка“ (a range member or an AI-written unit), 7 unsettled
(spent transitional rules); 28 false findings are out of the counts, the rest of wave 1b's 39
false ones are gone with the rebuild fixes.

**Against main** (export-2026-12-19-51279880278): the curated headline is unchanged (proven 0,
probable 190, signal 106, 49 acts, 62,542 references; inScope, outside and wholeAct too; failed
steps 936 → 935, a curated law's heading now applied). No existing act's findings change.
Automatic: 307 → 322 acts, probable 410 → 430, signal 192 → 202, references 92,437 → 98,974.

**Precision sample** (scale run 51562592038, seed 20261224, the 15 new правилници, pool finer
plus all others): **11 of 11** finer and **19 of 19** others are what the finding says, read
against the ДВ lines; 7 of the 30 cite, in a spent transitional rule, a unit repealed later
(literally true, left „За проверка“).

## Wave 1c: the правилници before 2003 (24.12.2026)

Wave 1b left 10 правилници held: 9 promulgated before 2003, whose base is only in the issue
PDF, and ППЗАДС. Wave 1c writes the decree cutter and brings in those that pass the same gates
as waves 1 and 1b: under 10 % failed steps, every finding read against ДВ before release (AI
verdicts lift to „Вероятно“ only, never „Потвърдено от юрист“), the curated headline
unchanged, anything doubtful held.

**The decree cutter** (`pipeline/src/murtvi/bulk/decrees.py`, `bulk regs-pre2003`, scale job
`regs-pre2003`; texts in `data/dvpdf/regs`, manifest `data/bulk/regs-pre2003.json`). A decree
is cut from its heading („ПОСТАНОВЛЕНИЕ № 168“ / „ОТ 16 АВГУСТ 1999 Г.“ / its title) to the
next material of the issue (the next decree, решение, наредба with its title, a ministry's
section, „МИНИСТЕРСТВА И ДРУГИ ВЕДОМСТВА“); an adopting decree runs on past its signatures
over the act it adopts, so the base reads as ДВ's HTML prints a правилник since 2003. Its
lines are set as the HTML sets them („МИНИСТЕРСКИЯТ СЪВЕТ“ / „ПОСТАНОВИ:“, each signature on
a line of its own, a § cited at a line break joined to its sentence, the closing ornament
dropped). A form's „Р Е Ш Е Н И Е № ……“ ends nothing. An amending issue of the history
notes before 2003 is read for the decrees whose title, or one of whose §§, amends the act
(„§ 6. В Правилника за прилагане на Закона за ветераните от войните, приет … се правят
следните изменения:“, ДВ бр. 112/1999; a list of acts under „… се заменят … навсякъде в
следните актове:“, бр. 14/2000). A cut is used only when its articles run 1, 2, 3, … and its
§§ do so in each zone (the decree's own provisions and the adopted act's numbered apart), the
Prime Minister's signature is in it and, for a base, every annex its text names is in it;
otherwise the column order is tried, then the act is held. An amending issue that cannot be
read holds the act back.

**Scans.** Most issues of 2001 and бр. 99/1994 have no text layer. No OCR text is used: the
decrees and ВАС rulings on the правилници were read from the page images (scale runs
51609513095, 51631852121, 51636306217, `job=pre2003`, `show` with `ocr=true` for the page
images) and set in `data/dvpdf/hand` with `sources.json`, checked word by word against them,
as for the laws of #138: ПМС № 169/2001 and ВАС Решение № 6288/2001 (ППЗВВ, бр. 61 and
73/2001), ПМС № 48 and 251/2001 (ППЗСП, бр. 19 and 97/2001), ПМС № 101 and 179/2001 (ППЗП,
бр. 42 and 62/2001; five pages for the new глава шеста of ПМС № 101). A decree that adopts
another act keeps only its own provisions in the transcription (ПМС № 179/2001 and its
Наредба); an annex printed after the signatures with no § to put it in is left out, as for
the laws (ПМС № 169/2001, приложение № 3).

**The regs index** (`bulk regs-index`, data/bulk/regs-wave1.jsonl rewritten), general fixes,
each with a test (`pipeline/tests/test_regs_1c.py`):

- a правилник keeps the name its law had when it was amended: the law's census names and
  former titles count (`lawNames`; ДВ бр. 47/2012 amends the „Правилника за прилагане на
  Закона за тютюна и тютюневите изделия“, the law renamed by бр. 28/2016): 9 of ППЗТТСТИ's
  11 unexplained issues explained, and its amending decrees' name is a form of the act;
- a misprinted decree year with the act's own promulgation in the note („приет с
  Постановление № 240 … от 2006 г. (обн., ДВ, бр. 84 от 1996 г.; …)“, ПМС № 260/2008 on the
  ППЗОЗЗ);
- a law's name ДВ misspells, like the law's (ratio ≥ 0.93) when no law of the census has that
  name („Закона за семейните помощи за деца“, ВАС Решение № 12921/2014 on the ППЗСПД; „…
  социалното подпомагане“, ПМС № 98/2000 and 267/2005 on the ППЗСП); a name ends with its
  sentence („… за деца. Осъжда …“) or at „, изменен с“ / „в редакцията“ (ВАС Решение №
  11553/2023 on the ППЗЛОД);
- a decree for every act of the Council at once („В нормативните актове на Министерския
  съвет: 1. Думите „министърът на земеделието и горите“ … се заменят …“, ПМС № 168/2007 и
  194/2008, data/bulk/regs-blanket.yaml) explains that issue of a decree-adopted act's note;
  it is not applied (it names no unit);
- one more note misprint read against ДВ (data/bulk/regs-note-errors.yaml): ППЗЗКИ „бр. 6 и
  56 от 2006 г.“ for бр. 6/2004 and 56/2006 in one note;
- an issue before 2003 explained without being applied (data/bulk/regs-pre2003-explained.yaml):
  the ППЗСП correction of бр. 100/2000 reads words of чл. 15, which ПМС № 183/2002 replaced
  whole.

The misspelt-name rule also finds, for ППЗРАСРБ (published since wave 1), ВАС Решение №
8060/2025 (ДВ бр. 16/2026, idMat=241090): „Отменя чл. 59 от Правилника за прилагане на Закона
за развитие на академичния състав на Република България, приет с ПМС № 202 от 10.09.2010 г.“
(the law is „… в Република България“); read on dv.parliament.bg, it is now in the recipe.

**Engine and parser**, general fixes found on the new acts, each with a test:

- an article's number after „Чл.“ is no § sign read as a digit („§ 7. Създава се глава
  шеста:“ / „Чл. 58. …“ became „§ 8.“ in the OCR repair of PDF amendments; ДВ бр. 42/2001 on
  the ППЗП);
- words replaced in two annexes at once („В приложение № 1 към чл. 4, ал. 1 и в приложение №
  2 към чл. 4, ал. 1 думите …“, ДВ бр. 112/1999 on the ППЗВВ) were read as a чл. 4, ал. 1 of
  the first annex;
- a глава created with its title alone („Създава се глава единадесета с наименование:“, ДВ
  бр. 53/2012 on the ППЗВВ);
- new text opened with “ as the HTML of 2006–2008 sets it („“(1) Пътуването …”“, ДВ бр.
  37/2008 on the ППЗВВ);
- раздели of no глава named go in the one глава that has them („Раздели VI, VII и VIII се
  отменят.“, ДВ бр. 18/2006 on the ППЗП: глава шеста of ПМС № 101/2001), and a zone's one §
  replaced whole („Допълнителната разпоредба се изменя така:“, same decree).

Elsewhere these change one step each of ППЗДДС (curated; ДВ бр. 3/2007, § 12) and ЗТТСТИ
(automatic; Закон за търговския регистър, ДВ бр. 34/2006, § 26, т. 2), read before as a чл.
113, ал. 3 (чл. 37, ал. 1) of the first annex: each is now two steps, one on each annex, both
still not applied (the annexes are forms the rebuild does not model). In the curated headline
that is steps 31,302 → 31,303 and failed steps 935 → 936, nothing else.

**Results.** Release **export-2026-12-19-51702287304** (scale run 51702287304, data/export.json
on this branch). Of the 10 held:

| | |
|---|---|
| ППЗВВ (ветераните от войните, ДВ бр. 75/1999) | published: 5 of 61 steps not applied; no findings |
| ППЗП (пътищата, ДВ бр. 98/2000) | published: 19 of 271 steps not applied; 7 findings, 3 „Вероятно“ by verdict |
| ППЗСП (социално подпомагане, ДВ бр. 133/1998) | published: 68 of 718 steps not applied; its 5 findings are false (read against ДВ) and out of the counts |
| ППЗСПД (семейни помощи за деца, ДВ бр. 67/2002) | published: 41 of 644 steps not applied; 7 findings, 2 „Вероятно“, 3 „За проверка“ (spent transitional rules), 2 false |
| ППЗЗКИ (ДВ бр. 115/2002) | held: annexes № 14, 15, 17–20, which its text names, are not in the issue's text layer in either reading order (forms; references to them would read as missing units) |
| ППЗОЗЗ (ДВ бр. 84/1996) | held: ПМС № 41 and 66/2001 amend it in scanned issues (бр. 41 and 66/2001; the second runs over nine pages), not transcribed; бр. 78/2006 amends it by its abbreviation („В чл. 53 ал. 4 от ППЗОЗЗ се изменя така“, ПМС № 254/2006, § 12), which the regs index does not read |
| ППЗТТСТИ (ДВ бр. 18/1994) | held: four amending issues are scans (бр. 99/1994, 62, 78 and 96/2001; ПМС № 178/2001 runs over six pages), not transcribed; ПМС № 280/1994 is read from its page image but not used while the others are missing |
| ППЗЛОД (ДВ бр. 58/2001) | held: its base issue is a scan (no OCR) |
| ППЗСПЗЗ (ДВ бр. 34/1991) | held: its base issue is a scan (no OCR) |
| ППЗАДС | held: 542 of 1,802 steps not applied (not superseded), 467 of them name its annexes (declaration forms the rebuild does not model); the other 75 are 6.4 % of its 1,179 other steps. Leaving the forms out of the bar would be a corpus-wide change of the 10 % rule (it would publish other held laws too), so it is not made here; and a unit sits under a § outside any zone (§ 83), which holds it either way |

With wave 1's 16 and wave 1b's 15, **35 правилници за прилагане** are published.

**Review against ДВ** (data/review/ai; dossiers run 51701396143 on release
export-2026-12-19-51682166553). Every finding of the four new acts was read against the ДВ
lines, and the three of ППЗРАСРБ, whose recipe now has ВАС Решение № 8060/2025: **13 hold, 6
false, 3 unsettled**. The false ones are rebuild errors the review found:

- ППЗСП § 1, ал. 1, т. 15 ДР (2 findings): ПМС № 306/2020 (ДВ бр. 98/2020, § 1, т. 10, б.
  „б“) repealed т. 15 – 36 („точки 15 – 36 се отменят“ under „В допълнителните разпоредби:“),
  a step the engine did not apply;
- ППЗСП приложение № 2 (1): ПМС № 74/2023 (ДВ бр. 44/2023, § 14) repealed the annexes in a
  list, each „№ N към чл. …“, a step the engine did not apply;
- ППЗСП § 43 ПЗР (2): ПМС № 34/2017 creates § 43 in the ПЗР of ПМС № 288/2016, not of the
  правилник; the engine put it in the правилник;
- ППЗСПД чл. 17, ал. 11 (2): ПМС № 46/2023 strikes „, ал. 1 и 2“ after „чл. 7“; the engine
  struck „чл. 7“.

The three unsettled cite, in spent transitional rules of the ППЗСПД („До 1 януари 2004 г.“),
чл. 4, ал. 2 КЗОО, repealed later: literally true, left „За проверка“. None of the verdicts is
„Потвърдено от юрист“.

**Against main** (export-2026-12-19-51541196143): the curated headline is unchanged (proven 0,
probable 190, signal 106, 49 acts, 62,542 references; inScope, outside and wholeAct too);
steps 31,302 → 31,303 and failed steps 935 → 936 (ППЗДДС, above). Existing acts' findings:
ППЗРАСРБ's three „За проверка“ are now „Вероятно“ by verdict (read against ДВ: чл. 13а, ал. 2
on ал. 1, т. 3, repealed by ПМС № 17/2025; чл. 29, ал. 1 on чл. 28, ал. 2, renumbered by ПМС №
122/2018; чл. 5, ал. 1 on чл. 3, ал. 2 ЗРАСРБ, renumbered by ДВ бр. 56/2022); no other act's
findings change. Automatic: 322 → 326 acts, probable 430 → 438, signal 202 → 206, references
98,974 → 99,876.

**Precision sample** (scale run 51716533814, seed 20261225, the four new правилници, pool finer
plus all others): the finer pool is empty, and all **12** published findings are in the other
pool; read against the ДВ lines, **9 of 9** settled ones are what the finding says (ППЗП чл. 20,
ал. 1 on ЗП чл. 12, 13, 15 – 17, repealed by the Закон за концесиите, ДВ бр. 36/2006; ППЗП чл.
41, т. 9 and ППЗСПД чл. 30а, ал. 1, т. 1 after a renumbering; ППЗП чл. 49, ал. 1 and ППЗСПД
чл. 14, ал. 3 on a repealed unit); 3 cite, in a spent transitional rule, a unit repealed later
(literally true, left „За проверка“).

**Reproduce.** The cut: `.github/scale-request.json` `{"job": "regs-pre2003", "ref":
"<branch>", "from_run": "49656831806", "publish": true}` on a `scale-*` branch (run
51641492780); the regs index: `bulk regs-index` on the artifact `bulk-regs` of bulk run
51161885841; the batch: `scale.yml job=batch from_run=49656831806 as_of=2026-12-19`.

## Wave 2: the six held правилници and ППЗСП's rebuild errors (25.12.2026)

Wave 1c left six правилници held (ППЗЗКИ, ППЗОЗЗ, ППЗТТСТИ, ППЗЛОД, ППЗСПЗЗ, ППЗАДС) and
published ППЗСП with three rebuild errors the review found. Same gates as before: under 10 %
failed steps (not superseded), automatic findings capped („За проверка“; AI verdicts lift to
„Вероятно“ only), the curated headline unchanged.

**Scans read by hand** (`data/dvpdf/hand`, `sources.json`). The issue PDFs were fetched from
dv.parliament.bg (sha256 as in `data/bulk/regs-pre2003.json`), rendered at 300 dpi and read
column by column from the page images; each text was then compared word for word with the OCR
of the same pages (scale run 51822070519, `job=pre2003`, `show`, `ocr=true`), which found no
difference but the OCR's own misreadings. Misprints are kept and listed in `sources.json`.

- ППЗОЗЗ: ПМС № 100/2001 (бр. 41/2001, pp. 26–27; its § 3) and ПМС № 188/2001 (бр. 66/2001,
  pp. 35–43, 55 §§).
- ППЗТТСТИ: ПМС № 280/1994 (бр. 99/1994, p. 3), ПМС № 178/2001 (бр. 62/2001, pp. 15–20, 38
  §§; the annexes printed after the signatures with no § to put them in left out, as for the
  laws), ПМС № 202/2001 (бр. 78/2001, p. 1) and ПМС № 245/2001 (бр. 96/2001, pp. 16–17).

The decree cutter (scale runs 51832773648, 51834202867, `job=regs-pre2003`, `publish=true`)
now cuts both: ППЗОЗЗ with 6 amending decrees before 2003, ППЗТТСТИ with 9.

**The regs index.** ПМС № 254/2006 (бр. 78/2006, idMat=2588) names the ППЗОЗЗ in its § 11
„… (ППЗОЗЗ), приет с …“ and amends it in § 12 by that abbreviation: „В чл. 53 ал. 4 от ППЗОЗЗ
се изменя така:“. Read on dv.parliament.bg and recorded in `data/bulk/regs-abbrevs.yaml`:
the regs index takes the material as an amendment (`via: abbreviation`), the abbreviation
becomes one of the act's names (`forms`), and the parser reads „от ППЗ…“ after a citation as
that правилник (only an abbreviation starting „ПП“, never followed by a note). бр. 78/2006 is
no longer unexplained.

**Parser fixes**, each with a test (`pipeline/tests/test_regs_2.py`):

- a point named under the plural „В допълнителните разпоредби:“ with no § is of § 1, the
  definitions („а) точка 8 се отменя; б) точки 15 – 36 се отменят;“, ДВ бр. 98/2020, ПМС №
  306/2020, § 1, т. 10 on ППЗСП); before, it was read as a point of no §;
- annexes repealed in a list, each „№ N към чл. …“ („Приложения № 1 към чл. 26, ал. 1, № 1а
  към чл. 27, ал. 3, … и № 7 към чл. 32, ал. 4 се отменят.“, ДВ бр. 44/2023, § 14), and in a
  range („Приложения № 8 – 12 се отменят.“, ДВ бр. 89/2016, § 37);
- the zone of an amending decree named with no note is the decree's, not the act's („В
  преходните и заключителните разпоредби на Постановление № 288 на Министерския съвет от 2016
  г. се правят …“, ПМС № 34/2017): its § 43 no longer lands in the ППЗСП;
- „запетаята и думите „ал. 1 и 2“ след думите „чл. 7“ се заличават“ (ДВ бр. 29/2023, ПМС №
  46/2023, § 5, т. 6 on ППЗСПД чл. 17, ал. 11) strikes „, ал. 1 и 2“, not „чл. 7“.

Of ППЗСП's three rebuild errors, two are fixed: the points 8, 15 – 36 and 39 – 46 of § 1 ДР
are repealed, and § 43 of ПМС № 288/2016 is no longer in the правилник. The annexes' repeal now
parses, but one of them (приложение № 1а, created by бр. 26/2009 in a step the engine does not
apply) is missing, so the step still fails and приложение № 2 stays; its finding stays false
by verdict (out of the counts).

**AI step proposals** (`data/review/applier/ppzozz.jsonl`, gate v1, docs/AI-STEPS.md): ППЗОЗЗ
came out at 58 of 570 steps not applied (10.2 %, one over the bar; scale run 51834689426). Of
its 30 step dossiers, six are written as proposals where the words differ only as the brief
allows (a ministry's earlier name, „и за“ for „и“, „за земя“ for „на земя“, the abbreviations
as quoted, a fund's name whose legal reference ДВ printed outside its quote in 2001); the rest
are left: their words are not in the text because an earlier step was not applied (ПМС №
188/2001 creates a new раздел II in глава пета before it renumbers the old one, which the
engine applies in print order).

**Results.** Batch on main 7a760e15 with this branch (scale run 51852494572, release **export-2026-12-19-51852494572**, data/export.json on this branch):

| | before (wave 1c) | now |
|---|---|---|
| ППЗОЗЗ (ДВ бр. 84/1996) | held: two scanned issues, бр. 78/2006 unexplained | published: 52 of 570 steps not applied, 6 of them applied from gated AI proposals (58 of 570 without them, 10.2 %) |
| ППЗТТСТИ (ДВ бр. 18/1994) | held: four scanned issues | published: 11 of 155 not applied |
| ППЗСП | published, 68 of 718 | 59 of 715 |
| ППЗСПД | published, 41 of 644 | 27 of 643 (with engine round 6) |
| ППЗЗКИ (ДВ бр. 115/2002) | held | held: annexes № 14, 15, 17–20 are forms printed as images on pp. 89–92, not in the text layer; a cut needs them transcribed and a way to add annexes to a cut from the text layer |
| ППЗЛОД (ДВ бр. 58/2001) | held | held: its base is a scan of about 20 pages (pp. 2–22), not yet transcribed |
| ППЗСПЗЗ (ДВ бр. 34/1991) | held | held: its base and most amending issues of 1991–2002 are scans |
| ППЗАДС | held | held: its 20 forms are only in the issue PDFs (the HTML says „виж приложенията в PDF-а на броя“), so most of its 555 failed steps need them in data/dvpdf/annexes.yaml; and a unit under a § outside any zone |

With wave 1's 16, wave 1b's 15 and wave 1c's 4, **37 правилници за прилагане** are published.

Review against ДВ: ППЗТТСТИ's one finding (§ 7 ПЗР on § 5 ДЗР ЗТТСТИ) is unsettled: the § is the
same text, its zone renamed in 2000 (data/review/ai/ppzttsti.jsonl). Of ППЗОЗЗ's 6 findings one is read
(чл. 30, ал. 6 on чл. 30, ал. 1, т. 2, б. „б“, which ДВ бр. 34/2016 replaced without букви:
holds, data/review/ai/ppzozz.jsonl; dossiers run 51869340226); the other five are not yet
read and stay „За проверка“. The verdicts take effect in the next batch.

**Against main** (compare run 51869107424): no curated act's findings change; automatic: ЗВЕРБ
чл. 43 on § 1, т. 36 ДР ЗКПО is „Вероятно“ instead of „За проверка“ (that point of the plural ДР
is now repealed in the rebuild of ЗКПО, the point rule above); new acts ППЗОЗЗ (9.1 % steps not
applied, 6 findings „За проверка“) and ППЗТТСТИ (7.1 %, 1 finding).

**The ДВ watcher (#203).** It flagged „zdds“ for ДВ idObj=12799 (23.12.2026), idMat=248680,
„Правилник за изменение и допълнение на Правилника за прилагане на Закона за данък върху
добавената стойност“: the law's name inside the правилник's. `watch.title_hits` now leaves out
an act whose name sits inside a longer tracked act's name, or follows „за прилагане на“;
`pipeline/tests/test_watch.py`, and `test_asof_move.py` (бр. 115/2026: a правилник's amendment
is not its law's). The 23.12 amendment itself is not applied: data stay as of 19.12.2026 (#182).

## Wave 3: ППЗАДС, ППЗЗКИ and ППЗСП приложение № 1а (26.12.2026)

Wave 2 left four правилници held (ППЗЗКИ, ППЗЛОД, ППЗСПЗЗ, ППЗАДС). Same gates as before:
under 10 % failed steps (not superseded), automatic findings capped („За проверка“; AI verdicts
lift to „Вероятно“ only), AI step proposals only through the gate, the curated headline
unchanged.

**ППЗЗКИ (ДВ бр. 115/2002, ПМС № 276).** Its приложения № 14, 15 and 17 – 20 are printed as
images (pp. 89, 91, 92, no text layer). They were read from the page images and checked word
by word against them (`data/dvpdf/hand/2002-115-pms276-annexes.txt`, `sources.json`, kind
„annexes“). The decree cutter now puts such annexes into the text layer's cut, each before the
first annex of a higher number the layer gives (`decrees.Cutter.annexes`); a text of kind
„annexes“ does not make the issue a hand-read one (the layer's cut, in column order, stays).
Приложение № 21 (p. 93) has a text layer that reads its body before its heading, so the cut
had the body at the end of приложение № 16: the hand file quotes those lines verbatim under the
heading and the cutter moves them there. Cut by scale runs 51872282004 and 51887374015.

**Parser fixes** (`pipeline/tests/test_regs_3.py`), found on ППЗАДС, whose forms are created
and replaced whole again and again:

- annexes created or replaced whole that the single-annex rule did not read: several at once
  („Създават се приложения № 7ж, 7з, 7и и 7к:“, „№ 36 – 46“, „приложение № 14а към … и
  приложение № 14б към …“), each from its own heading in the new text; „приложение№ 4б“,
  „приложение 12б“;
- an annex whose text is only in the issue's PDF (the editor's note on the instruction's line
  or below, unquoted: „Приложение № 1а се изменя така:“ / „Забележка на редакцията: виж
  приложението в PDF-а на броя“) is made with its heading, as for a quoted heading in precision
  round 12; the minister's signature run on into the last § is no part of it;
- a new annex's heading with a Latin „a“ („Приложение № 1a“, ДВ бр. 26/2009, § 27 on ППЗСП —
  the step wave 2 left; бр. 8/2007 on ППЗАДС) or glued to „към“ („№ 9бкъм“);
- „Раздел IV a“ on a line of its own (Latin, set apart; ДВ бр. 24/2010, § 41): раздел IVа, so
  раздели IVа – IVв and their чл. 55а – 55и are created;
- „… с траен надпис „природен газ за битови нужди“." then „§ 83. В чл. 111:“ (ДВ бр. 25/2013,
  § 82): the amending act's next § ends the new text whose outer closing quote is missing; § 83
  stood as a § of the правилник outside any zone, a build error that held ППЗАДС either way.

The same rules give other acts versions they lacked (compare run 51914779824): ППЗЗДН's
приложения № 1 – 5 (ДВ бр. 74/2024), ППЗСПД's № 7 – 9 (бр. 73/2013), ППЗСП's № 1а and № 9 – 12,
ППЗТМТМ's № 5 – 7 (replaced in бр. 43/2018 by forms printed in the PDF only: now their heading,
where the old text stood on), ЗБР's № 8 (бр. 88/2005), ЗЕЗ and ЗФИ.

**Results.** Batch on main d303eb24 with this branch (scale run 51898706647, release
**export-2026-12-19-51898706647**, data/export.json on this branch):

| | before (wave 2, run 51852494572) | now |
|---|---|---|
| ППЗЗКИ (ДВ бр. 115/2002) | held: annexes printed as images | **published**: 13 of 135 steps not applied (9.6 %); 2 findings read against ДВ: 1 holds („Вероятно“, чл. 182а, ал. 1, т. 3 on чл. 90, repealed by ПМС № 251/2020), 1 false (form text the text layer glues to § 6 ПЗР) |
| ППЗАДС | held: 437 of 1,802 (24.3 %), a § outside any zone | held: 296 of 1,828 (16.2 %); the § outside any zone is gone |
| ППЗСП (published) | 59 of 715 | 57 of 718; приложение № 1а is created, the annexes' repeal of бр. 44/2023 applies |
| ППЗЛОД (ДВ бр. 58/2001) | held | held: its base is a scan of about 20 dense pages (pp. 2 – 22), not transcribed |
| ППЗСПЗЗ (ДВ бр. 34/1991) | held | held: base and most amending issues of 1991 – 2002 are scans |

With wave 1's 16, wave 1b's 15, wave 1c's 4 and wave 2's 2, **38 правилници за прилагане** are
published.

ППЗАДС's 296: 112 name a point of a form whose text the rebuild keeps whole (a form with two
numbered lists, „1. … 8.“ and „Прилагам следните документи: 1. …“, is no list the annex parser
reads, so „В т. 9 думата …“ has no т. 9); 74 the parser does not read (rows, columns, cells and
„поредни №“ of tables; „След т. 14 се добавя:“ in a form's section); the rest words not found
in forms whose text is only in the PDF (made with their heading) or that the base's 20 forms
(only in the PDF of бр. 42/2006, not transcribed) would hold. Even all 112 would leave it at
10.1 %: publishing it needs the forms modelled (two lists, sections, tables) and the base's
forms transcribed.

**Against main** (compare run 51914779824 against export-2026-12-19-51852494572): the curated
headline is unchanged (proven 0, probable 190, signal 106, 49 acts, 62,545 references), steps
31,296 → 31,297 and failed steps 910 → 911 (one annex step more read, not applied); no curated
act's findings change. Automatic: 328 → 329 acts; the finding changes are AI review round 11's
verdicts (main e5398fb6) taking effect and ППЗЗКИ's two.
