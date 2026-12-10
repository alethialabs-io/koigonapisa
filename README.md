<!--
SPDX-FileCopyrightText: 2026 Alethia Labs
SPDX-License-Identifier: CC0-1.0
-->

# Мъртви членове

**Къде води законът?** Отворена платформа, която проверява всяка препратка в българското законодателство с доказателства в Lean 4: кои членове сочат към отменени, несъществуващи, обявени за противоконституционни или още невлезли в сила разпоредби, и кой брой на Държавен вестник ги е счупил.

*Where does the law lead?* An open platform that checks every cross-reference in Bulgarian legislation with Lean 4 proofs. It finds the articles that point to repealed, non-existent, unconstitutional or not-yet-in-force provisions, and the Държавен вестник issue that broke each one.

> **Статус / Status:** Phase 2, the architecture blueprint, is under review. No implementation code yet.
>
> - [`docs/RESEARCH.md`](docs/RESEARCH.md): Phase 1 findings (sources, prior art, design system)
> - [`docs/BLUEPRINT.md`](docs/BLUEPRINT.md): Phase 2 architecture proposal

## Принципи / Principles

- **Само официални източници.** Държавен вестник, parliament.bg, constcourt.bg. Консолидираните текстове се възстановяват от изменителните актове, тук, публично.
- **Official sources only.** Consolidated texts are rebuilt from the amending acts, in the open.
- **Lean доказва правилото, конвейерът доказва прочита, и казваме кое е кое.**
- **Lean proves the rule, the pipeline proves the reading, and every finding says which is which.**
- **Възпроизводимо от чисто клониране / Reproducible from a clean clone.**

## Лицензи / Licenses

| Path | License |
|---|---|
| `apps/web` | AGPL-3.0-only |
| `kernel/`, `pipeline/`, `packages/` | Apache-2.0 |
| `data/`, `docs/`, `review/` | CC0-1.0 |

The text of Bulgarian normative acts is not subject to copyright (ЗАПСП чл. 4, т. 1). See [`REUSE.toml`](REUSE.toml) and [`LICENSES/`](LICENSES/).

---

Изградено от / Built by **[Alethia Labs](https://alethialabs.io)**.
