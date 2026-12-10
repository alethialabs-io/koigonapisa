// SPDX-FileCopyrightText: 2026 Alethia Labs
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
// Number, optional letter suffix, optional superscript on that suffix: 12, 12а, 143я¹, 143я^1, 143я1.
const NUM = `(\\d+)(?:(${L})(?:\\^?(\\d+)|(${SUP}+))?)?(?!${L}|\\d|${SUP})`;
const SEGMENT_PATTERNS: { t: Seg["t"]; re: RegExp }[] = [
  { t: "art", re: new RegExp(`^(?:чл\\.?|член)\\s*${NUM}`, "iu") },
  { t: "para", re: new RegExp(`^(?:ал\\.?|алинея)\\s*${NUM}`, "iu") },
  { t: "item", re: new RegExp(`^(?:т\\.|точка)\\s*${NUM}`, "iu") },
  { t: "letter", re: new RegExp(`^(?:б\\.|буква)\\s*[„"“'«]?(${L})[“"”'»]?(?!${L})`, "iu") },
  { t: "sec", re: new RegExp(`^§\\s*${NUM}`, "iu") },
];

const ZONE_PATTERNS: { zone: Zone; re: RegExp }[] = [
  { zone: "pzr", re: /^(?:пзр|преходн\S*\s+и\s+заключителн\S*\s+разпоредб\S*)/iu },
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
  let rest = input.replace(/\s+/g, " ").trim();
  const path: Seg[] = [];
  for (;;) {
    rest = rest.replace(/^[\s,]+/, "");
    let matched = false;
    for (const { t, re } of SEGMENT_PATTERNS) {
      const m = re.exec(rest);
      if (!m) continue;
      if (t === "letter") {
        const n = indexOfLetter(m[1]!);
        if (!n) return null;
        path.push({ t, n });
      } else {
        const seg: Seg = { t, n: Number(m[1]) };
        if (m[2]) seg.s = indexOfLetter(m[2]);
        const sup = m[3] ?? (m[4] ? [...m[4]].map((c) => "⁰¹²³⁴⁵⁶⁷⁸⁹".indexOf(c)).join("") : undefined);
        if (sup && Number(sup) > 0) seg.sup = Number(sup);
        path.push(seg);
      }
      rest = rest.slice(m[0].length);
      matched = true;
      break;
    }
    if (!matched) break;
  }
  if (path.length === 0) return null;

  // Optional zone: „от ДР на ЗПП“, „от преходните и заключителните разпоредби на …“
  const zoneLead = /^(?:от|на)\s+/iu.exec(rest);
  if (zoneLead) {
    const after = rest.slice(zoneLead[0].length);
    for (const { zone, re } of ZONE_PATTERNS) {
      const m = re.exec(after);
      if (!m) continue;
      for (const seg of path) if (seg.t === "sec") seg.zone = zone;
      rest = after.slice(m[0].length);
      break;
    }
  }

  const actText = clean(rest.replace(/^\s*(?:от|на)\s+/iu, ""));
  if (!actText) return { path };
  const act = resolveActName(actText, acts);
  return act ? { act, actText, path } : { actText, path };
}
