// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * The one search engine behind the home search, the ⌘K palette, /tarsene, /api/v1/search and
 * the MCP search tool (docs/SEARCH.md). One query, four groups:
 *
 * 1. **jump**: the provision a citation names („189з здвп“ → ЗДвП чл. 189з), and next to it the
 *    provisions around it (its paragraphs, „чл. 189а“, „чл. 189б“ …);
 * 2. **acts** by abbreviation, title or nickname, with typos and in Latin letters;
 * 3. **findings** (problems): the one a query names by id, those of the cited provision or of
 *    the act asked for, or those whose explanation has the words;
 * 4. **hits**: full text of every version of every provision (lib/search.ts). A query that starts
 *    or ends with an act's abbreviation („ЗДвП глоба“) searches that act only.
 *
 * Pure: the caller passes the index and the findings.
 */

import type { Finding } from "@murtvi/schema";
import { matchActs, type ActEntry } from "./search-acts";
import { citationJump, search, stem, terms, type SearchHit, type SearchIndex, type SearchJump } from "./search";
import { fold } from "./search-text";

export interface EngineAct {
  slug: string;
  short: string;
  title: string;
  automatic: boolean;
}

export interface EngineProvision {
  act: string;
  short: string;
  slug: string;
  label: string;
  heading?: string;
  /** The start of its text in force, if it has one. */
  text?: string;
}

export interface EngineFinding {
  id: string;
  act: string;
  /** „чл. 5 от ЗДвП → чл. 3 от ЗАНН“ */
  label: string;
  tier: Finding["tier"];
  kind: Finding["kind"];
}

export interface EngineResult {
  query: string;
  understood?: string;
  jump?: SearchJump;
  /** Searched only in this act (the query named it at its start or end). */
  within?: { act: string; short: string };
  acts: EngineAct[];
  provisions: EngineProvision[];
  findings: EngineFinding[];
  hits: SearchHit[];
  total: number;
  partial?: boolean;
  suggestion?: string;
  /** What the query clearly names, so Enter can go straight there: the cited provision or the act. */
  top?: "jump" | "act";
}

export interface EngineOptions {
  limit?: number;
  offset?: number;
  /** Typing: complete the last word, keep the groups short. */
  prefix?: boolean;
}

export interface EngineContext {
  index: SearchIndex;
  findings: () => readonly Finding[];
}

const TIER_ORDER: Record<Finding["tier"], number> = { proven: 0, probable: 1, signal: 2 };
const FINDING_ID = /^[a-z0-9-]+--[a-z0-9-]+$/i;

const asAct = (a: ActEntry): EngineAct => ({ slug: a.slug, short: a.short, title: a.title, automatic: !!a.automatic });
const findingOf = (f: Finding): EngineFinding => ({ id: f.id, act: f.act, label: `${f.src.label} → ${f.tgt.label}`, tier: f.tier, kind: f.kind });
const byTier = (a: Finding, b: Finding) => TIER_ORDER[a.tier] - TIER_ORDER[b.tier] || a.id.localeCompare(b.id);

/** Stems of each finding's explanation and labels, built once per findings list. */
const findingTerms = new WeakMap<readonly Finding[], Set<string>[]>();
function termsOf(list: readonly Finding[]): Set<string>[] {
  let t = findingTerms.get(list);
  if (!t) findingTerms.set(list, (t = list.map((f) => new Set(terms(`${f.explanation.bg} ${f.src.label} ${f.tgt.label}`)))));
  return t;
}

function findingsFor(list: readonly Finding[], q: string, jump: SearchJump | undefined, act: ActEntry | undefined, limit: number): Finding[] {
  const id = q.trim();
  if (FINDING_ID.test(id)) {
    const f = list.find((x) => x.id === id);
    if (f) return [f];
  }
  if (jump) {
    const under = (u: { act: string; slug: string }) => u.act === jump.act && (u.slug === jump.slug || u.slug.startsWith(`${jump.slug}/`));
    return list.filter((f) => under(f.src) || under(f.tgt)).sort(byTier).slice(0, limit);
  }
  if (act) return list.filter((f) => f.act === act.slug).sort(byTier).slice(0, limit);
  const words = (fold(q).match(/[\p{L}\d]+/gu) ?? []).filter((w) => w.length > 3).map(stem);
  if (!words.length) return [];
  const t = termsOf(list);
  const out: Finding[] = [];
  for (let i = 0; i < list.length && out.length < 50; i++) if (words.every((w) => t[i]!.has(w))) out.push(list[i]!);
  return out.sort(byTier).slice(0, limit);
}

