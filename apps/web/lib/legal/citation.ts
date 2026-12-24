// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/**
 * Parser for Bulgarian citations as people (and assistants) write them:
 *   „чл. 45, ал. 2 от ЗЗД“, „чл. 12а, ал. 3, т. 2, б. „в“ от Закона за …“,
 *   „§ 1, т. 5 от ДР на ЗПП“, „член 7 ЗПП“.
 * Pure; the act registry is passed in. Tested in tests/citation.test.ts.
 */

import { indexOfLetter, type Seg, type Zone } from "./path";

export interface ActName {
  slug: string;
  short: string;
  title: string;
}

export interface ParsedCitation {
  /** Resolved act slug, when the act part names a known act. */
  act?: string;
  /** The act words as written, when present. */
  actText?: string;
  path: Seg[];
}

const L = "[а-яё]";
const SUP = "[⁰¹²³⁴⁵⁶⁷⁸⁹]";
// Number, optional letter suffix, optional superscript on that suffix: 12, 12а, 143я¹, 143я^1, 143я1;
// or a superscript straight on the number, as ДВ prints чл. 166¹ (ЗДвП) and чл. 143¹¹ (ДОПК, a typo).
const NUM = `(\\d+)(?:(${L})(?:\\^?(\\d+)|(${SUP}+))?|(${SUP}+))?(?!${L}|\\d|${SUP})`;
const SEGMENT_PATTERNS: { t: Seg["t"]; re: RegExp }[] = [
  // „Приложение № 2“; „приложението“ (an act's sole annex) is annex 0
  { t: "annex", re: new RegExp(`^приложение(?:то)?(?:\\s*№\\s*${NUM})?(?!${L})`, "iu") },
  { t: "art", re: new RegExp(`^(?:чл\\.?|член)\\s*${NUM}`, "iu") },
  { t: "para", re: new RegExp(`^(?:ал\\.?|алинея)\\s*${NUM}`, "iu") },
  { t: "item", re: new RegExp(`^(?:т\\.|точка)\\s*${NUM}`, "iu") },
  // a подбуква doubles its letter: „подбуква „гг““, or „б. „гг““ as pathLabel writes it
  { t: "letter", re: new RegExp(`^(?:подб\\.|подбуква|б\\.|буква)\\s*[„"“'«]?(${L})(\\1)?[“"”'»]?(?!${L})`, "iu") },
  { t: "sec", re: new RegExp(`^§\\s*${NUM}`, "iu") },
];

const ZONE_PATTERNS: { zone: Zone; re: RegExp }[] = [
  { zone: "pzr", re: /^(?:пзр|преходн\S*\s+и\s+заключителн\S*\s+разпоредб\S*)/iu },
  { zone: "dzr", re: /^(?:дзр|допълнителн\S*\s+и\s+заключителн\S*\s+разпоредб\S*)/iu },
  { zone: "pdr", re: /^(?:пдр|преходн\S*\s+и\s+допълнителн\S*\s+разпоредб\S*)/iu },
  { zone: "dr", re: /^(?:др|допълнителн\S*\s+разпоредб\S*)(?!\S)/iu },
  { zone: "pr", re: /^(?:пр|преходн\S*\s+разпоредб\S*)(?!\S)/iu },
  { zone: "zr", re: /^(?:зр|заключителн\S*\s+разпоредб\S*)(?!\S)/iu },
];

/** Strip the citation's surrounding punctuation and normalise spacing. */
function clean(s: string): string {
  return s.replace(/\s+/g, " ").replace(/^[\s,.;:–—-]+|[\s,.;:–—-]+$/g, "");
}

