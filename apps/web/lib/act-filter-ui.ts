// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { ActSummary } from "@murtvi/schema";
import { getTranslations } from "next-intl/server";
import type { Chip } from "@/components/list-ui";
import type { MultiOption } from "@/components/multi-select";
import {
  ACT_KINDS,
  CURATION,
  DEFECT_KINDS,
  PROBLEMS,
  SOURCES,
  committeeOptions,
  facetCounts,
  hrefWith,
  hrefWithout,
  type ActFacts,
  type ActFilter,
  type CurationParam,
  type Query,
} from "./list-query";

/**
 * The act filters as the list pages draw them (/aktove, /pokritie): each multi-select's options with
 * their counts, and the chips of what is chosen. One place, so the two pages filter alike.
 */
export interface ActFilterUi {
  facets: { name: keyof ActFilter; label: string; options: MultiOption[]; selected: readonly string[] }[];
  chips: Chip[];
}

export async function actFilterUi(all: ActSummary[], f: ActFilter, facts: ActFacts, path: string, query: Query): Promise<ActFilterUi> {
  const tl = await getTranslations("list");
  const tk = await getTranslations("kind");
  const tkind = await getTranslations("actKind");
  const proven = all.some((a) => a.health.findings.proven > 0);

  const vid = Object.keys(CURATION) as CurationParam[];
  const problemi = PROBLEMS.filter((p) => proven || p !== "yurist" || f.problemi.includes(p));
  const kindsPresent = ACT_KINDS.filter((k) => all.some((a) => a.kind === k));
  const defects = DEFECT_KINDS.filter((k) => all.some((a) => facts.kindsOf(a.slug).has(k)));
  const committees = committeeOptions(all.map((a) => a.slug));

  const counted = <T extends string>(facet: "vid" | "problemi" | "komisia" | "tip" | "izvor" | "defekt", values: readonly T[], label: (v: T) => string): MultiOption[] => {
    const n = facetCounts(all, f, facet, values, facts);
    return values.map((v) => ({ value: v, label: label(v), count: n[v] }));
  };

  const facets: ActFilterUi["facets"] = [
    { name: "problemi", label: tl("problemi"), options: counted("problemi", problemi, (p) => tl(p)), selected: f.problemi },
    { name: "vid", label: tl("vid"), options: counted("vid", vid, (v) => tl(v)), selected: f.vid },
    { name: "komisia", label: tl("komisia"), options: counted("komisia", committees.map((c) => c.id), (id) => committees.find((c) => c.id === id)!.name), selected: f.komisia },
    { name: "tip", label: tl("tip"), options: counted("tip", kindsPresent, (k) => tkind(k)), selected: f.tip },
    { name: "defekt", label: tl("defekt"), options: counted("defekt", defects, (k) => tk(k)), selected: f.defekt },
    { name: "izvor", label: tl("izvor"), options: counted("izvor", SOURCES, (s) => tl(`source.${s}`)), selected: f.izvor },
  ].filter((x) => x.options.length > 1 || x.selected.length > 0) as ActFilterUi["facets"];

  const chips: Chip[] = [];
  if (f.q) chips.push({ key: "q", facet: tl("name"), label: `„${f.q}“`, href: hrefWith(path, query, { q: undefined }) });
  for (const x of facets)
    for (const v of x.selected)
      chips.push({ key: `${String(x.name)}=${v}`, facet: x.label, label: x.options.find((o) => o.value === v)?.label ?? v, href: hrefWithout(path, query, String(x.name), v) });
  if (f.ot !== undefined || f.do !== undefined)
    chips.push({
      key: "years",
      facet: tl("godina"),
      label: f.ot === f.do ? String(f.ot) : `${f.ot ?? "…"}–${f.do ?? "…"}`,
      href: hrefWith(path, query, { ot: undefined, do: undefined }),
    });
  return { facets, chips };
}
