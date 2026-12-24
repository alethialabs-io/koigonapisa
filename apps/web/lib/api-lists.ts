// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import type { ActSummary, Finding } from "@murtvi/schema";
import { actFacts } from "./act-facets";
import { COMMITTEES } from "./committees";
import { getActsLight, getIndex } from "./data";
import { actColumns, sortActs, type ActCol } from "./leaderboard";
import { CURATION, DEFECT_KINDS, committeeOf, filterActsBy, many, one, parseActFilter, yearRange, type RawQuery } from "./list-query";

/**
 * The lists behind /api/v1/acts and /api/v1/findings: the site's own filters (docs/DESIGN.md
 * „Filters and query parameters“), so a URL that filters a page filters the API the same way.
 */

export const API_PAGE = 100;

export function rawOf(params: URLSearchParams): RawQuery {
  const raw: RawQuery = {};
  for (const k of new Set(params.keys())) {
    const all = params.getAll(k);
    raw[k] = all.length > 1 ? all : all[0];
  }
  return raw;
}

/**
 * The pages of an API list as an RFC 8288 `Link` header (first, prev, next, last), each URL the
 * request's own with only `offset` changed; undefined when everything fits on one page.
 */
export function linkHeader(url: URL, total: number, limit: number, offset: number): string | undefined {
  if (total <= limit && offset === 0) return undefined;
  const at = (o: number) => {
    const u = new URL(url);
    if (o > 0) u.searchParams.set("offset", String(o));
    else u.searchParams.delete("offset");
    return `${u.pathname}${u.search}`;
  };
  const last = Math.max(0, Math.floor((total - 1) / limit) * limit);
  const links: [string, number][] = [["first", 0]];
  if (offset > 0) links.push(["prev", offset >= total ? last : Math.max(0, offset - limit)]);
  if (offset + limit < total) links.push(["next", offset + limit]);
  links.push(["last", last]);
  return links.map(([rel, o]) => `<${at(o)}>; rel="${rel}"`).join(", ");
}

function paging(raw: RawQuery): { limit: number; offset: number } {
  const limit = Math.min(500, Math.max(1, Number(one(raw.limit, 4)) || API_PAGE));
  const offset = Math.max(0, Number(one(raw.offset, 7)) || 0);
  return { limit, offset };
}

export function listActs(raw: RawQuery) {
  const index = getIndex();
  const all = index.acts;
  const filter = parseActFilter(raw);
  const cols = actColumns(all);
  const podredba = one(raw.podredba) as ActCol;
  const col: ActCol = cols.includes(podredba) ? podredba : "probable";
  const red = one(raw.red);
  const dir: 1 | -1 = red === "asc" ? 1 : red === "desc" ? -1 : col === "act" ? 1 : -1;
  const matched = sortActs(filterActsBy(all, filter, actFacts()), col, dir);
  const { limit, offset } = paging(raw);
  return {
    demo: index.demo,
    asOf: index.asOf,
    filter,
    total: matched.length,
    limit,
    offset,
    acts: matched.slice(offset, offset + limit).map((a: ActSummary) => ({ ...a, committee: committeeOf(a.slug) ?? null, url: `/akt/${a.slug}`, json: `/api/v1/acts/${a.slug}.json` })),
  };
}

const TIERS = { yurist: "proven", veroyatno: "probable", "za-proverka": "signal" } as const;

export function listFindings(raw: RawQuery) {
  const index = getIndex();
  const acts = getActsLight();
  const slugs = new Set(acts.map((a) => a.summary.slug));
  const akt = many(raw.akt, (s) => slugs.has(s));
  const komisia = many(raw.komisia, Object.keys(COMMITTEES.committees));
  const vid = many(raw.vid, Object.keys(CURATION) as (keyof typeof CURATION)[]);
  const tiers = many(raw.problemi, Object.keys(TIERS) as (keyof typeof TIERS)[]).map((p) => TIERS[p]);
  const defekt = many(raw.defekt, DEFECT_KINDS);
  const years = yearRange(raw);
  const rows: Finding[] = [];
  for (const a of acts) {
    const s = a.summary;
    if (akt.length && !akt.includes(s.slug)) continue;
    if (komisia.length && !komisia.includes(committeeOf(s.slug) ?? "")) continue;
    if (vid.length && !vid.some((v) => (s.curation ?? "curated") === CURATION[v])) continue;
    for (const f of a.findings) {
      if (tiers.length && !tiers.includes(f.tier)) continue;
      if (defekt.length && !defekt.includes(f.kind)) continue;
      if (years.ot !== undefined || years.do !== undefined) {
        const y = Number(f.brokenSince?.date.slice(0, 4));
        if (!y || (years.ot !== undefined && y < years.ot) || (years.do !== undefined && y > years.do)) continue;
      }
      rows.push(f);
    }
  }
  rows.sort((x, y) => (x.brokenSince?.date ?? "9999").localeCompare(y.brokenSince?.date ?? "9999") || x.id.localeCompare(y.id));
  const { limit, offset } = paging(raw);
  return {
    demo: index.demo,
    asOf: index.asOf,
    filter: { akt, komisia, vid, problemi: tiers, defekt, ...years },
    total: rows.length,
    limit,
    offset,
    findings: rows.slice(offset, offset + limit).map((f) => ({
      id: f.id,
      act: f.act,
      src: f.src.label,
      tgt: f.tgt.label,
      kind: f.kind,
      tier: f.tier,
      asOf: f.asOf,
      brokenSince: f.brokenSince ?? null,
      theorem: f.proof?.theorem ?? null,
      dv: f.anchors.find((x) => x.source === "dv")?.url ?? null,
      url: `/nahodka/${f.id}`,
      json: `/api/v1/findings/${f.id}.json`,
    })),
  };
}