/** Inflected → base form of the act-type noun, so „Закона за …“ matches „Закон за …“. */
function normaliseTitle(s: string): string {
  return clean(s)
    .replace(/^[„"“'«]+|[“"”'»]+$/g, "")
    .toLowerCase()
    .replace(/^закона(?=\s|$)/u, "закон")
    .replace(/^кодекса(?=\s|$)/u, "кодекс")
    .replace(/^правилника(?=\s|$)/u, "правилник")
    .replace(/^наредбата(?=\s|$)/u, "наредба")
    .replace(/^конституцията(?=\s|$)/u, "конституция");
}

/** Resolve act words to a registry slug: acronym, full title (any case/inflection), or slug. */
export function resolveActName(text: string, acts: ActName[]): string | undefined {
  const raw = clean(text).replace(/^[„"“'«]+|[“"”'»]+$/g, "");
  if (!raw) return undefined;
  const upper = raw.toUpperCase();
  const byShort = acts.find((a) => a.short.toUpperCase() === upper);
  if (byShort) return byShort.slug;
  const norm = normaliseTitle(raw);
  const byTitle = acts.find((a) => normaliseTitle(a.title) === norm);
  if (byTitle) return byTitle.slug;
  return acts.find((a) => a.slug === raw.toLowerCase())?.slug;
}

/**
 * Parse a citation. Returns null when the text does not start with a structural citation
 * (чл./ал./т./б./§). A citation that names an unknown act still parses, with `act` unset and
 * `actText` holding the words.
 */
export function parseCitation(input: string, acts: ActName[] = []): ParsedCitation | null {
  const lead = parsePathPrefix(input.replace(/\s+/g, " ").trim());
  if (!lead) return null;
  const { path } = lead;
  let rest = lead.rest;

  // Optional zone: „от ДР на ЗПП“, „от преходните и заключителните разпоредби на …“
  const zone = parseZone(rest);
  if (zone) {
    for (const seg of path) if (seg.t === "sec") seg.zone = zone.zone;
    rest = zone.rest;
  }

  const actText = clean(rest.replace(/^\s*(?:от|на)\s+/iu, ""));
  if (!actText) return { path };
  const act = resolveActName(actText, acts);
  return act ? { act, actText, path } : { actText, path };
}

/** „от ДР на …“ and the like at the start of `rest`: the zone and what follows it. */
export function parseZone(rest: string): { zone: Zone; rest: string } | null {
  const zoneLead = /^\s*(?:от|на)\s+/iu.exec(rest);
  if (!zoneLead) return null;
  const after = rest.slice(zoneLead[0].length);
  for (const { zone, re } of ZONE_PATTERNS) {
    const m = re.exec(after);
    if (m) return { zone, rest: after.slice(m[0].length) };
  }
  return null;
}

/** One structural segment (чл./ал./т./б./§) at the very start of `rest`, or null. */
export function parseSegment(rest: string): { seg: Seg; len: number } | null {
  for (const { t, re } of SEGMENT_PATTERNS) {
    const m = re.exec(rest);
    if (!m) continue;
    if (t === "letter") {
      const n = indexOfLetter(m[1]!);
      if (!n) return null;
      return { seg: m[2] ? { t, n, s: n } : { t, n }, len: m[0].length };
    }
    if (t === "annex" && !m[1]) return { seg: { t, n: 0 }, len: m[0].length };
    return { seg: numbered(t, m), len: m[0].length };
  }
  return null;
}

function numbered(t: Seg["t"], m: RegExpExecArray): Seg {
  const seg: Seg = { t, n: Number(m[1]) };
  if (m[2]) seg.s = indexOfLetter(m[2]);
  const raised = m[4] ?? m[5];
  const sup = m[3] ?? (raised ? [...raised].map((c) => "⁰¹²³⁴⁵⁶⁷⁸⁹".indexOf(c)).join("") : undefined);
  if (sup && Number(sup) > 0) seg.sup = Number(sup);
  return seg;
}

/** A bare number with optional letter suffix (the „2“ in „ал. 1 и 2“), as a segment of type `t`. */
export function parseBare(t: Seg["t"], rest: string): { seg: Seg; len: number } | null {
  if (t === "letter") {
    const m = new RegExp(`^[„"“'«]?(${L})[“"”'»]?(?!${L})`, "iu").exec(rest);
    const n = m ? indexOfLetter(m[1]!) : 0;
    return m && n ? { seg: { t, n }, len: m[0].length } : null;
  }
  const m = new RegExp(`^${NUM}`, "iu").exec(rest);
  return m ? { seg: numbered(t, m), len: m[0].length } : null;
}

/** The structural segments at the start of `input` and the text after them. */
export function parsePathPrefix(input: string): { path: Seg[]; rest: string } | null {
  let rest = input;
  const path: Seg[] = [];
  for (;;) {
    const stripped = rest.replace(/^[\s,]+/, "");
    const hit = parseSegment(stripped);
    if (!hit) break;
    path.push(hit.seg);
    rest = stripped.slice(hit.len);
  }
  return path.length ? { path, rest } : null;
}