/** The cited provision and the ones around it: its own parts, or the articles that share its number. */
function provisionsFor(index: SearchIndex, jump: SearchJump, limit: number): EngineProvision[] {
  const units = index.units(jump.act);
  if (!units) return [];
  const short = index.acts.find((a) => a.slug === jump.act)?.short ?? jump.act;
  const at = units.list.findIndex(([slug]) => slug === jump.slug);
  if (at < 0) return [];
  const rows: number[] = [at];
  // Its parts (ал., т.), then for an article its lettered siblings (чл. 189а, 189б …).
  for (let i = at + 1; i < units.list.length && rows.length < limit; i++) {
    if (!units.list[i]![0].startsWith(`${jump.slug}/`)) break;
    if (units.list[i]![0].split("/").length === jump.slug.split("/").length + 1) rows.push(i);
  }
  const art = /^chl-(\d+)[a-z]*$/.exec(jump.slug);
  if (art && rows.length < limit) {
    const sib = new RegExp(`^chl-${art[1]}[a-z]+\\d*$`);
    for (let i = 0; i < units.list.length && rows.length < limit; i++) if (i !== at && sib.test(units.list[i]![0])) rows.push(i);
  }
  return rows.map((i, k) => {
    const [slug, label, heading] = units.list[i]!;
    const text = k === 0 ? index.doc(units.first + i).current : undefined;
    return { act: jump.act, short, slug, label, ...(heading ? { heading } : {}), ...(text ? { text: text.length > 200 ? `${text.slice(0, 200)}…` : text } : {}) };
  });
}

/** An act's abbreviation as the first or last word, with words around it: „ЗДвП глоба“. */
function scoped(acts: readonly ActEntry[], q: string): { act: ActEntry; rest: string } | undefined {
  const words = q.trim().split(/\s+/);
  if (words.length < 2) return undefined;
  for (const [word, rest] of [
    [words[0]!, words.slice(1).join(" ")],
    [words.at(-1)!, words.slice(0, -1).join(" ")],
  ] as const) {
    const m = matchActs(acts, word, 1)[0];
    if (m && (m.by === "short" || m.by === "slug") && /\p{L}{2}/u.test(rest)) return { act: m.act, rest };
  }
  return undefined;
}

/** Search everything at once. Groups other than the hits come only with the first page. */
export function searchAll(ctx: EngineContext, query: string, opts: EngineOptions = {}): EngineResult {
  const { index } = ctx;
  const limit = opts.limit ?? 20;
  const offset = opts.offset ?? 0;
  const q = query.slice(0, 200);
  const out: EngineResult = { query: q.trim(), acts: [], provisions: [], findings: [], hits: [], total: 0 };
  if (!q.trim()) return out;
  const first = offset === 0;
  const few = opts.prefix ? 5 : 8;

  const scope = citationJump(index, q) ? undefined : scoped(index.acts, q);
  let r = search(index, scope ? scope.rest : q, limit, offset, { prefix: opts.prefix, ...(scope ? { within: scope.act.slug } : {}) });
  if (scope && r.total) out.within = { act: scope.act.slug, short: scope.act.short };
  else if (scope) r = search(index, q, limit, offset, { prefix: opts.prefix });
  out.hits = r.hits;
  out.total = r.total;
  if (r.jump) out.jump = r.jump;
  if (r.understood) out.understood = r.understood;
  if (r.partial) out.partial = true;
  if (!first) return out;

  const acts = r.jump ? [] : matchActs(index.acts, q, few);
  out.acts = acts.map((m) => asAct(m.act));
  // A query that is an act's name or abbreviation and nothing else.
  const named = acts[0] && acts[0].score >= 88 ? acts[0].act : undefined;
  if (r.suggestion && !named && !(acts[0] && acts[0].score >= 60)) out.suggestion = r.suggestion;
  if (r.jump) out.provisions = provisionsFor(index, r.jump, opts.prefix ? 4 : 8);
  if (r.jump?.exact) out.top = "jump";
  else if (acts[0] && (acts[0].by === "short" || acts[0].by === "slug")) out.top = "act";
  out.findings = findingsFor(ctx.findings(), q, r.jump, named ?? scope?.act, opts.prefix ? 3 : 5).map(findingOf);
  return out;
}
