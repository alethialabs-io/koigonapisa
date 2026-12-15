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

## Decisions

- **Curation.** `curation: curated | automatic` per act in the registry; the export writes
  `summary.curation: "automatic"` for automatic acts only (absent = curated, so curated files
  do not change).
- **Tier cap.** A finding that involves an automatic act (citing or cited) is at most „За
  проверка“. It stays „Вероятно“ only when no amendment step failed for the citing or the
  cited unit or a parent of either, and the automatic act's history has no unresolved issue
  (an issue its ДВ history note names that the generator could not match to an amending
  law). A failed step that names no unit counts against every unit of its act. Never
  „Потвърдено от юрист“; AI review never promotes.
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
