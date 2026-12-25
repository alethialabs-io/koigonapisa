<!--
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: CC0-1.0
-->

# Phase 1: Research findings

Research date: 2026-12-10. Everything below was read from public sources. No third-party code was run.

## 1. Design system and stack: alethialabs.io

The design system follows the Alethia Labs production code: `alethialabs-io/web` together with the npm packages `@alethialabs/brand` 0.5.6 and `@alethialabs/ui` 0.6.1. The original brief named tovr.eu, but Alethia's language was itself derived from tovr.eu's monochrome aesthetic, so the lineage holds.

| Concern | Production alethialabs.io | Consequence for Мъртви членове |
|---|---|---|
| Framework | Next.js 16.5, App Router, React 19.3, Turbopack | Same |
| Styling | Tailwind CSS v4, `tw-animate-css`, `@repo/brand/tokens.css` | Import `@alethialabs/brand/tokens.css` directly |
| Components | `@alethialabs/ui` (shadcn new-york lineage, Radix), `sonner` | Same |
| i18n | `next-intl` 4, locale-aware metadata | Bulgarian is the primary locale (`bg`) and English (`en`) is the toggle |
| Theme | `next-themes`, `defaultTheme="light"`, `enableSystem` | Same: light by default, dark fully supported |
| Content | `velite` (MDX/content collections) | Methodology and docs pages |
| Tests | Vitest 4 | Same, plus Playwright for UI |
| Monorepo | pnpm 9 workspaces, Node ≥ 22 | Same |
| License | AGPL-3.0-only (brand and ui packages too) | The web app **must** be AGPL-3.0-only |

**Tokens**, from `@alethialabs/brand/dist/tokens.css`:
- **Ink ramp.** Zero-chroma OKLCH, `--gray-0` (`oklch(1 0 0)`) through `--gray-1100` (`oklch(0.108 0 0)`), 19 steps.
- **Light theme.** Background `--gray-50`, border `--gray-200`.
- **Dark theme.** Background `--gray-1050`, border `oklch(1 0 0 / .10)`.
- **Radii.** Tight: `xs 0 · sm 2 · md 3 · lg 4 · xl 6px`.
- **Display ladder.** `--text-display-lg 56 · md 40 · sm 30 · xs 24px`.
- **Fonts.** `--font-sans` and `--font-display` are Geist, `--font-mono` is Geist Mono, and `--font-grotesk` is Space Grotesk, which is used for the lockup.

**Brand rules:**
- Grayscale only.
- Status is shown by dot shape plus a mono label, never by hue.
- Hairline borders, whisper shadows, and a blueprint grid as the only motif.
- Mono UPPERCASE eyebrow labels.
- Sentence case everywhere else. No emoji.
- The mark is `[·]`.

> **Cyrillic gap (blocking for a Bulgarian UI).** `@alethialabs/brand` ships only the **latin** subsets of its fonts (`src/fonts.ts`). Google Fonts publishes Geist and Geist Mono with `cyrillic` and `cyrillic-ext`, but **Space Grotesk has no Cyrillic at all**.
>
> Decisions:
> 1. Load Geist and Geist Mono with `subsets: ["latin", "cyrillic", "cyrillic-ext"]` in this app, overriding the brand font variables.
> 2. Set all Bulgarian display type in Geist. Use Space Grotesk only for the Latin "Alethia Labs" lockup.
> 3. Upstream the cyrillic subsets to `@alethialabs/brand` as a follow-up.

## 2. Reference implementation: dg996/dvns-law (Italy)

> **Superseded on 2026-12-14** by [PEERS.md](PEERS.md), which covers dvns-law v2 and its audit, plus the Canadian, US, Dutch, EU and UK Lean projects, with comparable rates. The snapshot below is kept as read on 2026-12-10.

Read at HEAD `14ce7ca`. The relevant methodology lives in `METODO.md` and `/studi/dvns-law/report`. The site's `/metodologia` page is generic.

**Stack:**
- Lean 4.36.0 with core only (no Mathlib) and four Lake libraries.
- About 60 Python scripts that generate `.lean` literals.
- Frontend: Next.js on Vercel.
- CI greps out `sorry|admit|native_decide`, runs an axiom audit (only `propext`, `Classical.choice`, `Quot.sound`), and needs **16 GB of swap and `LEAN_NUM_THREADS=1`**.

