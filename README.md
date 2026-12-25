<!--
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: CC0-1.0
-->

# koigonapisa.bg · Къде води законът?

**Проверяваме всяка препратка в българското законодателство.** Кой член сочи към отменена,
несъществуваща или обявена за противоконституционна разпоредба, от кога, и кой брой на
Държавен вестник я е счупил. Текстовете възстановяваме само от официалния ДВ, а всяка находка
е проверена от ядрото на Lean 4.

**We check every cross-reference in Bulgarian law.** For each one we show which article points
to a repealed, non-existent or unconstitutional provision, since when, and which issue of the
official gazette (Държавен вестник) broke it. Texts are rebuilt only from the official gazette,
and the Lean 4 kernel checks every finding.

<!-- stats: update with each data release -->
| Актове / Acts | Препратки / References | Неработещи препратки / Broken references | Медиана откога не работят / Median time broken | Над 10 години / Broken over 10 years |
|---:|---:|---:|---:|---:|
| **49** | **62 542** | **190** in 38 acts | **7,5** years | **81** (oldest 25,5 years) |

Data as of 19.12.2026. The 190 are „Вероятно“: kernel-checked, but not yet confirmed by a lawyer.
Another 106 references are „За проверка“ and are not counted.
These are the 49 acts we rebuild and check by hand. Another **291 laws in force** and **35 implementing regulations** (правилници за прилагане) are built automatically from ДВ (99 876 references). Of their findings, 438 were checked against ДВ by AI and are „Вероятно“, and 206 stay „За проверка“ ([docs/SCALE.md](docs/SCALE.md), [docs/research-regulations.md](docs/research-regulations.md)). Site: **[koigonapisa.bg](https://koigonapisa.bg)**.

## Why it matters

**LLMs make up Bulgarian law.** We asked Claude Opus 5.5 about 174 citations: real, repealed,
voided by the Constitutional Court, and invented.

| | Accuracy | Invented provisions called real | Repealed ones called in force | Voided ones recognised |
|---|---|---|---|---|
| Opus 5.5 alone | 36% | 38 of 56 | 49 of 49 | 0 of 13 |
| Opus 5.5 + our `check_citation` tool | **100%** | 0 | 0 | 13 of 13 |

Method, eval set and raw answers: [`apps/web/bench/`](apps/web/bench/results.md).

## Use it

| You are | Start here |
|---|---|
| **Fined?** (наказателно постановление, фиш) | [`/proveri/np`](https://koigonapisa.bg/proveri/np): paste the decree, and we check every provision it cites on the day of the violation. The text stays in your browser. |
| **A lawyer, journalist or MP** | Findings with ДВ evidence on [`/pregled`](https://koigonapisa.bg/pregled). A cleanup list per parliamentary committee: `GET /api/v1/digest?committee=<id>`. |
| **Building legal AI** | An MCP server at `https://koigonapisa.bg/mcp` (no key). Add it to any MCP client: `{"mcpServers":{"koigonapisa":{"url":"https://koigonapisa.bg/mcp"}}}`. REST and OpenAPI: [`docs/USING.md`](docs/USING.md). |
| **Working with data** | Versioned releases (JSON, SQLite, SHA256SUMS) under [Releases](../../releases), CC0. Dataset card: [`docs/DATASET.md`](docs/DATASET.md). |
| **Tracking a bill** | `murtvi blast <bill id> --slug <act>`: which references a draft bill on parliament.bg would break. See [`docs/BLAST-RADIUS.md`](docs/BLAST-RADIUS.md). |
| **Contributing** | [`CONTRIBUTING.md`](CONTRIBUTING.md). Found a wrong finding? [Report it](../../issues/new?template=wrong-finding.yml): every correction is logged publicly at [`/popravki`](https://koigonapisa.bg/popravki). |

## How it works

```
Държавен вестник, parliament.bg, constcourt.bg       official sources only, every fetch hashed
        │  pipeline/ (Python)
        ▼
every act rebuilt point in time from its amending laws    data/registry/consolidation.yaml
references extracted and resolved on every day            „чл. 6, ал. 1 от ЗДвП“ → unit
        │  kernel/ (Lean 4)
        ▼
one theorem per finding, checked by the kernel            no sorry, standard axioms only
        │  data/export/ (CC0 JSON)
        ▼
apps/web/ (Next.js)   site · REST API · MCP server · fine checker
```

**It stays current.** Every morning a watcher on GitHub Actions reads the new ДВ issue. When a
law amends an act of the corpus, it adds the law to the act's recipe, rebuilds and re-certifies
the act, and opens a pull request that says which findings appeared or healed. A person checks it
against the ДВ before it is merged ([`watch-dv.yml`](.github/workflows/watch-dv.yml)).

**Lean proves the rule; the pipeline proves the reading.** Every finding says which part rests on
which, with the ДВ material it came from. Method: [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md).

## Repository

| Path | What | License |
|---|---|---|
| [`apps/web`](apps/web) | Site, API, MCP server, fine checker, benchmark | AGPL-3.0-only |
| [`pipeline`](pipeline) | Fetch, rebuild, extract, judge, certify (`murtvi` CLI) | Apache-2.0 |
| [`kernel`](kernel) | Lean 4 semantics and proofs | Apache-2.0 |
| [`packages/schema`](packages/schema) | JSON Schema of the export | Apache-2.0 |
| [`data`](data) | Registry, recipes, fetch manifests, the export | CC0-1.0 |
| [`docs`](docs) | Method, dataset card, design notes ([index](docs/README.md)) | CC0-1.0 |

The text of Bulgarian normative acts is not subject to copyright (ЗАПСП чл. 4, т. 1).
[REUSE](https://reuse.software) compliant: see [`REUSE.toml`](REUSE.toml).

## Quick start (developers)

```sh
pnpm install && pnpm --filter web dev        # site on http://localhost:3020, reads data/export
cd pipeline && uv sync && uv run pytest -q   # pipeline tests
uv run murtvi blast 167643 --slug zdvp       # a live bill against the corpus
```

Heavy jobs (Lean certification, production builds, Lighthouse) run on GitHub Actions, not on
your laptop: see [`CONTRIBUTING.md`](CONTRIBUTING.md#heavy-jobs).

## Cite

See [`CITATION.cff`](CITATION.cff), or use GitHub's "Cite this repository" button.

---

Made by **Borislav Borisov**, in partnership with [Alethia Labs](https://alethialabs.io) (hosting and support).

Contact: inquiry@koigonapisa.bg · personal data: privacy@koigonapisa.bg · security: security@koigonapisa.bg ([`SECURITY.md`](SECURITY.md)).
