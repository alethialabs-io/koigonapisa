# Scale: every law in force

Milestone M7, issue #137. Curated acts (a person writes the recipe and checks the engine's
work) stay as they are. Next to them, every other law in force with a ДВ HTML base is built
automatically and published as **automatic**.

## Numbers

Batch of 2026-12-15 (export: scale run 49629502198; certify: 49639880833; per act:
`data/bulk/batch-report.md`).

| | |
|---|---:|
| Laws and codes in force (census, ДВ law index of bulk run 49593760674) | 371 |
| matched to a curated act (the 34 curated acts include 2 правилници) | 32 |
| built automatically (ДВ HTML base, not curated; ЗС left to `corpus-zs`) | 196 |
| held back: more than 10 % of steps not applied | 20 |
| held back: a § outside any zone (4), build error (1, a ЗИД the census took for a law) | 5 |
| **published automatic** | **171** |
| not built: promulgated before ДВ HTML (2003) / promulgation not found | 138 / 4 |

Automatic acts published: 114,049 units, 81,958 references, 29,476 amendment steps; failed
steps per act median 0.7 % (78 acts 0 %, max 10.0 %). Findings 761: dangling 438, repealed
252, misdirected 37, absent 26, ambiguous 7, КС-voided 1; by tier „За проверка“ 482,
„Вероятно“ 279, „Потвърдено от юрист“ 0. A § cited without its zone: 28 placed, 5 left
unresolved.

Whole corpus (205 acts): 1,055 findings and 127,118 reference verdicts kernel-checked,
0 unchecked; 4,870 Lean modules (184 MiB).

Curated acts: findings unchanged except 7 new ones, all „За проверка“, where a citation
that used to point outside the corpus now resolves into an automatic act (ГПК → ЗТР чл. 19,
ал. 6 and ЗЗП чл. 186, ал. 4–5 ×3; ЗДДС § 15е → ЗВЕРБ чл. 46, т. 4; ЗДДФЛ § 10а, ал. 2 → ЗЗ
§ 3 ПЗР), and one ЗКИ finding whose reference id moved (чл. 76, ал. 9, r3 → r5: two more
citations in that provision now resolve to acts of the larger registry).

Wall time on free runners (16 per sharded stage):

| Stage | 34 curated acts | 230 acts |
|---|---:|---:|
| plan + prefetch (raw cache hit) | 0.5 min | 1.5 min |
| prepare (rebuild from ДВ), 16 shards | 1 min | 3 min |
| judge, 16 shards + index | 4 min | 11 min |
| certify plan (emit Lean, one runner) | 6 min | 16 min |
| layer 1 / Facts / layer 3 | 7 / 1 / 3 min | 13 (cold) / 3 / 12 min |
| **export + certify** | **15 min** (one runner: 86 min) | **about 1 h** |

Short names: 109 of 371 laws get their form from ДВ texts; 10 differ from the initials
(ЗДвП, ЗДСл, ЗДДС, ЗДДФЛ, ЗСмП, ЗОбС, ЗИНЗС, ЗЗДете, ЗОАРАКСД, ЗЗЛЗНП). Forms seen only in
правилници, наредби or court practice (e.g. ЗСч) are not in the crawl, which read laws and
КС decisions only; such acts keep their initials, marked `from: initials` in `shorts.json`.

Known limits: the census took one ЗИД for a law; dangling findings dominate automatic acts
and are mostly „За проверка“; the web loads every act into memory (bounded loading is on
`web-scale`); held-back acts are listed in `index.heldBack`, not yet on /pokritie.

## Precision of the automatic findings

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

## Decisions

- **Curation.** `curation: curated | automatic` per act in the registry; the export writes
  `summary.curation: "automatic"` for automatic acts only (absent = curated, so curated files
  do not change).
- **Tier cap.** A finding that involves an automatic act (citing or cited) is „За проверка“
  (the precision sample above: 7 of 40). Behind `AUTOMATIC_PROBABLE`, for a later sample, the
  finer rule: „Вероятно“ only when no amendment step failed for the citing or the cited unit
  or a parent of either, and the automatic act's history has no unresolved issue (an issue
  its ДВ history note names that the generator could not match to an amending law); a failed
  step that names no unit counts against every unit of its act. Never „Потвърдено от
  юрист“; AI review never promotes.
- **Held back.** An automatic act with more than 10 % of its amendment steps not applied, or
  that fails to build, is not published and not judged against (no published act's
  reference is judged against it). It is listed in `index.heldBack` with the reason, with the
  laws not built at all (promulgated before ДВ was in HTML, 2003, or promulgation not found).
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
