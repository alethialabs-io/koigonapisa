# SPDX-FileCopyrightText: 2026 Borislav Borisov
# SPDX-License-Identifier: Apache-2.0
"""Bulk ingestion: every law in force, without a human writing the recipe (#137, milestone M7).

Kept apart from the curated pipeline on purpose: nothing here changes how a curated act is
consolidated. The modules read official sources through the same polite, cache-first
:class:`murtvi.sources.fetcher.Fetcher` and write their own JSON Lines indexes.

* :mod:`murtvi.bulk.issues`  — every ДВ issue (number, date, idObj) from ``broeveList.faces``;
* :mod:`murtvi.bulk.scan`    — every law of the Народно събрание in those issues, read once,
  with the acts it amends, repeals or names with a history note;
* :mod:`murtvi.bulk.census`  — the laws in force, from that index;
* :mod:`murtvi.bulk.recipes` — a consolidation recipe per law, and its score against the
  hand-made recipes in ``data/registry/consolidation.yaml``;
* :mod:`murtvi.bulk.dryrun`  — export a batch of generated recipes next to the curated ones,
  nothing hand-fixed, and report per act.
"""
