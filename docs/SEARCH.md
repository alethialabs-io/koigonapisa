<!--
SPDX-FileCopyrightText: 2026 Borislav Borisov
SPDX-License-Identifier: CC0-1.0
-->

# Search

One engine answers the home search bar, the ⌘K palette, the results page `/tarsene` and the API
`/api/v1/search`; the MCP `search` tool uses its citation and full-text part. It is our own code (`apps/web/lib/search*.ts`), runs
in the site's one Node process, keeps the index on disk and needs no service, no dependency and no
spend.

## What a query gets

One call, four groups (`lib/search-engine.ts`):

| Group | What | Examples |
|---|---|---|
| `jump` and `provisions` | the provision a citation names, typed in any order and spelling; then its parts, or the articles that share its number | „чл. 189з ЗДвП“, „189з здвп“, „ЗДвП 189з ал. 2“, „здвп чл 189з, ал 2, т 1“, „§ 5 ПЗР ЗППЦК“, „ЗППЦК § 5 ПЗР“, „chl 45 zzd“, „чл. 45 от Закона за задълженията и договорите“ |
| `acts` | by abbreviation, slug, title words (each a prefix), nickname; with a typo; in Latin letters | „ЗДвП“, „здвп“, „zdvp“, „ЗДПВ“, „закон за движ по път“, „кодекса на труда“, „трудовия кодекс“, „zakon za dvizhenieto“ |
| `findings` | the problem named by its id; the problems of the cited provision or of the act asked for; those whose explanation has the words | „189з здвп“, „ЗДвП“ |
| `hits` | full text of every version of every provision, ranked, with highlighted snippets | „наказателно постановление“, „nakazatelno postanovlenie“, „обжалвне“ (typo), „ЗДвП глоба“ (only in ЗДвП) |

Also: `understood` (the query transliterated from Latin letters), `suggestion` („Може би …?“, when
a word matched only with a typo), `within` (the act a query was limited to because it started or
ended with the act's abbreviation), `top` (`jump` or `act`: what Enter opens straight away).

- **Citations** (`lib/search-cite.ts`) are rewritten into the form the strict parser
  (`lib/legal/citation.ts`) reads, then checked against the act's units: when the act has no such
  provision the jump goes to the closest one above it, with `exact: false`. A § without its zone
  finds the one § the act has under that number. The act words go through the act matcher, so
  nicknames and typos work in citations too. `/tarsene` redirects an exact citation to the
  provision.
- **Normalisation** (`lib/search-text.ts`): lower case, accents off („ѝ“ → „и“; „й“ stays), the
  Cyrillic look-alikes the ДВ prints inside Latin words, and Latin → Cyrillic by the streamlined
  system read backwards plus the usual informal spellings („j“ ж, „4“ ч, „w“ в, „y“ ъ or й).
  A Latin word is searched both as written (Latin terms in the texts: „IBAN“) and transliterated.
- **Stemming**: Savoy's light stemmer for Bulgarian (articles, plurals, final vowels, the mobile
  ъ/е), unchanged from #43, applied to the texts and to the query.
- **Typos**: a word with no exact term gets the terms within its edit distance (Damerau, one typo
  up to 7 letters, two above; transliteration pairs а/ъ, у/ъ, ж/й, и/й cost nothing), searched
  in buckets by first and by second letter, so a typo in either is found.
- **As you type** (`mode=instant`): the last word also matches every term it starts (the 12
  commonest).
- **Ranking**: BM25 (k1 1.2, b 0.75) over stemmed terms, heading words weighing three times, a
  completed or corrected term weighing less than an exact one; every word must match, and when
  nothing has every word the hits with most of them come first, marked `partial`. The first 60 are
  re-ranked on the text: words in force today first (a hit only in an earlier version ×0.7), the
  words side by side ×1.5. Acts: abbreviation exactly (100), slug, abbreviation prefix, one typo
  (88), abbreviation among a few words (86), then title or nickname words (50–80); curated before
  automatic on a tie.

## The index