**Model:**
- `Desig := Nat`, encoded as `num*100+suffix`, so 14-quater becomes 1404.
- Acts, articles and commi are hand-balanced BSTs (`DTree`/`ATree`).
- `Rinvio { id, art, comma }`.
- `Esito` has the values `ok | attoAbrogato | articoloInesistente | articoloAbrogato | commaInesistente | commaAbrogato | nonVerificabile`.
- Time is `Giorno := Nat` (yyyymmdd) with one repeal date per unit. `esitoAl` derives `natoRotto` and `rottoInVita` from it.

**Proofs.** There are 1,658 ground theorems, each `by decide +kernel`, of the form `esitoAl ⟨facts⟩ ⟨ref⟩ = .articoloGiaAbrogato`. There are **no general theorems**: no soundness or completeness of `esito` against a specification.

**Tiers:**
- **Certo.** Proved in Lean, re-checked against the official text, and in a class with 100% hand-checked precision.
- **Probabile.** Proved, but there is a qualifier: original text only, an allegato, unnumbered commi, citing text newer than the target, or a class precision below 100%.
- Current counts: 1,054 certo and 604 probabile.

**Depth metrics.** BFS over (act, article) to depth 50, on a 4,000-article sample. Direct citations: median 1, p90 5. Within 2 hops: p90 14, p99 590. There is no composite score.

**Validation.** 238 hand-read precision checks. A 400-comma double read was done by *the same AI agent* (κ 0.82/0.72). Independent LLM re-reads reached only Fleiss κ 0.51/0.43.

**License.** Code MIT, data CC BY 4.0.

**Weaknesses we target:**
1. The proofs only certify "the rule applied to the facts as read", and the rule itself is never specified independently.
2. There are no amendment versions, renumbering, entry-into-force or effect dates, or suspensions.
3. Partial repeal is a flag, not a model.
4. There are **no Constitutional Court annulments**.
5. Implicit references are not handled.
6. The scraper and corpus are not in the repo, so results cannot be reproduced.
7. Monolithic kernel builds need heroic resources.
8. The designation encoding breaks on edge cases.
9. Validation relies on self-agreement of one model.

## 3. Existing Bulgarian tools

| Repo | What it is | Source | Granularity | History | License | Use |
|---|---|---|---|---|---|---|
| `lexifina/bulgaria-law` | Law as git history: one commit per in-force date, act as author, `badeshte` branch for future law | parliament.bg, dv.parliament.bg, ministry consolidations (mjs.bg, nra.bg…), Wayback | One file per чл.; ал./т. one per line | Real history only for the Constitution; about 17.4k acts as promulgated, 2003–2026 | **CC0** (texts: ЗАПСП чл. 4) | **Seed and cross-check.** Adopt the `corpus.json` contract ideas and the dv-material ids |
| `lexifina/global-law` | Meta-repo of country submodules, `law.py` point-in-time tool | n/a | n/a | n/a | CC0 | Schema inspiration only |
| `Ansvar-Systems/Bulgarian-law-mcp` | MCP server, SQLite FTS5 | parliament.bg API only | чл. regex; ал./т./б. not split | None. 1,997 as-adopted acts, mostly ЗИД | Apache-2.0 code | Reuse the endpoint map; not the data |
| `vlados/lawdiff` | Laravel diffing app, full чл.→ал.→т.→б. tree, ЗИД target regexes | **APIS (commercial)**, via a municipal-portal backend with spoofed headers | Best of the four | Daily snapshots, not per ДВ issue | **No license** (all rights reserved) | **Do not reuse** code or data. Ideas only |

No open project rebuilds **point-in-time consolidated texts from the official amending acts**. That is the gap, and it is also a prerequisite for honest temporal verification.

## 4. Official primary sources (verified endpoints)

