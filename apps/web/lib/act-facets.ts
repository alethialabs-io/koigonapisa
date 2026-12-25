// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { DefectKind } from "@murtvi/schema";
import { getActLight, getConsolidation, getIndex } from "./data";
import type { ActFacts, Source } from "./list-query";

/**
 * The facts the act filters need beyond an act's summary (docs/DESIGN.md „Filters“): where its base
 * text comes from, and which kinds of problem it has. Worked out once per export, per process.
 */
let cached: { index: unknown; facts: ActFacts } | undefined;

export function actFacts(): ActFacts {
  const index = getIndex();
  if (cached?.index === index) return cached.facts;
  const sources = new Map<string, Source>();
  const kinds = new Map<string, ReadonlySet<DefectKind>>();
  const facts: ActFacts = {
    sourceOf(slug) {
      let s = sources.get(slug);
      if (!s) {
        const c = getConsolidation(slug);
        s = c?.seed ? "seed" : c?.unknownBase ? "unknown" : "dv";
        sources.set(slug, s);
      }
      return s;
    },
    kindsOf(slug) {
      let k = kinds.get(slug);
      if (!k) {
        k = new Set((getActLight(slug)?.findings ?? []).map((f) => f.kind));
        kinds.set(slug, k);
      }
      return k;
    },
  };
  cached = { index, facts };
  return facts;
}
