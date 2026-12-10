<!--
SPDX-FileCopyrightText: 2026 Alethia Labs
SPDX-License-Identifier: Apache-2.0
-->

# murtvi: ingestion pipeline

This is the Python side of **Мъртви членове**. It fetches official Bulgarian legal sources, stores every byte under its sha256, parses ДВ Word-HTML into structural units, classifies the operations in amending acts, and extracts cross-references. The export contract is `packages/schema/murtvi.schema.json`. For the architecture, see `docs/BLUEPRINT.md` §3.

## Run

```sh
cd pipeline
uv sync                      # Python 3.13; uv downloads it if needed
uv run pytest                # offline: tests use only fixtures
uv run pytest -m live        # opt-in smoke tests against the real sites (~6 requests)
uv run ruff check . && uv run ruff format --check . && uv run mypy
```

```sh
uv run murtvi fetch assemblies
uv run murtvi fetch parliament-acts [--assembly 51]   # adopted laws (current NS by default)
uv run murtvi fetch parliament-act 167503              # detail incl. L_Act_dv_ID (= ДВ idObj)
uv run murtvi fetch dv-issue 12700                     # ДВ issue TOC → idMat list
uv run murtvi fetch dv-material 246208                 # one act's Word-HTML
uv run murtvi fetch dv-rss
uv run murtvi fetch constcourt-index [--limit N]       # all КС acts with their Диспозитив
uv run murtvi fetch constcourt-act 10473
uv run murtvi parse dv-material 246208 --json          # units, ЗИД ops, in-force clauses, schema Units
uv run murtvi parse dv-material --file some.html
uv run murtvi parse dv-pdf 173575 --start '^УКАЗ № 60$' --out ../data/dvpdf/zdvp-1999-20.txt
                                                       # pre-2003 issue PDF → one act's lines
uv run murtvi refs tests/fixtures/dv/material-246285.html --act naredba-iems   # JSONL of schema References
uv run murtvi export zzlpspoin [--as-of 2026-12-10]   # rebuild from ДВ → data/export/{acts,index,graph}
uv run murtvi certify ../data/export --write          # Lean kernel checks every finding
```

`export` reads the recipe in `data/registry/consolidation.yaml` (which ДВ materials rebuild the act) and writes, besides the schema files, `data/export/consolidation/{slug}.json`: every amendment op, whether it applied, and why not.

Every fetch reads the manifest first. A URL that is already listed is served from `data/raw/` and is **never requested again** unless you pass `--refresh`. Set `MURTVI_DATA` to use a different data directory.

## Storage

- `data/raw/<aa>/<bb>/<sha256>` holds the raw response bytes. It is content-addressed and gitignored. On a fresh clone, restore it from release assets. If a listed URL's bytes are missing, the pipeline fails loudly (`MissingRawError`) rather than fetching again behind your back.
- `data/manifests/{parliament,dv,constcourt}.jsonl` is committed. It holds one line per fetch: `url, method, body_sha256, fetched_at, status, content_type, sha256, size`. POST bodies are canonical JSON (sorted keys, no spaces), so equal payloads produce equal keys.

## Source etiquette (enforced in `sources/http.py`)

- The User-Agent is fixed: `murtvichlenove/0.1 (+https://github.com/alethialabs-io/murtvichlenove)`.
- Requests are limited to one per host every 2 s (≤ 0.5 req/s). This includes robots.txt and retries.
- robots.txt is honored. A 404 means no restrictions. A 5xx or an unreachable host means disallow all (RFC 9309).
- Retries back off exponentially on connection errors, 429 and 5xx, and honor `Retry-After`.
- **lex.bg and all its subdomains are hard-blocked.** The client checks before any socket opens and checks again on every redirect hop. `tests/test_http.py` covers this. Commercial consolidations (lex.bg, APIS, Ciela) are never ingested.

## What is implemented