| Source | Endpoints | Format | Notes | Role |
|---|---|---|---|---|
| **parliament.bg API** | `POST /api/v1/fn-acts/1` (adopted laws, body `{}` or `{"A_ns_id":{"id":N},"search":1}`), `GET /api/v1/act/{id}`, `GET /api/v1/fn-assembly/bg`, `POST /api/v1/fn-bills`, `GET /api/v1/bill/{id}`; RSS `/feed/laws` | JSON; adopted text is Word-HTML in `L_ActL_final_body` | robots allows all. **`L_Act_dv_ID` = the ДВ issue `idObj`**, a deterministic join | Legislative events, adoption dates, ДВ issue link |
| **Държавен вестник** | `/DVWeb/materiali.faces?idObj={issue}` (TOC), `/DVWeb/showMaterialDV.jsp?idMat={id}` (one act, Word-HTML with the `обн./изм.` line), `fileUploadShowing.jsp?idFileAtt=` (issue PDF/RTF), RSS `rss_newspaper.jsp` | HTML, PDF, RTF | No API. JSF quirks, sparse ids, F5 WAF → ≤ 0.5 req/s | **Canonical text** of every promulgated act and amendment |
| **constcourt.bg** | `/bg/search-acts` (all 952 acts, each with its **"Диспозитив"**), `/bg/act-{id}`, `/bg/case-{id}`, `/bg/contested-acts` | HTML | robots disallows only `/control/` | Rulings. Struck units are parsed from the диспозитив; the effect date comes from ДВ promulgation (Конст. чл. 151, ал. 2) |
| **lex.bg** | `/laws/ldoc/{id}` | HTML | **robots.txt disallows all generic crawlers.** Consolidations are protected by the sui generis database right (ЗАПСП гл. XIIа) | **Not ingested.** Manual QA spot-checks by people only |
| **data.egov.bg** | Custom Laravel API `POST /api/listDatasets` … `getResourceData` | JSON | Returns 403 to non-browser clients; no normative-acts dataset confirmed | Not used |
| strategy.bg | Public consultations | HTML | 403 to non-browser clients | Out of scope (drafts) |
| ELI | No evidence Bulgaria issues ELI URIs | n/a | n/a | We mint our own stable URIs |

**Legal basis.** ЗАПСП чл. 4, т. 1 excludes normative and individual acts of state bodies, and their official translations, from copyright. Statutes and КС decisions are therefore free to reuse. Two risks remain:
- **Database rights.** Commercial consolidations (lex.bg, APIS, Ciela) carry database rights. We neither ingest nor imitate their annotation layer.
- **GDPR.** Acts that name private individuals (appointments, decorations, citizenships) are excluded.

## 5. Bulgarian statutory nuances that shape the model

- **Hierarchy.** Акт → Част → Дял → Глава → Раздел → Член → Алинея → Точка → Буква. Supplementary provisions are numbered `§` in zones: Допълнителни разпоредби (ДР), Преходни разпоредби (ПР), Заключителни разпоредби (ЗР), or combined ПЗР. **An amending act (ЗИД) has its own §-numbered body.** Its ПЗР often contain substantive transitional rules that live outside the consolidated base act.
- **Insertions** use Cyrillic letter suffixes: чл. 12а, чл. 12б, ал. 1а, т. 3а. These are sometimes stacked (чл. 70а¹ is rare, but present in older acts).
- **Amendment idioms** (ЗНА; УП № 883 for legislative technique): "Член X се изменя така:", "В чл. X, ал. 2 думите „…“ се заменят с „…“", "Създава се нова ал. 3:", "Досегашната ал. 3 става ал. 4", "Член X се отменя." These are machine-parsable with a grammar, not just regexes.
- **Inline markers.** Consolidations carry `(Изм. - ДВ, бр. 12 от 2020 г.)`, `(Отм. …)`, `(Доп. …)`, `(Нова …)`, `(Обявен за противоконституционен с Решение № … на КС …)`. These are commercial editorial notes; **we compute them ourselves**.
- **Entry into force.** The default is 3 days after promulgation (ЗНА чл. 40, ал. 1). Deviations are stated in ЗР ("влиза в сила от 1 януари 2027 г.", "… от деня на обнародването", "§ 5 влиза в сила от…"). This gives **per-provision** in-force dates and deferred provisions.
- **КС rulings** take effect 3 days after promulgation of the decision. They may strike a whole act, a unit, or **a phrase** ("думите „…“ в чл. X").
- **Delegation.** Secondary acts (Правилник, Наредба, Постановление на МС) must name their statutory basis. When the parent provision is repealed or changed, the secondary act may lose its basis. ЗНА governs subordinate acts; the exact provisions we encode (чл. 7, чл. 12–13) are to be confirmed against the current ЗНА text in Phase 3.
- **References** use acronyms (ЗЗД, ТЗ, КТ, НК, НПК, ГПК, ДОПК, ЗДДС, ЗКПО, ЗОП, ЗУТ, АПК, ЗНА…), full names ("Закона за задълженията и договорите"), and self-reference ("този закон", "настоящия кодекс"). They also cite ДР definitions ("по смисъла на § 1, т. 5 от допълнителните разпоредби") and blanket chains ("по реда на чл. X").
