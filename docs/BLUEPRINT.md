<!--
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: CC0-1.0
-->

# Phase 2: Architecture blueprint

**Мъртви членове.** *Къде води законът?*
Every Bulgarian statute is checked by a theorem prover for references that lead nowhere.
Made by Borislav Borisov, in partnership with [Alethia Labs](https://alethialabs.io).

Status: **agreed; kept as the record of the design.** The system as built is described in [`METHODOLOGY.md`](./METHODOLOGY.md); where they differ, the code and METHODOLOGY win. Research behind every decision is in [`RESEARCH.md`](./RESEARCH.md).

---

## 0. Principles

1. **Official sources only.** The canonical text is Държавен вестник; parliament.bg supplies legislative events and constcourt.bg supplies rulings. Commercial consolidations (lex.bg, APIS, Ciela) are never ingested. We rebuild consolidation ourselves from the amending acts. The repo is open, so anyone can audit that engine.
2. **Lean proves the rule, the pipeline proves the reading, and we say which is which.** Every finding carries a trust boundary statement. Kernel-checked does not mean the extraction was correct. See §2.6.
3. **Reproducible from a clean clone.** Every raw byte we read is content-addressed (sha256) and listed in a manifest. `make reproduce ACT=zzd` rebuilds the act's corpus, Lean files and findings bit-for-bit.
4. **Point in time, always.** Each question is "on day *d*, does this reference resolve?", never "is it broken?".
5. **Scale by modularity.** No kernel build should ever need 16 GB of swap. We use per-act modules, small certificates, and general theorems proved once.

---

## 1. Monorepo

```
murtvichlenove/
├── apps/
│   └── web/                     Next.js 16.5 · React 19.3 · Tailwind v4 · next-intl · @alethialabs/{brand,ui}   AGPL-3.0-only
├── kernel/                      Lean 4 Lake project "Murtvi"                                                   Apache-2.0
│   ├── lean-toolchain · lakefile.toml
│   ├── Murtvi/Core/             Path, Day, Interval, Act, Unit, Version, Event, Reference, Corpus
│   ├── Murtvi/Semantics/        Timeline (point-in-time state), Resolve, InForce, Delegation, Constitutional
│   ├── Murtvi/Defects/          Spec (declarative Prop), Check (decision procedure), Soundness, Completeness, Blame
│   ├── Murtvi/Metrics/          Graph, Reach, Depth, Labyrinth, Health
│   ├── Murtvi/Test/             hand-written fixtures: one per defect class, plus adversarial cases
│   └── Corpus/                  GENERATED, one module per act: Corpus/Zzd/Facts.lean, Corpus/Zzd/Findings.lean
├── pipeline/                    Python 3.13 · uv · lxml · pydantic v2 · pytest · hypothesis                     Apache-2.0
│   └── src/murtvi/
│       ├── sources/             parliament (JSON API), dv (JSF/HTML/PDF/RTF), constcourt (HTML), lexifina (CC0 seed)
│       ├── store/               content-addressed raw store + manifests
│       ├── parse/               Word-HTML → structural AST (Част…Буква, § zones, ЗИД bodies)
│       ├── amend/               ЗИД operation grammar → typed edit ops → consolidation engine
│       ├── timeline/            per-unit version intervals; in-force resolution (ЗНА чл. 40 default + ЗР overrides)
│       ├── refs/                reference grammar (explicit, self, acronym, ДР definitions, delegation, deadlines)
│       ├── resolve/             reference → target unit at day d
│       ├── ks/                  constcourt "Диспозитив" parser → struck units / phrases
│       ├── certify/             emit Lean facts + per-finding theorems; run `lake build`; collect verdicts
│       ├── metrics/             graph export, labyrinth and health scores (cross-checked by kernel certificates)
│       ├── export/              JSONL, Parquet, SQLite, static JSON for the web app
│       └── qa/                  oracle diffs vs official ministry consolidations; review-sample generator
├── packages/
│   ├── schema/                  JSON Schema 2020-12, the single source of truth → pydantic, zod, Lean structures (codegen)   Apache-2.0
│   └── legal-bg/                TS: act registry, acronym table, path grammar & formatter ("чл. 12а, ал. 3, т. 2, б. „в“")    Apache-2.0
├── data/                                                                                                       CC0-1.0
│   ├── registry/acts.yaml       benchmark acts: ids, acronyms, ДВ origin, kind
│   ├── manifests/               sha256 manifests of every raw fetch (bytes live in release assets / object store)
│   ├── corpus/{act}/            units.jsonl, versions.jsonl, events.jsonl, references.jsonl
│   └── findings/{act}.json      verdicts with tier, blame, proof id, source anchors
├── review/                      human review protocol, annotation guidelines, double-blind samples, κ reports       CC0-1.0
├── docs/                        RESEARCH.md · BLUEPRINT.md · METHODOLOGY.md · adr/NNNN-*.md                          CC0-1.0
├── .github/workflows/           kernel.yml · pipeline.yml · web.yml · reproduce.yml · ingest.yml · reuse.yml
├── REUSE.toml · LICENSES/ · README.md · CONTRIBUTING.md · SECURITY.md · CITATION.cff
└── package.json · pnpm-workspace.yaml · turbo.json · Makefile
```

**Why split licenses.** The web app links `@alethialabs/brand` and `@alethialabs/ui`, which are AGPL-3.0-only, so the app must be AGPL. The kernel, pipeline and schema use Apache-2.0, so other jurisdictions and researchers can reuse the verification engine without copyleft friction. All data and docs are CC0-1.0, stricter-than-needed openness that matches lexifina and makes the findings citable by anyone. Statute text itself is outside copyright under ЗАПСП чл. 4, т. 1. Licensing is tracked per file with `REUSE.toml` and SPDX headers, the same convention Alethia Labs uses.

**Toolchains.**
- Lean: `elan`, pinned in `lean-toolchain`. Use core and Std only. Avoid Mathlib unless a metric proof demands it, because it costs minutes of CI per run.
- Python: `uv` with a locked environment.
- Node: Node 24 and pnpm 9, matching the company stack, with `turbo` for task caching.
- Make: a `Makefile` provides the cross-language entry points (`make kernel`, `make ingest ACT=…`, `make reproduce`).

**Why Python for the pipeline, not TypeScript.** The pipeline needs to parse Word-HTML, PDF and RTF and run a hand-written grammar over Cyrillic legal prose. `lxml`, `pdfplumber`, `regex` (with Unicode properties) and `hypothesis` for property tests make that faster and safer. The boundary with TS is the JSON Schema in `packages/schema`, so neither side can drift.

---

## 2. Lean 4 model: what we prove, and how it goes beyond dvns-law

### 2.1 Identifiers that cannot collide

dvns-law encodes `art. 14-quater` as `1404`. That breaks on decimal designations and on suffixes past 99. We use structured paths:

```lean
/-- Zones for §-numbered supplementary provisions. -/
inductive Zone | dr | pr | zr | pzr | pdr   -- ДР, ПР, ЗР, ПЗР, ПДР
  deriving DecidableEq, Ord, Repr

/-- One structural step. `s` is the Cyrillic letter suffix (а=1, б=2, …), so чл. 12а = art 12 1. -/
inductive Seg
  | part (n : Nat) | division (n : Nat) | chapter (n s : Nat) | section (n s : Nat)
  | art (n s : Nat) | para (n s : Nat) | item (n s : Nat) | letter (c : Nat)
  | sec (z : Zone) (n s : Nat)            -- § 5а от ПЗР
  deriving DecidableEq, Ord, Repr

abbrev Path := List Seg
structure UnitId where act : ActId; path : Path
  deriving DecidableEq, Ord, Repr
```

Amending acts are first-class `ActId`s, so "§ 12 от ПЗР на ЗИД на ДОПК (ДВ, бр. 105/2026)" is an addressable unit in its own right.

### 2.2 Bitemporal timeline

```lean
abbrev Day := Nat                                      -- days since 1879-01-01 (first ДВ issue: 1879)
structure Interval where from : Day; until : Option Day -- half-open [from, until); none = open-ended

structure Issue where year : Nat; no : Nat; idObj : Nat   -- ДВ брой; idObj joins parliament.bg L_Act_dv_ID

inductive Cause
  | enacted   (dv : Issue)
  | amended   (dv : Issue) (by_ : UnitId)              -- the § of the ЗИД that did it
  | inserted  (dv : Issue) (by_ : UnitId)
  | renumbered (dv : Issue) (by_ : UnitId) (from_ : Path)
  | repealed  (dv : Issue) (by_ : UnitId)
  | ksVoided  (ruling : KsRuling) (dv : Issue) (scope : VoidScope)  -- whole unit or phrase span
  | lapsed                                              -- time-limited provision expired by its own terms

structure Version where
  unit      : UnitId
  inForce   : Interval     -- when the text has legal effect (ЗНА чл. 40 + ЗР overrides)
  published : Day          -- when it appeared in ДВ (≠ inForce for deferred provisions)
  cause     : Cause
  textHash  : UInt64       -- hash of normalized text; full text lives in data/, anchored by sha256
```

This lets us answer questions dvns-law cannot:
- **Deferred entry into force.** A provision promulgated on 2026-12-01 "в сила от 01.01.2028 г." is visible but not in force. A reference to it today is classed `notYetInForce`, not `ok`.
- **Renumbering.** "Досегашната ал. 3 става ал. 4" turns a still-resolving reference into a *silent misdirection*: the path resolves, but to different content than when the citing text was written. We detect this by comparing the target's version lineage at the citing version's publication date with its lineage at *d*.
- **Point-in-time state.** `Timeline.at (c : Corpus) (d : Day) : Snapshot` is a total, computable function with lemmas (`at_mono_repeal`, `at_inForce_iff`).

### 2.3 Constitutional Court partial invalidation

```lean
inductive VoidScope
  | unit                                     -- the whole чл./ал./т.
  | phrase (start stop : Nat) (h : start < stop)   -- "думите „…“" as a span in the version's normalized text
```

A reference is `ksVoided` if its target unit is voided. It is also `ksPartial` if it targets a unit with a voided phrase *and* the reference's quoted or operative scope overlaps the span. Otherwise it is reported as an informational `ksTouched`. KS effect dates follow Конст. чл. 151, ал. 2: they take effect 3 days after promulgation of the decision in ДВ. Nobody else models this, in Italy or in Bulgaria.

### 2.4 Defects: a declarative spec plus a proven-correct checker

This is the core upgrade. dvns-law proves `esito facts ref = .x` for each finding but never proves `esito` means anything. We separate the **specification** (an inductive `Prop`, readable by a lawyer with a glossary) from the **decision procedure**, and prove them equivalent once, for all inputs.

```lean
inductive DefectKind
  | dangling          -- target never existed at any time (typo, wrong act, phantom чл.)
  | repealed          -- target existed but is отменен at d
  | notYetInForce     -- target published but not in force at d
  | ksVoided | ksPartial
  | misdirected       -- target renumbered since the citing text was written; path now hits other content
  | actRepealed       -- whole cited act отменен (e.g. references to the repealed Закон за народната просвета)
  | orphanDelegation  -- secondary act whose statutory basis provision is repealed/changed at d
  | expiredDeadline   -- "в срок до 31.12.2019 г. … приема" still in force after the date with no fulfilment event
  | cycle             -- blanket referral chain ("по реда на чл. X") that returns to itself without a substantive rule
  deriving DecidableEq, Repr

/-- Declarative semantics: when is reference r defective on day d? -/
inductive Defect (c : Corpus) (r : Reference) (d : Day) : DefectKind → Prop
  | repealed  : (v : Version) → v ∈ c.lineage r.tgt → v.cause.isRepeal → v.inForce.from ≤ d →
                r.srcLive c d → Defect c r d .repealed
  | dangling  : (∀ v ∈ c.versions, v.unit ≠ r.tgt) → r.srcLive c d → Defect c r d .dangling
  -- … one constructor per kind

def check (c : Corpus) (r : Reference) (d : Day) : Verdict      -- fast, computable

theorem check_sound    : check c r d = .defect k → Defect c r d k
theorem check_complete : Defect c r d k → ∃ k', check c r d = .defect k' ∧ k'.subsumes k
theorem check_ok_iff   : check c r d = .ok ↔ ∀ k, ¬ Defect c r d k
```

Per-finding theorems then become cheap and meaningful: `check_sound` plus a `decide` on a **certificate**. The certificate contains only the facts the verdict depends on (the target's lineage and the citing version's liveness interval), not the whole corpus.

### 2.5 Blame: which ДВ issue broke the link

```lean
def firstBreak (c : Corpus) (r : Reference) : Option (Day × Cause)

theorem firstBreak_spec :
  firstBreak c r = some (d, e) →
    (∀ d' < d, r.srcLive c d' → check c r d' = .ok) ∧    -- healthy before
    (check c r d ≠ .ok) ∧                                 -- broken from d
    e.dv ∈ c.issues                                       -- and the culprit is a real ДВ issue
```

Every finding page shows "Счупено от ДВ, бр. 98 от 2019 г., § 14 от ЗИД на ДОПК" with the kernel proof that no earlier issue broke it. dvns-law only gives "broken at birth / broken during life".

### 2.6 Trust boundary and tiers

| Tier (bg / en) | Status mark (no color) | Requirements |
|---|---|---|
| **Доказано** / Proven | solid dot | (a) kernel-checked via `check_sound`; (b) every input fact is anchored to an **official** ДВ or КС byte span (sha256 + offsets); (c) the finding's extraction class has measured precision ≥ 98% (Wilson lower bound ≥ 95%) in **human** double-blind review |
| **Вероятно** / Probable | haloed dot | kernel-checked, but at least one fact is *derived* (from our consolidation, not read verbatim), or the class precision is below the threshold |
| **Сигнал** / Signal | ring | heuristic only, not in Lean: implicit references ("посочения закон"), likely-misdirected text, suspected cycles awaiting a certificate |

On every finding page, the boundary is spelled out:

> **Lean доказва:** при тези факти правилото дава „отменен“.
> **Lean не доказва:** че фактите са прочетени вярно. Тях проверяват източниците (линк към ДВ) и човешкият преглед (κ = …).
>
> **Lean proves:** given these facts, the rule returns "repealed".
> **Lean does not prove:** that the facts were read correctly. That is checked against the sources (link to ДВ) and by human review (κ = …).

**Validation improvements over dvns-law:**
1. **Human, independent review.** Two law-trained reviewers annotate each sample blind, and a third adjudicates. We report Cohen's κ per class. LLM agreement is never presented as validation.
2. **Oracle diffs.** Our reconstructed consolidations are diffed against the official consolidations that ministries publish (mjs.bg for НК, НПК, ГПК, АПК, ЗЗД; nra.bg for ДОПК, ЗДДС, ЗКПО). Every divergence is triaged.
3. **Reproducibility.** The scrapers, raw manifests and corpus are all in the repo. The `reproduce.yml` workflow rebuilds one act per night from raw bytes and fails if any finding changes.
4. **Property tests.** `hypothesis` generates random amendment sequences. The consolidation engine must commute with the kernel's `Timeline.at` on those generated corpora, which ties the Python engine to the Lean semantics.

### 2.7 Labyrinth metrics (defined, certified)

Let *G_d* be the reference graph on day *d* (nodes are in-force units, edges are resolved references). For a unit *u*:

- **Reach** `R_d(u)` = the set of acts reachable from *u*.
- **Depth** `D_d(u)` = the longest *shortest* path to any reachable unit (eccentricity in *G_d*). It is finite because we take the shortest path within each SCC condensation.
- **Rot exposure** `X_d(u)` = the number of defective references reachable from *u*. Reading *u* fully requires following them.
- **Labyrinth index**

  `Λ_d(u) = log₂(1 + |R_d(u)|) · (1 + D_d(u)) · (1 + X_d(u))^½`

  It is monotone in all three components, so the score is explainable.
- **Act health** (0–100)

  `H_d(A) = 100 · (1 − Σ_{findings f∈A} w(f.kind)·t(f.tier) / refs_d(A))`

  The weights `w` and `t` are published in `METHODOLOGY.md`.

The kernel does not compute closures for the whole corpus. Instead the pipeline emits **certificates**: a witness path for each depth lower bound, and a BFS-layer certificate for each upper bound. Lean checks those in `Metrics/Depth.lean`, with `depth_cert_sound` proved once. Leaderboard numbers are therefore also checked.

### 2.8 Build performance

- **One module per act** (`Corpus/<Act>/Facts.lean`, `Findings.lean`). Lake builds them in parallel, and `lake exe cache`-style artifact caching runs in CI.
- **Certificates over corpora.** Each finding theorem mentions only around 5–50 facts, so `decide +kernel` stays small.
- **Sorted `Array` with a proved binary search** replaces hand-balanced trees. The pipeline emits pre-sorted arrays, and a lemma `sorted_of_decide` checks the order once per module.
- **CI guards** (inherited from dvns-law): fail on `sorry`, `admit` or `native_decide`, and run an axiom audit that allows only `propext`, `Classical.choice` and `Quot.sound`. **New guards:** a per-module wall-clock budget and a memory cap of 4 GB.

---

## 3. Data pipeline

```
fetch ─► store ─► parse ─► amend ─► timeline ─► refs ─► resolve ─► certify ─► export
 │         │                  │                   │                   │
 │         └ sha256 manifest  └ consolidation     └ grammar + acronym └ lake build, verdicts
 └ parliament.bg API · ДВ (≤0.5 rps, cached forever) · constcourt.bg · lexifina CC0 seed (cross-check)
```

- **Join key.** parliament.bg `L_Act_dv_ID` = ДВ `idObj` → `materiali.faces` TOC → `showMaterialDV.jsp?idMat=` gives the canonical text. The issue PDF/RTF is archived alongside it.
- **Amendment grammar.** Typed operations are `Replace(unit, text)`, `ReplaceWords(unit, old, new, occurrence?)`, `Insert(after, unit, text)`, `Renumber(from, to)`, `Repeal(unit)`, `AppendWords`, `DeleteWords`, and `SetInForce(units, day)` (from the ЗР). Any § the grammar cannot parse is **quarantined**: the act version is marked `consolidation: partial`, and every finding that depends on it is capped at **Вероятно**. Failures are never silent.
- **Seed strategy.** For pre-2003 base texts that are not in the ДВ HTML archive, we start from the earliest official consolidation available (Wayback captures of the parliament.bg Constitution, or ministry texts). The provenance is stamped on that version, and every later version is rebuilt from ДВ. lexifina/bulgaria-law (CC0) gives an independent cross-check of the ДВ-material mapping.
- **Reference grammar.** It covers:
  - explicit paths ("чл. 12, ал. 3, т. 2, б. „в“ от Закона за …"), including ranges and enumerations ("чл. 5–8", "ал. 1 и 3");
  - acronyms, full names and historical names (renamed acts);
  - self-references ("този закон", "настоящия кодекс");
  - definitions ("по смисъла на § 1, т. 5 от ДР");
  - delegation clauses ("Министърът … издава наредба за …"), which link secondary acts to their basis;
  - deadlines ("в 6-месечен срок от влизането в сила на този закон").
- **Ethics and limits.**
  - Honor robots.txt.
  - Make no lex.bg requests at all.
  - Use a fixed, generic User-Agent with a project URL.
  - Never re-fetch: every request is cached immutably.
  - Exclude person-naming individual acts for GDPR reasons.

---

## 4. Web experience

The design language is Alethia Labs': grayscale OKLCH ink, hairline borders, tight radii (2–6px), Geist / Geist Mono with **Cyrillic subsets loaded locally** (see RESEARCH.md §1), the blueprint grid in the hero only, status by dot shape plus a mono label, light by default with dark as a full equal. Footer and about page credit the maker and carry the partner's `[·] Alethia Labs` lockup: "Борислав Борисов в партньорство с Alethia Labs". The project wordmark is **Мъртви членове** set in Geist, with the eyebrow `КЪДЕ ВОДИ ЗАКОНЪТ?` in tracked mono.

### Routes (bg default; `/en/...` mirror via next-intl)

| Route | Screen |
|---|---|
| `/` | Hero figure ("**N** доказано мъртви препратки в **18** акта"), the leaderboard top 5, the latest breaks by ДВ issue |
| `/aktove` | **Act Health Leaderboard**: sortable table of H, findings by tier, Λ median/p90, latest ДВ, consolidation completeness. Columns use mono numerals |
| `/akt/[slug]` | Act page: structure tree, health breakdown, and an **amendment timeline strip** listing every ДВ issue that touched the act |
| `/akt/[slug]/[...path]` | **Proof Inspector**. Left: the provision text as of the scrubbed day, with references underlined (solid = ok, dashed = defective, dotted = signal). Right: the Lean theorem, the certificate facts, each fact's ДВ anchor (deep link to `showMaterialDV.jsp?idMat=` plus quoted span), `#print axioms` output, and the trust-boundary box |
| `/labirint` | **Citation Labyrinth Graph**: WebGL (sigma.js + graphology), grayscale. Nodes are sized by in-degree and labeled with act acronyms; defective edges are dashed, cycles are outlined. Focus mode shows the reach set and depth rings from one provision |
| `?den=YYYY-MM-DD` (global) | **Time-Travel ДВ Scrubber**: a bottom-docked scrubber over ДВ issues that snaps to issues touching the current act. Scrubbing rewrites text, graph and findings to `Timeline.at d` |
| `/nahodka/[id]` | Citable finding permalink: verdict, tier, blame ("счупено от ДВ, бр. …"), proof, source anchors, copyable citation and JSON |
| `/metodologia` | Methodology, trust boundary, review κ, formulas (velite MDX) |
| `/danni` | Downloads: JSONL, Parquet and SQLite releases, Lean sources, API notes |
| `/za-proekta` | About, open source, the maker and the Alethia Labs partner credit |
| `/pregled` | Legal review form (see §4.1) |
| `/za-ai` | How to use the data from AI assistants: MCP endpoint, llms.txt, API (see §4.2) |

**Rendering.** All pages are statically generated from `data/` at build time, with ISR on re-ingest. Search runs client-side with a prebuilt index (Pagefind; it supports Cyrillic stemming poorly, so we add an Orama index with a Bulgarian stemmer if needed). There is no runtime DB for the slice. Deployment is a container on Azure Container Apps (resource group `koigonapisa`, Germany West Central), built and smoke-tested by `deploy-azure.yml` on every push to main, at zakon.alethialabs.io until koigonapisa.bg is bought (#79, #102).

### 4.1 Legal review channel ("Провери като юрист")

Lean checks the reasoning. Law-trained readers check the reading. The two together make a finding **Доказано**. Every finding, provision and act page carries a **„Оспори / потвърди“** (dispute / confirm) action, and `/pregled` has a general form.

- **Fields:**
  - verdict: `confirm` | `dispute` | `unclear`
  - the finding or provision id (pre-filled)
  - legal reasoning (required)
  - sources (optional)
  - name and professional role (optional; e.g. адвокат, съдия, юрисконсулт, академик)
  - email (optional, never published)
- **Transport.** A server action files a **public GitHub issue** in `alethialabs-io/murtvichlenove`, labeled `legal-review` plus `confirm`, `dispute` or `unclear`. The issue includes the finding JSON, so the review trail is public and auditable. The email, when given, goes privately to the team through Amazon SES (the existing Alethia Labs mail stack). It is never written to the issue.
- **Abuse.** A honeypot field, a per-IP rate limit and a length cap. A bot check (e.g. Cloudflare Turnstile, which is invisible to most visitors) can be added once traffic justifies it.
- **Feedback into the methodology.** Adjudicated reviews feed `review/`. Each class's precision and κ, and therefore which findings may be shown as Доказано, are computed from these reviews and published on `/metodologia`.

### 4.2 AI-readiness: built for readers who are machines

Most people will meet these findings through an assistant, not the site. We make that path first-class and **carry the trust boundary with the data**, so an AI quoting us quotes the caveat too.

| Surface | Path | Content |
|---|---|---|
| llms.txt | `/llms.txt`, `/llms-full.txt` | Project summary, methodology in brief, tier definitions, links to every act and to the API. The full variant inlines all findings as Markdown |
| Markdown twins | `/akt/zzd.md`, `/akt/zzd/chl-45/al-2.md`, `/nahodka/{id}.md` | Every HTML page has a plain-Markdown twin, advertised with `<link rel="alternate" type="text/markdown">` |
| JSON API | `/api/v1/index.json`, `/api/v1/acts/{slug}.json`, `/api/v1/findings/{id}.json`, `/api/v1/graph.json`, `/api/openapi.json` | Static, CDN-cached, the same schema as `packages/schema` |
| **MCP server** | `/mcp` (Streamable HTTP) | Tools: `search`, `get_act`, `get_provision(act, path, date?)`, `resolve_citation("чл. 45, ал. 2 от ЗЗД", date?)`, `list_findings(filters)`, `get_finding(id)` (with proof, anchors and trust boundary). Read-only, no auth |
| Structured data | JSON-LD on every page | schema.org `Legislation` (`legislationIdentifier`, `legislationDate`, `legislationChanges`, `legislationJurisdiction: BG`) and `Dataset` for downloads |
| Crawling | `/robots.txt`, `/sitemap.xml` | All crawlers allowed, AI crawlers included. The data is public domain or CC0 |
| "Копирай за AI" | Button on every finding | Copies a self-contained Markdown block: claim, tier, trust boundary, sources and permalink |

**Accessibility.** Status is never conveyed by color alone (the brand already enforces this). Keyboard scrubbing: `←/→` moves one issue, `Shift` moves a year. `prefers-reduced-motion` is honored. The graph has a parallel accessible table view.

---

## 5. Vertical slice: 20 acts

Chosen to exercise every defect class:
- dense cross-referencing (the procedural codes);
- heavy amendment churn (the tax laws);
- КС rulings (НК, НПК, ЗСВ, Изборен-adjacent rules);
- delegation (two правилници to test orphan detection).

| # | Act | Why |
|---|---|---|
| 1 | Конституция на Република България | Apex; few amendments; КС interpretative base |
| 2 | ЗНА: Закон за нормативните актове | Defines in-force and delegation rules we encode |
| 3 | ЗЗД | Old (1950), stable; long-lived references |
| 4 | ТЗ | Heavy amendments, renumbering, many §-zones |
| 5 | ГПК | Procedural cross-references |
| 6 | НК | КС partial invalidations; ministry consolidation as oracle |
| 7 | НПК | Dense cross-refs to НК; КС rulings |
| 8 | КТ | Long history (1986), heavy amendment |
| 9 | АПК | Cited by hundreds of acts (appeal clauses) |
| 10 | ДОПК | Tax procedure; annual ЗИД churn |
| 11 | ЗДДС | Highest churn; deferred in-force provisions (EU deadlines) |
| 12 | ЗКПО | Tax; deep §-definition references |
| 13 | ЗДФЛ | Tax; pairs with ЗКПО |
| 14 | ЗОП | Rewritten 2016; references to the repealed predecessor |
| 15 | ЗУТ | Deadlines, delegations, municipal regimes |
| 16 | КСО | Social security; dense internal refs |
| 17 | ЗСВ | Judicial power; КС rulings |
| 18 | СК (Семеен кодекс) | Moderate control case |
| 19 | ППЗДДС (Правилник за прилагане на ЗДДС) | Secondary act: orphan-delegation test |
| 20 | ППЗОП (Правилник за прилагане на ЗОП) | Secondary act: orphan-delegation test |

**Slice exit criteria:**
- All 20 are consolidated from ДВ, with oracle diff ≤ 0.5% of units divergent (each divergence explained).
- `lake build` is green in CI under 20 minutes at ≤ 4 GB.
- Each defect class has ≥ 1 kernel-proved real example, or a documented absence.
- 400-unit human double-blind review is done, with κ reported.
- The web app is live with all five flagship screens.

## 6. Milestones

| M | Deliverable |
|---|---|
| M0 | Repo, licenses, CI skeleton (`kernel.yml` with guards, `pipeline.yml`, `web.yml`, `reuse.yml`), schema package |
| M1 | Kernel core: Path/Timeline/Defect spec, `check`, **soundness and completeness proofs**, blame, hand fixtures |
| M2 | Sources and store: parliament.bg API, ДВ TOC/material/PDF fetchers, constcourt index, manifests |
| M3 | Parse and amend: structural AST, amendment grammar, consolidation engine, oracle diffs for НК/ГПК/ДОПК |
| M4 | Refs, resolve and certify: reference grammar, findings, Lean emission, depth certificates |
| M5 | Web: leaderboard, act page, proof inspector, scrubber, labyrinth graph (bg + en) |
| M6 | Human review round, METHODOLOGY.md, public launch of the 20-act slice |
| M7+ | Scale to all laws (about 400 in force), then codes of secondary legislation, then historical ДВ back-fill |

## 7. Open decisions for review

1. **Domain and spelling.** The repo is `alethialabs-io/murtvichlenove` and the proposed domain is `murtvichlenove.bg`. The message said "murtvichelnove". We read it as мъртви членове → *murtvi-chlenove*. Please confirm.
2. **Licensing split** (AGPL web, Apache-2.0 engine, CC0 data). Alternative: AGPL everywhere, like the other Alethia repos.
3. **Pipeline language.** Python (recommended) or TypeScript, to keep a single toolchain.
4. **Human reviewers.** Who are the 2–3 law-trained reviewers for κ? This determines when "Доказано" can be used publicly.
5. **ЗНА provisions to encode** for in-force and delegation. These need confirmation by a lawyer against the current text before M1 closes.
6. **Branding weight.** "Мъртви членове · Изградено от Alethia Labs" (product-first, recommended), or an Alethia Labs-first lockup.