Built by the site, not by the export, in the one pass over the acts that writes the data layer's
cache (`lib/data.ts`, docs/RENDERING.md): `next build` writes it into `MURTVI_CACHE_DIR`, and the
Dockerfile ships that directory in the image, so a new container answers its first query without
reading an act. Files (`lib/search-disk.ts`): `terms.json` (the sorted vocabulary, each term's
postings range, document count and commonest written form), `postings.bin` (doc id, weight
pairs), `lengths.bin`, `docs.bin` + `offsets.bin` (what a hit shows, every text it had) and
`units/<act>.json` (each act's units in document order, for citations).

In memory: the term dictionary and vocabulary, document lengths and offsets, a 24 MB LRU of
postings and a 256-entry LRU of ranked lists (so the next page and the same query typed again are
free). Texts are read from disk for the hits shown.

## Engine choice

The constraints: one Azure Container App with 1 vCPU and 2 GiB, Node with a 1 GiB heap that the
page cache and the act LRU already share, the web-memory budget (docs/RENDERING.md), ~356 acts and
~280 000 provisions with every historical version, the index built in CI and shipped in the image,
no service and no spend. And the quality bar above: Bulgarian stemming, citations, transliteration,
typos.

Measured by `.github/workflows/search-bench.yml` (`apps/web/bench/search-engines.ts`): every
engine gets the same documents (every searchable unit, the stemmed text of all its versions), the
same queries (the golden set's 61 at the time, the last word completed as in a search box) and a V8 heap limit; GitHub Actions runner, 24 December 2026.

| Engine | heap limit | build | index | heap after GC | peak RSS | p50 | p95 | queries answered |
|---|---|---|---|---|---|---|---|---|
| **ours** (on disk) | 256 MB | 23 s | 272 MB on disk (texts included) | **27 MB** | 490 MB | 3.0 ms | 9.7 ms | **54/61** |
| ours | 1 GB | 23 s | 272 MB | 38 MB | 524 MB | 2.7 ms | 9.6 ms | 54/61 |
| SQLite FTS5 (`node:sqlite`) | 1 GB | 30 s | 169 MB (no texts to show) | 10 MB | 393 MB | 0.09 ms | 12 ms | 26/61 |
| MiniSearch 7 | 1 GB | 36 s | 63 MB serialised | 455 MB | 1 199 MB | 11 ms | 544 ms | 36/61 |
| Orama 3 | 1 GB | – | – | out of memory | – | – | – | – |
| Orama 3 | 6 GB | 49 s | 416 MB serialised | 1 547 MB | 2 807 MB | 60 ms | 71 s | 53/61 |
| FlexSearch 0.7 | 1 GB | 38 s | 169 MB exported | 593 MB | 1 622 MB | 0.3 ms | 63 ms | 44/61 |

289 213 documents (every searchable unit of 356 acts). Peak RSS includes reading the export's
acts, which every engine does once. „Queries answered“ counts golden queries with at least one
result; the others are citations and act names, which only ours reads — FTS5, MiniSearch and
FlexSearch get the same stemmed words and still miss the typos and Latin spellings. Run
[51490686476](https://github.com/alethialabs-io/koigonapisa/actions/runs/51490686476); an earlier run on a
faster runner ([51487096856](https://github.com/alethialabs-io/koigonapisa/actions/runs/51487096856)) gave the same order with every time about a third lower (ours: build 13 s, p95 5.8 ms).

- **Ours** (`lib/search-disk.ts`): the inverted index the site already had (#137), extended. On
  disk, so the heap holds only the dictionary; the build is part of the data layer's one pass.
- **SQLite FTS5** (`node:sqlite`, built into Node 24, no package): on disk too and the fastest
  per query, but it has no Bulgarian stemmer (we would feed it pre-stemmed text, as here), no typo
  tolerance (spellfix1 is not in Node's build), no transliteration, and `snippet()` would highlight
  the stemmed text, not the text people read. Everything that makes search good here would still
  be our code around it, plus a second store of the texts and an experimental Node API.
- **MiniSearch, Orama, FlexSearch**: in memory. They hold the whole corpus's postings (and
  MiniSearch and Orama their documents) on the heap the pages need, rebuilt or deserialised at
  every start; with the site's 1 GB heap Orama runs out of memory, and MiniSearch and FlexSearch would take half of it (455–593 MB kept after GC) before the first page is drawn; their p95 on our queries is 63–544 ms. Their typo and prefix features are
  what we added in ~200 lines.
- **Meilisearch, Typesense, Tantivy (as a server)**: a second process or container, its own
  memory (Meilisearch maps the index and wants more RAM than the container has to spare), an
  indexing job and a deploy of their own. Not measured: they fail the single-container,
  no-service constraint before quality is asked.
- **Algolia** and other hosted search: paid, and the corpus would leave our infrastructure.

So we kept the lightest engine that meets the bar: ours, on disk, no dependency.

## Quality: the golden set

`apps/web/tests/fixtures/search-golden.json`: 62 queries people type — citations (20), abbreviations
(9), typos (6), transliteration (6), nicknames (7), full text (11), as you type (3) — each with what
must come first (the jump, the first act, an act among the first hits, the suggestion).
`tests/search-golden.test.ts` runs them on the certified export in CI (`web.yml`, every push), with
the warm-path latency: p95 under 100 ms. A case is skipped only when an act it names is not in the
export.

On the certified export (356 acts, run [51487257482](https://github.com/alethialabs-io/koigonapisa/actions/runs/51487257482)):
**all pass**; the whole engine (all four groups, the ranked-list cache off) answers in
7–9 ms at the median and 20–50 ms at p95 over every query plain and as typed (runner to runner).
On the site's one vCPU expect about twice that.

## API

`GET /api/v1/search?q=…&limit=20&offset=0` (or `&page=`), `&mode=instant` for as-you-type. Rate
limit 120 a minute per client. Every item carries a `url`. Described in `/api/openapi.json` and
`/llms.txt`. Example: `/api/v1/search?q=189з+здвп`.

## Interface

- Home: a GET form to `/tarsene` that works without JavaScript; with it, results under the field
  as you type (debounced 120 ms, the request before cancelled, answers kept for the session).
- ⌘K / Ctrl+K / „/“: the palette, the same results plus the site's places and a problem by id.
- Both: ↑/↓ move, Enter opens the active option (or the results page), Esc closes; the first
  option is active when the query clearly names one thing. Recent searches are kept in the
  browser only (`localStorage`, six), shown on an empty field and cleared with „Изчистете“.
- `/tarsene?q=&page=`: the groups, then the text hits with highlighted words, 20 a page; an
  empty result says so, offers the suggestion and a few examples. `str` (the old page parameter)
  is still read.
