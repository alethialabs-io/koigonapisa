<!--
SPDX-FileCopyrightText: 2026 Alethia Labs
SPDX-License-Identifier: CC0-1.0
-->

# Мъртви членове: dataset card

Bulgarian acts rebuilt point in time from the official Държавен вестник (ДВ), the
cross-references between their provisions, and the references that lead nowhere, each checked
by the Lean 4 kernel.

## Files in a release

| File | What it is |
| --- | --- |
| `murtvichlenove-export-<tag>.tar.gz` | The JSON export (`data/export`): `index.json`, one file per act (units, every version with its ДВ cause, references, findings), `graph.json`, consolidation logs, kernel timelines. Schema: `packages/schema/murtvi.schema.json`. |
| `murtvichlenove-<tag>.sqlite.gz` | The same data as SQLite: tables `acts`, `units`, `versions`, `refs`, `findings`, `meta`. Nested fields are kept as JSON columns. |
| `murtvichlenove-sources-<tag>.tar.gz` | Where every fact came from: fetch manifests (URL, time, sha256 of the bytes), the act registry, consolidation recipes and pinned seeds. |
| `SHA256SUMS` | Checksums of all of the above. |

Example: the status of ГПК чл. 78а on 15 January 2025.

```sql
SELECT status, dv_year, dv_number FROM versions
WHERE act = 'gpk' AND unit = 'chl-78a'
  AND valid_from <= '2025-01-15' AND (valid_to IS NULL OR '2025-01-15' < valid_to);
```

## How it was made

- **Sources.** Official only: dv.parliament.bg (promulgated and amending acts), parliament.bg
  (which law is in which issue), constcourt.bg (rulings). Where an act's original promulgation is
  not available as text, an official consolidated text published by a public authority is used as
  a pinned seed; findings that depend on it are capped at „Вероятно“. No commercial database
  (lex.bg, Ciela, APIS) is used.
- **Consolidation.** Every amendment is applied in order of entry into force. Each act's
  consolidation log lists every step, its ДВ material and the instruction applied; what could not
  be applied is logged, never guessed.
- **References.** Explicit citations are parsed from the text of every version.
- **Checking.** For each reference and day, a rule decides where it leads: in force, repealed,
  declared unconstitutional, not yet in force, or nowhere. The pipeline predicts the verdict; the
  Lean 4 kernel confirms it (`kernel/`). Only standard axioms are allowed.
- Full method: `docs/METHODOLOGY.md`.

## Trust boundary

Lean proves: given these facts, the rule returns the verdict. Lean does not prove that the facts
were read correctly from ДВ; that is checked against the sources (each finding links its ДВ
material and the sha256 of the bytes read) and by human review. Always quote a finding's tier
with it:

- **Доказано / Proven:** kernel-checked, every fact anchored to an official text, the finding's
  class at ≥ 98% precision in independent review.
- **Вероятно / Probable:** kernel-checked, but a fact comes from our consolidation or the class
  precision is below the threshold.
- **Сигнал / Signal:** heuristic, not kernel-checked.

The consolidated texts are ours, not official. When in doubt, check ДВ.

## Coverage and limits

Only the acts listed in `index.json`. A citation of any other act is outside the corpus: the
data says nothing about it. Amendments made through the transitional provisions of other acts
after an act's recorded completeness date may be missing. See `/pokritie` on the site.

## License

Data: CC0-1.0. Statute texts are not subject to copyright (ЗАПСП чл. 4). Code: AGPL-3.0 (web),
Apache-2.0 (pipeline, kernel).
