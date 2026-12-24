// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Citations as people type them into a search box, not as a court writes them: „чл. 189з ЗДвП“,
 * „189з здвп“, „ЗДвП 189з ал. 2“, „здвп чл 189з, ал 2, т 1“, „§ 5 ПЗР ЗППЦК“, „chl 45 zzd“,
 * „чл. 45 от Закона за задълженията“. Each is rewritten into the form lib/legal/citation.ts reads
 * („чл. 189з, ал. 2 от ЗДвП“) and parsed with it; the act words go through the act matcher
 * (lib/search-acts.ts), so nicknames and typos in the abbreviation work too. Pure.
 */

import { parsePathPrefix, parseZone } from "./legal/citation";
import type { Seg } from "./legal/path";
import { resolveAct, type ActEntry } from "./search-acts";
import { toCyrillic } from "./search-text";

export interface LooseCitation {
  act: ActEntry;
  path: Seg[];
}

const ZONE_WORD = /^(пзр|дзр|пдр|др|пр|зр)(?![а-я])/iu;

/** Spelling a search box gets that the strict parser does not read: „т 2“, „ал2“, „пар. 5“, „чл.45“. */
function tidy(q: string): string {
  return ` ${q} `
    .replace(/[“”"„«»]/g, (c) => (c === "„" ? "„" : "“"))
    .replace(/(\s)(?:параграф|пар\.?)\s*(?=\d)/giu, "$1§ ")
    .replace(/(\s)(чл|ал|т|б)\.?\s*(?=\d|[„"][а-я])/giu, (_, sp: string, w: string) => `${sp}${w.toLowerCase()}. `)
    .replace(/(\s)(член|алинея|точка|буква)\s+/giu, (_, sp: string, w: string) => `${sp}${w.toLowerCase()} `)
    .replace(/\s+/g, " ")
    .trim();
}

/** Parse `rest` (after the path) as „[от] [ДР|ПЗР …] [на|от] act“: the zone and the act. */
function actPart(rest: string, acts: readonly ActEntry[]): { zone?: Seg["zone"]; act?: ActEntry } {
  let r = rest.replace(/^[\s,]+/, "");
  let zone: Seg["zone"] | undefined;
  const lead = /^(?:от|на)\s+/iu.test(r) ? r : `от ${r}`;
  const z = parseZone(lead);
  if (z) {
    zone = z.zone;
    r = z.rest;
  } else {
    const bare = ZONE_WORD.exec(r);
    if (bare) {
      zone = bare[1]!.toLowerCase() as Seg["zone"];
      r = r.slice(bare[0].length);
    }
  }
  const act = resolveAct(acts, r);
  return { ...(zone ? { zone } : {}), ...(act ? { act } : {}) };
}

/** The structural path at the start of `s`, a bare number read as an article („189з“ → чл. 189з). */
function pathAt(s: string): { path: Seg[]; rest: string } | null {
  const strict = parsePathPrefix(s);
  if (strict) return strict;
  const bare = /^(\d+[а-я]?(?:\d+)?)(?![\d])(?=[\s,]|$)/iu.exec(s);
  if (!bare) return null;
  return parsePathPrefix(`чл. ${s}`);
}

function withZone(path: Seg[], zone: Seg["zone"] | undefined): Seg[] {
  if (zone) for (const seg of path) if (seg.t === "sec") seg.zone = zone;
  return path;
}

/**
 * The citation a query reads as, if any: an act this site has and a path in it. The path may not
 * exist in the act (the caller checks the act's units).
 */
export function parseLooseCitation(query: string, acts: readonly ActEntry[]): LooseCitation | null {
  const q = tidy(toCyrillic(query.trim()));
  if (!q || !/\d/.test(q)) return null;

  // Path first: „чл. 189з ЗДвП“, „189з здвп“, „§ 5 ПЗР ЗППЦК“.
  const first = pathAt(q);
  if (first) {
    const { zone, act } = actPart(first.rest, acts);
    if (act) return { act, path: withZone(first.path, zone) };
  }

  // Act first: „ЗДвП 189з ал. 2“, „здвп чл 189з“, „ЗППЦК § 5 ПЗР“, „Закон за … чл. 5“.
  const tokens = q.split(" ");
  for (let k = Math.min(tokens.length - 1, 12); k >= 1; k--) {
    // „ЗППЦК § 5“ is not the act „ЗППЦК §“ and article 5.
    if (/^(?:§|чл\.?|член|ал\.?|алинея|т\.?|точка|пар\.?|от|на)$/iu.test(tokens[k - 1]!)) continue;
    const head = tokens.slice(0, k).join(" ").replace(/,$/, "");
    const tail = tokens.slice(k).join(" ");
    const after = pathAt(tail);
    if (!after) continue;
    const act = resolveAct(acts, head);
    if (!act) continue;
    const z = actPart(after.rest, acts);
    return { act, path: withZone(after.path, z.zone) };
  }
  return null;
}