| Module | Contents |
|---|---|
| `store/` | `RawStore` (sha256 content-addressed, atomic writes, verified reads) and `Manifest` (append-only JSONL, latest entry wins) |
| `sources/` | `PoliteClient`, the cache-first `Fetcher`, and parsers for the parliament.bg API, ДВ TOC / material / RSS, and constcourt.bg index and act pages |
| `model/` | pydantic v2 models for every object `$def` of the schema. A contract test checks that exports validate and that property and required sets match |
| `legal/` | Path grammar. Labels (`чл. 12а, ал. 3, т. 2, б. „в“`, `§ 5а от ПЗР`, headings in ordinal words or Roman numerals), citations (`ал. 1 и 3`, `чл. 5–8`, multi-branch), slugs (`chl-12a/al-3/t-2/b-v`, `pzr/par-5a`), the alphabet, official transliteration, and ordinals. Round-trips are checked with hypothesis |
| `parse/dvpdf` | ДВ issues before 2003 exist only as whole-issue PDFs (PageMaker, a font that maps windows-1251 bytes to Latin-1). `pdftotext -tsv` keeps the physical lines with their hyphens; the act is cut out by its УКАЗ, page furniture dropped, provisions rebuilt one per line, a line-end hyphen kept or closed up by the issue's own vocabulary. The text is committed under `data/dvpdf/` and pinned by sha256 next to the PDF's |
| `parse/` | Normalization (NBSP, soft hyphen, quotes, Latin homoglyphs). Word-HTML → lines → acts → units (Част, Дял, Глава, Раздел, чл., ал., т., б., § with zones). Quoted new text in amending acts, closing formulas and annexes are kept apart. A ЗИД op classifier with typed stubs, plus in-force clauses |
| `amend/` | Amending-act instruction tree (§ → т. → б. → подбуква, each with its own quoted new text) and the consolidation engine. Every op checks its precondition (old words present, unit exists, slot free) before applying. A failed check leaves the text unchanged and marks the unit `partial`. Lineage: kept by text edits, moved by renumbering, fresh for inserted units |
| `timeline/` | Entry into force (ЗНА чл. 40, ал. 1 default; whole-act and per-§ overrides; "N дни/месеца след обнародването"), application in in-force order, per-unit versions with `pending` spans |
| `export/` | References with `intended` lineage, findings from `certify.semantics.check`, tiers and health per `docs/METHODOLOGY.md`, bg/en explanations, ДВ anchors (URL + sha256 + quote), `index.json`, `graph.json`, schema validation before writing |
| `refs/` | Reference extractor v0 (explicit, self, ДР definitions, whole-act mentions) with char offsets. The act registry is `data/registry/acts.yaml` |

## Verified source facts (2026-12-10)

| Source | What we observed |
|---|---|
| parliament.bg | JSON in UTF-8. `fn-acts/1` with `{}` returns only the **current** assembly (60 acts). List items carry `L_Act_dv_iss`/`L_Act_dv_year` but no `L_Act_dv_ID`. The ДВ join key appears only in `GET /act/{id}`. `L_ActL_title` is the bill title. robots.txt allows everything |
| ДВ | UTF-8 everywhere (header and meta). No windows-1251 was seen, though the decoder still falls back to it. robots.txt returns 404. The TOC header "брой: 46, от дата 10.12.2026" is the **same for every idObj** and is wrong, so the issue number and date come from the material page. The TOC works with a plain GET and needs no JSF session. The F5 WAF refused one TCP connection when requests were about 2 s apart; the retry succeeded. Source oddities: a Latin `o` in "oбн." (ЗИД ГПК), "1.пълнотата" with no space after the item number, quotes opened mid-line, and nested quotes that collapse into one “ |
| ДВ RSS | Items are well-formed UTF-8. The channel title is double-encoded and gets repaired. The description contains an unrendered JSP expression (`br.getNomer()`). Items link to the issue, not to the material |
| constcourt.bg | `search-acts` returns **all 997** acts on one ~2 MB page. 952 link an `act-{id}` page and 45 link only a file (`dl-<sha1>`). 274 carry a Диспозитив. On act pages, the operative part follows "РЕШИ:" or "ОПРЕДЕЛИ:" and ends at "Председател:". The site sits behind Cloudflare. robots.txt disallows only `/control/` |

## Fixtures

`tests/fixtures/` holds real responses, listed with their URL, fetch time and sha256 in `tests/fixtures/SOURCES.jsonl`. They are official texts, which ЗАПСП чл. 4, т. 1 excludes from copyright. The two constcourt files are marked excerpts with the site chrome removed. The ДВ, parliament.bg and RSS files are byte-identical to what was fetched.

## Known gaps (next milestone)

- Stacked suffixes (`чл. 143я1`, printed as 143я¹) do not fit `Segment` (only one `s`). Such ops are flagged `stacked suffix unsupported`. The schema needs a decision.
- Anaphora in amending text ("досегашната т. 4 става т. 5 и в нея думите …") is not resolved. Sentence insertions ("създава се изречение второ") and compound punctuation edits ("след … се поставя запетая, добавя се … и се поставя запетая") fail as `partial`.
- Annexes (Приложения) are captured as raw lines, not units; amendments to them fail as `partial`.
- Completeness of a recipe is established by hand (the history note of the latest amending act). Amendments made later through another act's ПЗР are not discovered automatically.
- `promulgated` in `acts.yaml` is verified for ГПК and ЗСВ only. The others still need checking against ДВ.
